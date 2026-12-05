#!/usr/bin/env python3
"""Verify the spectrum, waterfall and readouts with finite synthetic IQ and offscreen Qt.

After building, run from the flow folder: uv run python tools/verify_single_spectrum.py
"""

import argparse
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
VECTOR_LEN = 8192
FREQUENCY_MHZ = 91.7  # Strong synthetic carrier, with valid OBW and deviation at the normal margin.
TRACE_LABELS = ("PSD", "Local floor", "Floor + threshold", "Detected channels")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def wait_for(app, condition, seconds, message):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.processEvents()
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError(message)


def verify_layout(graph, widgets):
    index = graph.top_grid_layout.indexOf(graph._spectrum_view_win)
    require(index >= 0, "spectrum widget is missing from the operator layout")
    position = graph.top_grid_layout.getItemPosition(index)
    require(position == (2, 0, 1, 2), f"spectrum should occupy both columns, not {position}")
    canvases = [w for w in graph.findChildren(widgets.QWidget) if w.inherits("QwtPlotCanvas")]
    require(len(canvases) == 1 and graph._spectrum_view_win.isAncestorOf(canvases[0]),
            f"the operator panel must contain only its spectrum canvas, found {len(canvases)}")
    require(hasattr(graph, "spectrum_zones"), "the edge shading and DC marker are missing")
    # The native vector sink advertises variadic inputs. Check the four configured labels here
    # and the four connected input counters in verify_curves() after the scheduler runs.
    labels = tuple(graph.spectrum_view.line_label(i) for i in range(len(TRACE_LABELS)))
    require(labels == TRACE_LABELS, f"unexpected spectrum legends: {labels}")
    require(math.isclose(graph.dm.core.volume, 0.02) and graph.operator_controls.volume_slider.value() == 2,
            "the receiver and its volume slider should start at 2%")
    require(math.isclose(graph.dm.core.level.k(), 0.02 / 75_000, rel_tol=1e-6),
            "the audio multiplier must match the 2% startup volume")
    waterfall_index = graph.top_grid_layout.indexOf(graph.waterfall)
    table_index = graph.top_grid_layout.indexOf(graph.measurement_table)
    require(graph.top_grid_layout.getItemPosition(waterfall_index) == (3, 0, 1, 2)
            and graph.top_grid_layout.getItemPosition(table_index) == (4, 0, 1, 2),
            "expected waterfall between the spectrum and the table")


def verify_history():
    import numpy as np
    import pmt
    from fm_full_waterfall_view import blk
    from fm_waterfall import BIN_COUNT, HIGH_DBFS, HISTORY_ROWS, LOW_DBFS, PsdHistory, color_levels, pool_peaks

    history = PsdHistory()
    require(not history.newest_first().any(), "startup must show unfilled history, not a measured noise floor")
    low, high = color_levels(np.array([LOW_DBFS, HIGH_DBFS]))
    require(low == 1 and high == 255, "color limits or reserved unfilled index changed")
    bright = np.full(BIN_COUNT, HIGH_DBFS)
    dark = np.full(BIN_COUNT, LOW_DBFS)
    for window in range(HISTORY_ROWS + 4):
        history.append(window, bright if window in (4, HISTORY_ROWS + 3) else dark)
        if window == 98:
            require(not history.newest_first()[-1].any(), "the last row should still be blank before 10 s")
        if window == 99:
            require(history.newest_first().any(axis=1).all(), "the waterfall did not fill after 100 PSD windows")
    ring = history.newest_first()
    require(ring.shape == (100, 8192) and ring[0, 0] == high and ring[-1, 0] == high and ring[1, 0] == low,
            "waterfall did not roll over exactly 100 rows, newest first")
    history.append(HISTORY_ROWS + 6, dark)
    ring = history.newest_first()
    require(ring[0, 0] == low and not ring[1:3].any() and ring[3, 0] == high,
            "dropped display rows must remain blank")
    require(not history.append(HISTORY_ROWS + 5, bright), "stale rows cannot overwrite newer history")
    history.append(HISTORY_ROWS * 3, dark)
    require(not history.newest_first()[1:].any(), "a discontinuity longer than the history left stale data")
    brief_peak = np.zeros((20, 100), dtype=np.uint8)
    brief_peak[8, 45] = high
    require(pool_peaks(brief_peak, 4, 10)[1, 4] == high, "a narrow brief peak vanished when reducing pixels")
    receiver = blk()
    for number in range(40):
        msg = pmt.dict_add(pmt.make_dict(), pmt.intern("window"), pmt.from_long(number))
        msg = pmt.dict_add(msg, pmt.intern("psd_dbfs"), pmt.to_pmt(dark.astype(np.float32)))
        receiver.handle(msg)
    pending = receiver.take()
    require(len(pending) == 32 and pending[0][0] == 8 and pending[-1][0] == 39 and not receiver.take(),
            "waterfall message handoff is not bounded or does not drain")
    print("PASS  10 s fill, fixed dBFS scale, history order/rollover/gaps, peak preservation and bounded handoff")


def verify_curves(graph, probes):
    import numpy as np

    read = tuple(graph.spectrum_view.nitems_read(i) for i in range(len(probes)))
    require(min(read) >= 100, f"Qt spectrum did not consume one complete block on all inputs: {read}")
    traces = tuple(np.asarray(probe.level()) for probe in probes)
    require(all(row.size == VECTOR_LEN and np.isfinite(row).all() for row in traces),
            "the four spectrum ports did not produce finite 8192-bin vectors")
    psd, floor, threshold, detected = traces
    require(-120 < float(psd.max()) < 0 and np.ptp(psd) > 20, "PSD is flat or not on the expected dBFS scale")
    available = floor > -200
    require(available.any() and (~available).any() and np.all(floor[available] < 0),
            "local floor is missing or drawn outside its valid channels")
    require(np.array_equal(available, threshold > -200) and
            np.all(threshold[available] - floor[available] >= 2.99),
            "floor plus adaptive threshold does not align with the local floor")
    active = detected > -200
    require(active.any() and (~active).any() and np.array_equal(detected[active], psd[active]),
            "detected channels must overlay the original PSD and mask unselected bins")
    centre = round((FREQUENCY_MHZ - 87.7) * VECTOR_LEN / 20)
    require(active[centre], f"detected-channel trace is missing synthetic {FREQUENCY_MHZ} MHz")
    print(f"PASS  one full-width spectrum, four labelled synthetic traces, {min(read)} vectors consumed")


def verify_readouts(graph):
    payload = graph.record_view.latest()
    require(payload is not None, "the Qt record receiver has not received a completed block")
    record = next((row for row in payload["records"] if row["freq_mhz"] == FREQUENCY_MHZ), None)
    require(record is not None and record["detection_fraction"] == 1.0 and record["obw_status"] == "ok"
            and 100 <= record["obw_khz"] <= 200, "synthetic row is missing presence or a valid OBW")
    table = graph.measurement_table.table
    require(table.rowCount() > 0 and graph.measurement_table.block_index == payload["block_index"],
            "measurement table did not display the latest recorded block")
    columns = {table.horizontalHeaderItem(i).text(): i for i in range(table.columnCount())}
    require(all(title in columns for title in ("MHz", "Presence %", "OBW 99% kHz", "OBW status")),
            f"measurement table has unexpected columns: {tuple(columns)}")
    row = next((i for i in range(table.rowCount()) if table.item(i, columns["MHz"]).text()
                == f"{FREQUENCY_MHZ:.1f}"), None)
    require(row is not None and table.item(row, columns["Presence %"]).text() == "100"
            and table.item(row, columns["OBW status"]).text() == "ok"
            and table.item(row, columns["OBW 99% kHz"]).text() == f"{record['obw_khz']:.1f}",
            "Qt row did not render the synthetic presence and valid occupied bandwidth")
    card = graph.deviation_card
    require(record["dev_status"] == "ok" and card.p99.text().startswith(f"{record['dev_p99_hz'] / 1000:.1f} kHz")
            and card.central_range.text().endswith(" Hz") and card.exceedance.text().endswith("%"),
            f"Qt deviation card did not populate from the selected frequency: {card.status.text()}")
    print("PASS  table presence and valid OBW, deviation card, default volume 2%")


def verify_waterfall(graph, app):
    import numpy as np
    from PyQt5 import QtCore
    from fm_waterfall import BIN_COUNT, SPAN_MHZ, rf_x

    waterfall = graph.waterfall
    waterfall.refresh()
    require(waterfall.history.last_window is not None and waterfall.history.last_window >= 99,
            "waterfall did not receive live PSD windows from the generated graph")
    history = waterfall.history.newest_first()
    require(history.any(axis=1).all(), "waterfall still had blank rows after the finite 12 s input")
    latest = history[0]
    centre_mhz = waterfall.centre_mhz
    width_mhz = SPAN_MHZ / BIN_COUNT
    carrier = round((FREQUENCY_MHZ - (centre_mhz - SPAN_MHZ / 2)) / width_mhz)
    radius = round(0.06 / width_mhz)
    require(latest[carrier - radius:carrier + radius].max() > np.median(latest) + 30,
            "synthetic strong carrier is not visible in its waterfall frequency band")

    def verify_alignment(freq):
        app.processEvents()
        plot = waterfall.plot_rect()
        canvas = waterfall.canvas
        content = QtCore.QRectF(canvas.contentsRect())
        waterfall_start = waterfall.mapToGlobal(QtCore.QPoint()).x()
        canvas_start = canvas.mapToGlobal(QtCore.QPoint()).x()
        require(abs((waterfall_start + rf_x(plot, centre_mhz, freq)) -
                    (canvas_start + rf_x(content, centre_mhz, freq))) <= 1,
                "waterfall bins and tuning marker are not aligned to the spectrum canvas")
        require(waterfall.selected_mhz == graph.spectrum_zones.selected_mhz == freq,
                "the selected frequency is not synchronized between the spectrum and waterfall")

    verify_alignment(FREQUENCY_MHZ)
    graph.resize(1024, 820)
    require(graph.operator_controls.tune(95.7), "could not retune the synthetic operator panel")
    verify_alignment(95.7)
    require(graph.operator_controls.tune(FREQUENCY_MHZ), "could not restore the initial frequency")
    graph.resize(1280, 950)
    verify_alignment(FREQUENCY_MHZ)
    print("PASS  real PSD rows feed the waterfall, synthetic RF peak aligns on resize and retune")


def run(work, screenshot):
    # Do not use the desktop session, GNURadio/Qt user settings, or the host audio device.
    for name, value in (("QT_QPA_PLATFORM", "offscreen"), ("XDG_CONFIG_HOME", work / "config"),
                        ("XDG_STATE_HOME", work / "state"), ("XDG_CACHE_HOME", work / "cache"),
                        ("MPLCONFIGDIR", work / "matplotlib")):
        os.environ[name] = str(value)
    sys.path.insert(0, str(ROOT / "generated"))
    from PyQt5 import QtWidgets
    from gnuradio import blocks, gr
    import fm_full

    app = QtWidgets.QApplication([])
    argv = ["fm_full.py", "--synth", "--seconds", "12", "--freq", str(FREQUENCY_MHZ), "--work", str(work / "run")]
    with patch.object(sys, "argv", argv), patch.object(fm_full.audio, "sink",
                                                       lambda *_args: blocks.null_sink(gr.sizeof_float)):
        graph = fm_full.fm_full()
    fm_full.snippets_main_after_init(graph)
    verify_layout(graph, QtWidgets)
    verify_history()
    probes = [blocks.probe_signal_vf(VECTOR_LEN) for _ in TRACE_LABELS]
    for port, probe in enumerate(probes):
        graph.connect((graph.psd, port), probe)

    # Use the generated widgets/timers, but let assertions inspect them before the usual finite-run auto-close.
    done = Event()
    failures = []
    wait = graph.wait

    def wait_for_graph():
        try:
            wait()
        except Exception as exc:
            failures.append(exc)
        finally:
            done.set()

    graph.wait = done.wait
    graph.resize(1280, 950)
    graph.show()
    graph.start()
    Thread(target=wait_for_graph, daemon=True).start()
    try:
        wait_for(app, done.is_set, 60, "finite synthetic scheduler did not finish")
        if failures:
            raise failures[0]
        verify_curves(graph, probes)
        wait_for(app, lambda: graph.measurement_table.table.rowCount() > 0
                 and graph.deviation_card.p99.text() != "—", 2, "Qt did not receive the table and card data")
        verify_readouts(graph)
        if screenshot is not None:
            require(graph.grab().save(str(screenshot), "PNG"), f"could not save screenshot: {screenshot}")
        verify_waterfall(graph, app)
    finally:
        if not done.is_set():
            graph.stop()
        if done.wait(5):
            graph.close()  # The generated close handler writes the final records and summary.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshot", type=Path, help="optional PNG of the populated offscreen panel")
    args = parser.parse_args()
    if not (ROOT / "generated" / "fm_full.py").is_file():
        parser.error("build the fm-full graphs first with tools/build.py")
    with TemporaryDirectory(prefix="fm-full-spectrum-") as tmp:
        run(Path(tmp), args.screenshot)


if __name__ == "__main__":
    main()

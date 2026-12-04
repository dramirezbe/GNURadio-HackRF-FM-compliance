#!/usr/bin/env python3
"""Verify the fm_psd block (contracts sections 3 to 9 and 12) with headless runs (no Qt).

Builds the graphs first (tools/build.py), then, one line per check:
  a  synth 3 s: the 7 stations are detected in every window (fraction >= 0.95), no other position is detected
     (no neighbour, no edge zone position), channel power within 0.5 dB of the truth (level + effective floor).
  b  normalisation: a pure tone of 0.5 amplitude (-6.02 dBFS) reads its level within 0.1 dB in the PSD display.
  c  CFAR unit tests (pure numpy): the tie rule (lower frequency wins), edge positions use only usable cells,
     fewer than 6 usable cells gives floor_unavailable.
  d  OBW of the synthetic stations from one full block: status ok for 91.7, 95.7 and 99.7 (margin >= 20 dB),
     OBW between 100 and 200 kHz; not_measured for an empty position.
  e  one full block (10 s synth) gives a psd_block with every section 12 field and the right types.
  f  database capture 01 (cached; centre 98.0 MHz) runs; the detected positions are printed (no pass or fail).
  g  wall time of the 10 s database run (real-time source) is about 10 s (9 to 12 s); the synth wall time is info only.

Usage (from flows/fm-full/):  uv run python tools/verify_psd.py
Exit status 0 when every check passes, 1 otherwise. Run files go to runs/verify_psd/ (not committed); the database
cache is runs/inputs/ (copy or symlink it from the main checkout when the worktree has none).
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generated"))

FS = 20_000_000
N = 8192
WINDOW = N * 244
STATIONS_FILE = ROOT / "manizales_stations.json"
LIVE_CENTRE = 97_700_000
TOL_DB = 0.5
SYNTH_STATIONS = [(91.7, -20.0), (95.7, -30.0), (99.7, -40.0), (101.2, -35.0), (101.7, -45.0),
                  (103.7, -52.0), (105.7, -45.0)]
RESULTS = []


def report(tag, ok, text):
    RESULTS.append((tag, ok))
    print(f"{'ok  ' if ok else 'FAIL'}  {tag}  {text}", flush=True)


def pos_index(freq_mhz, centre=LIVE_CENTRE):
    return int(round((freq_mhz * 1e6 - centre) / 100_000)) + 98


def db(x):
    return 10 * np.log10(x)


def build():
    proc = subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout + proc.stderr, file=sys.stderr)
        raise SystemExit("error: build.py failed")


class Collector:
    """Message sink that keeps the psd_window and psd_block messages as Python values (created lazily so that the
    module imports without GNU Radio when only --help is asked)."""

    @staticmethod
    def make():
        import pmt
        from gnuradio import gr

        class _Collector(gr.basic_block):
            def __init__(self):
                gr.basic_block.__init__(self, "verify collector", in_sig=None, out_sig=None)
                self.windows = []
                self.blocks = []
                self.message_port_register_in(pmt.intern("window"))
                self.message_port_register_in(pmt.intern("block"))
                self.set_msg_handler(pmt.intern("window"), self.on_window)
                self.set_msg_handler(pmt.intern("block"), self.on_block)

            def on_window(self, msg):
                self.windows.append(pmt.to_python(msg))

            def on_block(self, msg):
                self.blocks.append(pmt.to_python(msg))

        return _Collector()


def run_chain(source_kwargs, seconds, work, light=False):
    """Source (fm_source) -> head -> fm_psd in a plain top block. Returns the collected messages and the sinks.
    light=True: the display outputs go to null sinks and no message is collected (wall time measurement only)."""
    import pmt  # noqa: F401  (imported here so that the GNU Radio runtime is loaded before the blocks)
    from gnuradio import gr, blocks
    import fm_source
    import fm_psd

    tb = gr.top_block()
    src = fm_source.fm_source(work=str(work), **source_kwargs)
    centre = src.core.cfg["centre_hz"]
    head = blocks.head(gr.sizeof_gr_complex, int(round(seconds * FS)))
    psd = fm_psd.fm_psd(centre_hz=centre, sample_rate=FS, stations_file=str(STATIONS_FILE))
    sizes = (N, N, N, N, 197, 197, 197, 197, 197)
    tb.connect(src, head, psd)
    coll = None
    if light:
        for i, n in enumerate(sizes):
            tb.connect((psd, i), blocks.null_sink(gr.sizeof_float * n))
        sinks = []
    else:
        coll = Collector.make()
        sinks = [blocks.vector_sink_f(n) for n in sizes]
        for i, sink in enumerate(sinks):
            tb.connect((psd, i), sink)
        tb.msg_connect((psd, "psd_window"), (coll, "window"))
        tb.msg_connect((psd, "psd_block"), (coll, "block"))
    t0 = time.monotonic()
    tb.run()
    wall = time.monotonic() - t0
    if light:
        return dict(windows=[], blocks=[], sinks=[], centre=centre, wall=wall)
    # A partial last block is emitted at stop(), which GNU Radio does not deliver after the run: read it back.
    last = getattr(psd.analysis, "last_block", None)
    blocks_seen = {int(b["block_index"]): b for b in coll.blocks}
    if last is not None:
        msg = pmt.to_python(last)
        blocks_seen.setdefault(int(msg["block_index"]), msg)
    return dict(windows=coll.windows, blocks=[blocks_seen[k] for k in sorted(blocks_seen)],
                sinks=[np.array(s.data()) for s in sinks], centre=centre, wall=wall)


def check_synth_3s(work):
    import fm_source_lib as lib
    out = run_chain(dict(source="synth", meta="", db_capture=1, amp_db=14, lna_db=32, vga_db=20,
                         synth_gain_db=0.0), 3.0, work)
    wins = out["windows"]
    if len(wins) < 25:
        report("a", False, f"only {len(wins)} windows in 3 s")
        return
    det = np.array([w["detected"] for w in wins], dtype=bool)
    cp = np.array([w["channel_power_dbfs"] for w in wins], dtype=float)
    idx = [pos_index(f) for f, _ in SYNTH_STATIONS]
    frac = det[:, idx].mean(axis=0)
    others = det.copy()
    others[:, idx] = False
    stray = int(others.sum())
    edge_hits = int(det[:, [i for i in range(197) if abs(i - 98) > 80]].sum())
    worst_db = 0.0
    lines = []
    for (f, lvl), i in zip(SYNTH_STATIONS, idx):
        f_rel = f * 1e6 - LIVE_CENTRE
        truth = db(10 ** (lvl / 10) + 10 ** (lib.effective_floor_dbfs(f_rel) / 10))
        measured = float(np.mean(cp[:, i]))
        worst_db = max(worst_db, abs(measured - truth))
        lines.append(f"{f}:{frac[idx.index(i)]:.2f}/{measured - truth:+.2f}")
    ok = bool(np.all(frac >= 0.95)) and stray == 0 and edge_hits == 0 and worst_db <= TOL_DB
    report("a", ok, f"{len(wins)} windows; detection fraction and channel power error (dB) per station: "
           + " ".join(lines) + f"; stray detections {stray}, edge {edge_hits}")


def check_tone(work):
    from gnuradio import gr, blocks, analog
    import fm_psd
    amp = 0.5
    tb = gr.top_block()
    src = analog.sig_source_c(FS, analog.GR_SIN_WAVE, 1.0e6, amp, 0.0)
    head = blocks.head(gr.sizeof_gr_complex, WINDOW * 5)
    psd = fm_psd.fm_psd(centre_hz=LIVE_CENTRE, sample_rate=FS, stations_file="")
    sinks = [blocks.vector_sink_f(n) for n in (N, N, N, N, 197, 197, 197, 197, 197)]
    tb.connect(src, head, psd)
    for i, s in enumerate(sinks):
        tb.connect((psd, i), s)
    tb.run()
    sink = sinks[0]
    rows = np.array(sink.data()).reshape(-1, N)
    level = db(np.sum(10 ** (rows[-1] / 10)))
    expected = db(amp * amp)
    report("b", abs(level - expected) <= 0.1,
           f"tone {amp} ({expected:.2f} dBFS) reads {level:.2f} dBFS in the PSD display (tolerance 0.1 dB)")


def check_cfar():
    import fm_psd_analysis as an
    usable = an.geometry(LIVE_CENTRE)["usable"]
    fails = []
    # (c1) tie rule: two equal neighbours above the floor, the lower frequency is detected
    c_db = np.full(197, -60.0)
    c_db[98] = c_db[99] = -30.0
    floor, thr, margin = an.cfar(c_db, usable)
    det = an.detect(10 ** (c_db / 10), usable, margin, thr)
    if not (det[98] and not det[99] and int(det.sum()) == 1):
        fails.append("tie rule")
    # (c2) edge positions use only usable reference cells: unusable cells are set far below the floor
    c_db = np.full(197, -60.0)
    c_db[~usable] = -100.0
    floor, thr, margin = an.cfar(c_db, usable)
    if not (abs(floor[17] + 60.0) < 1e-9 and abs(floor[13] + 60.0) < 1e-9):
        fails.append("edge uses only usable cells")
    # (c3) fewer than 6 usable reference cells: floor unavailable, no detection there
    if np.isfinite(floor[12]) or np.isfinite(thr[12]) or np.isfinite(margin[12]):
        fails.append("floor_unavailable below 6 cells")
    if np.isfinite(floor[10]):
        fails.append("floor_unavailable at m=-88")
    if abs(thr[98] - 3.0) > 1e-9:
        fails.append("threshold minimum 3 dB")
    report("c", not fails, "CFAR unit tests: tie rule, usable-only edge references, 6-cell minimum"
           + ("" if not fails else ": " + ", ".join(fails)))


def check_obw(out):
    blk = out["blocks"][0] if out["blocks"] else None
    if blk is None:
        report("d", False, "no psd_block")
        return
    status = blk["obw_status"]
    obw = np.asarray(blk["obw_khz"], dtype=float)
    margin = np.asarray(blk["margin_db"], dtype=float)
    parts, ok = [], True
    for f in (91.7, 95.7, 99.7):
        i = pos_index(f)
        good = status[i] == "ok" and margin[i] >= 20.0 and 100.0 <= obw[i] <= 200.0
        ok &= good
        parts.append(f"{f} {status[i]} margin {margin[i]:.1f} dB obw {obw[i]:.0f} kHz")
    empty = pos_index(93.7)
    ok &= status[empty] == "not_measured"
    parts.append(f"93.7 {status[empty]}")
    report("d", ok, "; ".join(parts))


def check_block_fields(out):
    blocks_ = out["blocks"]
    if not blocks_:
        report("e", False, "no psd_block")
        return
    blk = blocks_[0]
    expected = {"block_index": int, "windows": int, "block_start_s": float, "freq_mhz": "f32",
                "usable": "bool", "detection_fraction": "f32", "channel_power_dbfs": "f32",
                "local_floor_dbfs": "f32", "threshold_db": "f32", "margin_db": "f32", "floor_windows": "int",
                "obw_khz": "f32", "obw_status": "str"}
    problems = []
    for key, kind in expected.items():
        if key not in blk:
            problems.append(f"missing {key}")
            continue
        val = blk[key]
        if kind is int and not isinstance(val, int):
            problems.append(f"{key} not int")
        elif kind is float and not isinstance(val, float):
            problems.append(f"{key} not float")
        elif kind == "f32" and (not isinstance(val, np.ndarray) or val.dtype != np.float32 or len(val) != 197):
            problems.append(f"{key} not f32[197]")
        elif kind == "bool" and (len(val) != 197 or not all(isinstance(v, bool) for v in val)):
            problems.append(f"{key} not bool[197]")
        elif kind == "int" and (len(val) != 197 or not all(isinstance(v, int) for v in val)):
            problems.append(f"{key} not int[197]")
        elif kind == "str" and (len(val) != 197 or not all(isinstance(v, str) for v in val)):
            problems.append(f"{key} not str[197]")
    if blk["windows"] != 100 or blk["block_index"] != 0:
        problems.append(f"expected block 0 with 100 windows, got {blk['block_index']} / {blk['windows']}")
    if abs(float(blk["block_start_s"])) > 1e-9:
        problems.append("block_start_s of block 0 is not 0")
    wins = out["windows"]
    if wins and wins[0]["t_samples"] != WINDOW:
        problems.append("t_samples of window 0 is not the window end")
    report("e", not problems, "psd_block with the section 12 fields and types"
           + ("" if not problems else ": " + "; ".join(problems)))


def print_database(out):
    blk = out["blocks"][0]
    frac = np.asarray(blk["detection_fraction"], dtype=float)
    freq = np.asarray(blk["freq_mhz"], dtype=float)
    cp = np.asarray(blk["channel_power_dbfs"], dtype=float)
    margin = np.asarray(blk["margin_db"], dtype=float)
    status = blk["obw_status"]
    obw = np.asarray(blk["obw_khz"], dtype=float)
    rows = []
    for i in np.nonzero(frac >= 0.5)[0]:
        extra = f"OBW {obw[i]:.0f} kHz" if status[i] == "ok" else status[i]
        rows.append(f"{freq[i]:.1f} MHz det {100 * frac[i]:.0f}% power {cp[i]:.1f} dBFS margin {margin[i]:.1f} dB "
                    f"{extra}")
    wins = out["windows"]
    loops = sum(1 for w in wins if w.get("loop_boundary"))
    # Contract §12: the PSD flag may be one window late (tag offsets are rounded by the vector chain).
    flagged = sorted(w["window"] for w in wins if w.get("loop_boundary"))
    length = out.get("file_samples", 26214400)
    expected = [k * length // 1998848 for k in range(1, 50) if k * length < len(wins) * 1998848]
    late_ok = len(flagged) == len(expected) and all(f - e in (0, 1) for f, e in zip(flagged, expected))
    if not late_ok:
        report("f.loop", False, f"loop windows {flagged} vs expected {expected} (same or one later)")
    detail = "; ".join(rows) if rows else "none"
    report("f", True, f"database capture 01 centre {out['centre'] / 1e6:.1f} MHz, {len(wins)} windows, "
           f"{loops} windows with a loop wrap; detected positions (informative): {detail}")


def main():
    build()
    run_root = ROOT / "runs" / "verify_psd"
    if run_root.exists():
        shutil.rmtree(run_root)
    run_root.mkdir(parents=True)

    check_synth_3s(run_root / "synth3")
    check_tone(run_root / "tone")
    check_cfar()

    synth10 = run_chain(dict(source="synth", meta="", db_capture=1, amp_db=14, lna_db=32, vga_db=20,
                             synth_gain_db=0.0), 10.0, run_root / "synth10")
    check_obw(synth10)
    check_block_fields(synth10)
    print(f"info  synth 10 s run took {synth10['wall']:.2f} s wall time (the synthetic generator runs below real time)")

    db_out = run_chain(dict(source="database", meta="", db_capture=1, amp_db=None, lna_db=None, vga_db=None,
                            synth_gain_db=0.0), 10.0, run_root / "database01")
    print_database(db_out)
    light = run_chain(dict(source="database", meta="", db_capture=1, amp_db=None, lna_db=None, vga_db=None,
                           synth_gain_db=0.0), 10.0, run_root / "database01_wall", light=True)
    report("g", 9.0 <= light["wall"] <= 12.0,
           f"10 s database run with fm_psd (display to null sinks) took {light['wall']:.2f} s wall time")

    failed = [tag for tag, ok in RESULTS if not ok]
    if failed:
        print(f"error: {len(failed)} check(s) failed: {' '.join(failed)}", file=sys.stderr)
        return 1
    print(f"all {len(RESULTS)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

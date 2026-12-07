#!/usr/bin/env python3
"""Run the fm-full hier blocks headless (no Qt, no audio device).

The generated Qt graph also imports this file for configuration and shutdown.
Build the graphs first with tools/build.py. This launcher never builds them.
"""
import argparse
from datetime import datetime, timezone
import math
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
GENERATED = ROOT / "generated"
STATIONS = ROOT / "manizales_stations.json"
FS = 20_000_000
LIVE_CENTRE_HZ = 97_700_000


def parse(argv, *, headless):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--real", dest="source", action="store_const", const="hackrf")
    mode.add_argument("--synth", dest="source", action="store_const", const="synth")
    mode.add_argument("--database", dest="source", action="store_const", const="database")
    capture = parser.add_mutually_exclusive_group()
    capture.add_argument("--capture", type=int, choices=range(1, 20), metavar="N")
    capture.add_argument("--meta", type=Path, metavar="PATH")
    parser.add_argument("--work", type=Path)
    parser.add_argument("--seconds", type=float)
    parser.add_argument("--amp", type=int, choices=(0, 14))
    parser.add_argument("--lna", type=int, choices=range(0, 41, 8))
    parser.add_argument("--vga", type=int, choices=range(0, 63, 2), metavar="DB")
    parser.add_argument("--measurement-min-margin-db", type=float, default=20.0, metavar="DB",
                        help="minimum PSD margin for OBW and deviation (default: %(default)g dB)")
    parser.add_argument("--synth-gain", type=float, metavar="DB")
    parser.add_argument("--synth-strong-demod", action="store_true",
                        help="raise the CNR of selected synthetic deviation fixtures")
    parser.add_argument("--synth-iq-gain", type=float, metavar="DB",
                        help="HackRF-like IQ gain imbalance of the synthetic source (default 0)")
    parser.add_argument("--synth-iq-phase", type=float, metavar="DEG",
                        help="HackRF-like IQ phase imbalance of the synthetic source (default 0)")
    parser.add_argument("--demod", action="store_true", help="enable demod at startup")
    parser.add_argument("--freq", type=float, metavar="MHZ", help="tune and enable demod at startup")
    args = parser.parse_args(argv)
    if args.source != "database" and (args.meta is not None or args.capture is not None):
        parser.error("--capture and --meta apply only to --database")
    if args.meta is not None and args.meta.suffix != ".sigmf-meta":
        parser.error("--meta needs a .sigmf-meta file")
    if args.source != "hackrf" and any(x is not None for x in (args.amp, args.lna, args.vga)):
        parser.error("gain settings apply only to --real")
    synth_only = (args.synth_gain, args.synth_iq_gain, args.synth_iq_phase)
    if args.source != "synth" and (any(x is not None for x in synth_only) or args.synth_strong_demod):
        parser.error("synthetic settings apply only to --synth")
    for name, value, limit in (("--synth-gain", args.synth_gain, math.inf), ("--synth-iq-gain", args.synth_iq_gain, 3.0),
                               ("--synth-iq-phase", args.synth_iq_phase, 20.0)):
        if value is not None and not (math.isfinite(value) and abs(value) <= limit):
            parser.error(f"{name} must be finite" + ("" if limit == math.inf else f" and within ±{limit:g}"))
    if not math.isfinite(args.measurement_min_margin_db) or args.measurement_min_margin_db < 0:
        parser.error("--measurement-min-margin-db must be finite and non-negative")
    if args.seconds is not None and (not math.isfinite(args.seconds) or not 1 / FS <= args.seconds < 2**62 / FS):
        parser.error("--seconds must be finite and represent at least one sample")
    if headless and args.seconds is None:
        parser.error("--seconds is required for a headless run")
    return parser, args


def configure(argv, *, headless=False):
    parser, args = parse(argv, headless=headless)
    if not (GENERATED / "fm_records.py").is_file():
        raise SystemExit("error: build the fm-full graphs first with tools/build.py")
    if str(GENERATED) not in sys.path:
        sys.path.insert(0, str(GENERATED))
    from fm_demod_lib import freq_problem

    centre = LIVE_CENTRE_HZ
    detail = {}
    meta = args.meta.resolve() if args.meta else None
    capture = args.capture if args.capture is not None else 1
    if args.source == "database":
        from fm_source_lib import repository_pair, sigmf_check

        pair = meta if meta is not None else repository_pair(capture)
        _, centre, _ = sigmf_check(pair, pair.with_suffix(".sigmf-data"))
        detail = {"meta": str(meta)} if meta is not None else {"capture": capture}
    freq = args.freq if args.freq is not None else 99.7
    if args.freq is None and freq_problem(freq, centre):
        freq = centre / 1e6
    problem = freq_problem(freq, centre)
    if problem:
        parser.error(f"--freq {freq}: {problem}")

    started = datetime.now(timezone.utc)
    run_id = started.strftime("%Y%m%d_%H%M%S") + "_" + args.source
    work = (args.work or ROOT / "runs" / run_id).resolve()
    if args.source == "synth":
        detail = {"synth_truth": str(work / "synth_truth.json")}
    gains = None
    if args.source == "hackrf":
        gains = dict(amp_db=14 if args.amp is None else args.amp,
                     lna_db=32 if args.lna is None else args.lna,
                     vga_db=20 if args.vga is None else args.vga)
    work.mkdir(parents=True, exist_ok=True)
    return dict(source=args.source, centre_hz=int(centre), capture=capture, meta=str(meta) if meta else "",
                seconds=args.seconds, sample_limit=0 if args.seconds is None else round(args.seconds * FS),
                synth_gain_db=0.0 if args.synth_gain is None else args.synth_gain,
                synth_strong_demod=args.synth_strong_demod,
                synth_iq_gain_db=0.0 if args.synth_iq_gain is None else args.synth_iq_gain,
                synth_iq_phase_deg=0.0 if args.synth_iq_phase is None else args.synth_iq_phase,
                demod=args.demod or args.freq is not None,
                freq_mhz=freq, work=str(work), gains=gains, source_detail=detail, run_id=run_id,
                started_utc=started.isoformat(), stations=str(STATIONS),
                measurement_min_margin_db=args.measurement_min_margin_db,
                **(gains or dict(amp_db=None, lna_db=None, vga_db=None)))


def configure_demod(dm):
    """The generated hier setters alone only update wrapper attributes."""
    dm.set_enabled = dm.core.set_enabled
    dm.set_freq_mhz = dm.core.set_freq_mhz
    dm.set_volume = dm.core.set_volume
    dm.core.enable_watermarks()


def finalize(graph):
    """Call after the scheduler has stopped, including on a finite graph's natural end."""
    join = graph.records.join
    meter = graph.src.core.stamp
    analysis = graph.psd.analysis
    join.replay_pending(psd_windows=analysis.recent_windows, psd_blocks=analysis.recent_blocks,
                        source_status=meter.recent_status, demod_windows=graph.dm.core.win.recent_windows)
    return join.finish(meter.processed, final_status=meter.final_status)


def run_headless(config):
    from gnuradio import blocks, gr
    from fm_demod import fm_demod
    from fm_psd import fm_psd
    from fm_records import fm_records
    from fm_source import fm_source

    p = config
    tb = gr.top_block("fm-full (headless)", catch_exceptions=False)
    tb.src = fm_source(source=p["source"], meta=p["meta"], db_capture=p["capture"], amp_db=p["amp_db"],
                       lna_db=p["lna_db"], vga_db=p["vga_db"], work=p["work"], synth_gain_db=p["synth_gain_db"],
                       sample_limit=p["sample_limit"], synth_strong_demod=p["synth_strong_demod"],
                       synth_iq_gain_db=p["synth_iq_gain_db"], synth_iq_phase_deg=p["synth_iq_phase_deg"])
    tb.psd = fm_psd(centre_hz=p["centre_hz"], sample_rate=FS, stations_file=p["stations"],
                    measurement_min_margin_db=p["measurement_min_margin_db"])
    tb.dm = fm_demod(centre_hz=p["centre_hz"], sample_rate=FS, enabled=p["demod"], freq_mhz=p["freq_mhz"])
    tb.records = fm_records(source=p["source"], centre_hz=p["centre_hz"], sample_rate=FS,
                            stations_file=p["stations"], work=p["work"], run_id=p["run_id"],
                            started_utc=p["started_utc"], seconds=p["seconds"], gains=p["gains"],
                            source_detail=p["source_detail"], expect_demod=True,
                            measurement_min_margin_db=p["measurement_min_margin_db"])
    configure_demod(tb.dm)
    # fm_source limits finite runs before the quality split. A second wideband head adds a copy
    # and a small scheduler buffer between the stamp and its consumers.
    tb.connect(tb.src, tb.psd)
    tb.connect(tb.src, tb.dm)
    for branch, widths in ((tb.psd, [8192] * 4 + [197] * 5), (tb.dm, [1] * 3)):
        # Drain every stream port without Qt, retaining only the messages used by records.
        for port, width in enumerate(widths):
            tb.connect((branch, port), blocks.null_sink(gr.sizeof_float * width))
    for branch, out in ((tb.src, "source_status"), (tb.psd, "psd_window"), (tb.psd, "psd_block"),
                        (tb.dm, "demod_window")):
        tb.msg_connect(branch, out, tb.records, out)
    tb.start()
    tb.wait()
    return finalize(tb)


def main(argv=None):
    p = configure(argv, headless=True)
    run_headless(p)
    print(f"run: {p['work']}", flush=True)


if __name__ == "__main__":
    main()

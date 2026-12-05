#!/usr/bin/env python3
"""Verify the fm_demod block (contracts section 10 and 12) headless: no Qt, no audio device.

Builds the graphs first (tools/build.py), then runs the hier blocks from generated/ in plain top blocks:
  a  synth at 99.7 (75 kHz) and 95.7 (50 kHz): median p99_hz within 3 kHz of the deviation, median offset_hz within
     200 Hz of 0, first two windows flagged startup.
  b  retune 99.7 -> 101.2 while on: the next two windows are startup, then the median p99_hz is about 50 kHz.
  c  off: no demod_window message while disabled; the first window after re-enabling ends one window (400 000
     source samples) from the expected source time (the enable index plus the 50 ms discard).
  d  110.0 MHz (outside the usable zone) is refused with a printed warning and the previous frequency is kept.
  e  audio at 99.7 at 48 kHz: the FFT peak is at 1 kHz +/- 20 Hz.
  f  database capture 01 (cached or downloaded), 10 s with demod on: wall time about 10 s (real time).

Usage (from flows/fm-full/, with a Python that has GNU Radio, e.g. /usr/bin/python3 or the repo environment):
    python3 tools/verify_demod.py [--skip-build] [--only a|b|c|d|e|f]
Exit status 0 when every check passes, 1 otherwise. Run files go to runs/verify_demod/ (not committed).
Note: the synthetic source runs slower than real time (generator-bound), so the synthetic checks count source
samples instead of seconds; only check f measures wall time (database source, throttled to real time).
"""
import argparse
import contextlib
import io
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generated"))
RUNS = ROOT / "runs" / "verify_demod"
FS = 20_000_000
CENTRE_SYNTH = 97_700_000
CENTRE_DB = 98_000_000
DECIM = 50
WINDOW_SAMPLES = 8000 * DECIM          # one 20 ms window in source samples
DISCARD_SAMPLES = 20_000 * DECIM       # the 50 ms discard in source samples
TOL_DEV_HZ = 3000.0
TOL_OFFSET_HZ = 200.0

import gnuradio  # noqa: E402  (GNU Radio must be importable)
from gnuradio import blocks, gr  # noqa: E402
import pmt  # noqa: E402


def bind(dm):
    """The GRC wrapper's runtime setters are plain attributes; the flow binds them to the core (as the test graph)."""
    dm.set_enabled = dm.core.set_enabled
    dm.set_freq_mhz = dm.core.set_freq_mhz
    dm.set_volume = dm.core.set_volume


class Counter(gr.sync_block):
    """Sink on the source output: counts the source samples (the source index of the stream)."""

    def __init__(self):
        gr.sync_block.__init__(self, "verify counter", in_sig=[np.complex64], out_sig=None)
        self.n = 0

    def work(self, input_items, output_items):
        self.n += len(input_items[0])
        return len(input_items[0])


class Collect(gr.basic_block):
    """Records every demod_window message with the wall time and the source sample count at its arrival."""

    def __init__(self, counter):
        gr.basic_block.__init__(self, "verify collect", in_sig=None, out_sig=None)
        self.message_port_register_in(pmt.intern("in"))
        self.set_msg_handler(pmt.intern("in"), self.handle)
        self.counter = counter
        self.rows = []

    def handle(self, msg):
        row = {}
        for key in ("window", "t_samples", "freq_mhz", "peak_hz", "p99_hz", "offset_hz", "startup",
                    "phase_near_wrap", "nonfinite", "loop_boundary"):
            row[key] = pmt.to_python(pmt.dict_ref(msg, pmt.intern(key), pmt.PMT_NIL))
        row["arrival_samples"] = self.counter.n
        row["arrival_wall"] = time.monotonic()
        self.rows.append(row)


class Scenario:
    """A source, a demod and the probes of one top block."""

    def __init__(self, source_kwargs, enabled, freq_mhz, centre_hz, volume=0.5, seconds=None):
        from fm_source import fm_source
        from fm_demod import fm_demod

        if seconds is not None:
            source_kwargs = dict(source_kwargs, sample_limit=round(seconds * FS))
        self.src = fm_source(**source_kwargs)
        self.dm = fm_demod(enabled=enabled, freq_mhz=freq_mhz, volume=volume, centre_hz=centre_hz,
                           sample_rate=FS)
        bind(self.dm)
        self.counter = Counter()
        self.collect = Collect(self.counter)
        self.audio = blocks.vector_sink_f()
        self.p99 = blocks.vector_sink_f()
        self.peak = blocks.vector_sink_f()
        self.tb = gr.top_block()
        if seconds is None:
            self.tb.connect(self.src, self.counter)
            self.tb.connect(self.src, self.dm)
        else:
            head = blocks.head(gr.sizeof_gr_complex, int(round(seconds * FS)))
            self.head = head
            self.tb.connect(self.src, head)
            self.tb.connect(head, self.counter)
            self.tb.connect(head, self.dm)
        self.tb.connect((self.dm, 0), self.audio)
        self.tb.connect((self.dm, 1), self.p99)
        self.tb.connect((self.dm, 2), self.peak)
        self.tb.msg_connect(self.dm, "demod_window", self.collect, "in")

    def start(self):
        self.tb.start()

    def wait_samples(self, target, timeout=300.0):
        """Block until the source has produced target samples (the synthetic source runs slower than real time)."""
        t0 = time.monotonic()
        while self.counter.n < target:
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(f"source at {self.counter.n} of {target} samples")
            time.sleep(0.01)

    def stop(self):
        self.tb.stop()
        self.tb.wait()


def synth_kwargs(work):
    return dict(source="synth", work=str(work), synth_gain_db=0, synth_strong_demod=True)


def median(values):
    return float(np.median(values)) if len(values) else float("nan")


def check_station(results, name, freq_mhz, deviation_hz, seconds_samples=FS * 4):
    work = RUNS / name
    s = Scenario(synth_kwargs(work), True, freq_mhz, CENTRE_SYNTH)
    s.start()
    s.wait_samples(seconds_samples)
    s.stop()
    rows = s.collect.rows
    valid = [r for r in rows if not (r["startup"] or r["phase_near_wrap"] or r["nonfinite"])]
    p99 = median([r["p99_hz"] for r in valid])
    off = median([r["offset_hz"] for r in valid])
    startup_ok = len(rows) >= 3 and rows[0]["startup"] and rows[1]["startup"] and not rows[2]["startup"]
    ok = abs(p99 - deviation_hz) <= TOL_DEV_HZ and abs(off) <= TOL_OFFSET_HZ and startup_ok
    results.append((f"a.{name}", ok,
                    f"{len(rows)} windows; median p99 {p99 / 1e3:.2f} kHz (deviation {deviation_hz / 1e3:.0f} kHz, "
                    f"tol 3 kHz); median offset {off:.1f} Hz; first two startup {startup_ok}"))


def check_retune(results):
    work = RUNS / "b_retune"
    s = Scenario(synth_kwargs(work), True, 99.7, CENTRE_SYNTH)
    s.start()
    s.wait_samples(FS * 2)
    before = len(s.collect.rows)
    s.dm.set_freq_mhz(101.2)
    s.wait_samples(FS * 4)
    s.stop()
    after = s.collect.rows[before:]
    startup_ok = len(after) >= 3 and after[0]["startup"] and after[1]["startup"] and not after[2]["startup"]
    later = [r["p99_hz"] for r in after[2:] if not (r["phase_near_wrap"] or r["nonfinite"])]
    p99 = median(later)
    ok = startup_ok and abs(p99 - 50_000) <= TOL_DEV_HZ and all(r["freq_mhz"] == 101.2 for r in after)
    results.append(("b.retune", ok, f"{len(after)} windows after the retune; first two startup {startup_ok}; "
                    f"median p99 {p99 / 1e3:.2f} kHz (expect 50 kHz, tol 3 kHz)"))


def check_off(results):
    work = RUNS / "c_off"
    s = Scenario(synth_kwargs(work), True, 99.7, CENTRE_SYNTH)
    s.start()
    s.wait_samples(FS * 1.5)
    s.dm.set_enabled(False)
    t_off = time.monotonic()
    s.wait_samples(FS * 2.5)
    s.dm.set_enabled(True)
    enable_samples = s.counter.n
    s.wait_samples(FS * 4)
    s.stop()
    # Windows that arrived while off (a 50 ms grace after the disable for windows in flight).
    silent = [r for r in s.collect.rows if t_off + 0.05 < r["arrival_wall"] and r["arrival_samples"] < enable_samples]
    first = next((r for r in s.collect.rows if r["arrival_wall"] > t_off and r["arrival_samples"] >= enable_samples),
                 None)
    no_msgs = len(silent) == 0
    if first is None:
        results.append(("c.off", False, f"no window after re-enabling; messages while off: {len(silent)}"))
        return
    expected = enable_samples + DISCARD_SAMPLES + WINDOW_SAMPLES
    err = first["t_samples"] - expected
    t_ok = abs(err) <= WINDOW_SAMPLES
    ok = no_msgs and t_ok and first["startup"]
    results.append(("c.off", ok, f"messages while off {len(silent)}; first window after re-enable t_samples "
                    f"{first['t_samples']} vs expected {expected} (error {err} samples, tol {WINDOW_SAMPLES}); "
                    f"startup {first['startup']}"))


def check_refusal(results):
    work = RUNS / "d_refusal"
    s = Scenario(synth_kwargs(work), False, 99.7, CENTRE_SYNTH)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        s.dm.set_freq_mhz(110.0)
    kept = s.dm.core.current_freq_mhz == 99.7
    warned = "refused" in buf.getvalue()
    ok = kept and warned
    results.append(("d.refusal", ok, f"110.0 MHz: warning printed {warned}, previous 99.7 MHz kept {kept}"))


def check_audio(results):
    work = RUNS / "e_audio"
    s = Scenario(synth_kwargs(work), True, 99.7, CENTRE_SYNTH)
    s.start()
    s.wait_samples(FS * 4)
    s.stop()
    a = np.asarray(s.audio.data(), dtype=np.float64)
    if len(a) < 48_000 * 2:
        results.append(("e.audio", False, f"only {len(a)} audio samples"))
        return
    seg = a[-48_000 * 2:]
    seg = (seg - seg.mean()) * np.hanning(len(seg))
    spec = np.abs(np.fft.rfft(seg))
    freqs = np.fft.rfftfreq(len(seg), 1 / 48_000)
    peak = float(freqs[np.argmax(spec)])
    ok = abs(peak - 1000.0) <= 20.0
    results.append(("e.audio", ok, f"48 kHz audio at 99.7 MHz: FFT peak {peak:.1f} Hz (expect 1000 +/- 20 Hz); "
                    f"{len(a)} samples"))


def check_realtime(results):
    work = RUNS / "f_realtime"
    kw = dict(source="database", db_capture=1, work=str(work))
    try:
        s = Scenario(kw, True, 99.7, CENTRE_DB, seconds=10.0)
    except SystemExit as exc:
        results.append(("f.realtime", False, f"database source unavailable: {exc}"))
        return
    t0 = time.monotonic()
    s.start()
    s.tb.wait()
    wall = time.monotonic() - t0
    windows = len(s.collect.rows)
    ok = 9.5 <= wall <= 11.0 and windows >= 400
    results.append(("f.realtime", ok, f"10 s database run with demod on: wall {wall:.2f} s (expect about 10 s), "
                    f"{windows} windows"))


def main():
    parser = argparse.ArgumentParser(description="Verify the fm_demod block (contracts section 10).")
    parser.add_argument("--skip-build", action="store_true", help="do not run tools/build.py first")
    parser.add_argument("--only", choices=list("abcdef"), help="run one group of checks")
    args = parser.parse_args()
    if not args.skip_build:
        build = subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], capture_output=True, text=True,
                               cwd=str(ROOT))
        if build.returncode:
            print("FAIL build: " + (build.stderr or build.stdout)[-600:])
            return 1
    if RUNS.exists():
        shutil.rmtree(RUNS)
    RUNS.mkdir(parents=True)
    results = []
    groups = {
        "a": lambda r: (check_station(r, "a_99_7", 99.7, 75_000), check_station(r, "a_95_7", 95.7, 50_000)),
        "b": check_retune, "c": check_off, "d": check_refusal, "e": check_audio, "f": check_realtime,
    }
    for key, fn in groups.items():
        if args.only and args.only != key:
            continue
        try:
            fn(results)
        except Exception as exc:  # a failed group is a failed check, not a crash of the verifier
            results.append((f"{key}.error", False, f"{type(exc).__name__}: {exc}"))
    failures = 0
    for name, ok, text in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<13} {text}")
        failures += 0 if ok else 1
    print(f"{len(results) - failures} of {len(results)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

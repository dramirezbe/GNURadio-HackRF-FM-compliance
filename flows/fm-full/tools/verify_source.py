#!/usr/bin/env python3
"""Verify the fm_source block (contracts section 2) with short runs of the test graph.

Builds the graphs first (tools/build.py), then:
  a  synth: averaged spectrum of the source output; the 7 stations sit at their channel power (truth = level +
     effective floor in that channel, tolerance 0.5 dB); empty raster positions stay below their effective
     floor + 6 dB; synth_truth.json matches the contract.
  b  --synth-gain 20 raises the clipping warning; --synth-gain -30 raises weak_peak.
  c  database capture 01 (cached or downloaded): 98.0 MHz at 20 MS/s, loops past 1.31 s (loop_boundary tag after
     the wrap) and t_samples tags every 1 998 848 samples.
  d  a --meta with a wrong sample rate (and a wrong datatype) is refused.
  e  synth with the HackRF-like IQ imbalance (--synth-iq-gain 0.9 --synth-iq-phase 6, the generator-hackrf
     extremes): the truth records alpha, beta and one image per station; every station and the images in empty
     channels sit at their predicted channel power (alpha on the station, beta on its mirror, both on the floor).

Usage (from flows/fm-full/):  uv run python tools/verify_source.py
Exit status 0 when every check passes, 1 otherwise. Run files go to runs/verify_source/ (not committed).
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generated"))
GRAPH = ROOT / "generated" / "fm_source_test.py"
RUNS = ROOT / "runs" / "verify_source"
FS = 20_000_000
CENTRE = 97_700_000
N = 8192
WINDOW = 1_998_848
TOL_DB = 0.5
SYNTH_STATIONS = [(91.7, -20.0), (95.7, -30.0), (99.7, -40.0), (101.2, -35.0), (101.7, -45.0),
                  (103.7, -52.0), (105.7, -45.0)]
SYNTH_DEVIATION_HZ = {91.7: 75000, 95.7: 50000, 99.7: 75000, 101.2: 50000, 101.7: 50000, 103.7: 50000,
                      105.7: 50000}


def floor_dbfs(f_rel):
    return -60.0 + 1.0 * np.sin(2 * np.pi * f_rel / 1.5e6)


def effective_floor_dbfs(f_rel):
    q = 10 ** (10 * np.log10(2 * (1 / 128) ** 2 / 12 * 200e3 / FS) / 10)
    return 10 * np.log10(10 ** (floor_dbfs(f_rel) / 10) + q)


def db(x):
    return 10 * np.log10(x)


def run_graph(args, work, timeout=120):
    cmd = [sys.executable, str(GRAPH)] + [str(a) for a in args] + ["--work", str(work)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(ROOT))
    return proc.returncode, proc.stdout + proc.stderr


def read_lines(path):
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def psd(path):
    """Averaged PSD of the stream, contract section 3: Blackman-Harris, N=8192, P = mean |FFT|^2 / (N * sum w^2)."""
    n = np.arange(N)
    a = [0.35875, 0.48829, 0.14128, 0.01168]
    w = a[0] - a[1] * np.cos(2 * np.pi * n / (N - 1)) + a[2] * np.cos(4 * np.pi * n / (N - 1)) \
        - a[3] * np.cos(6 * np.pi * n / (N - 1))
    s2 = float(np.sum(w * w))
    x = np.memmap(path, dtype=np.complex64, mode="r")
    frames = len(x) // N
    acc = np.zeros(N)
    step = 512
    for f0 in range(0, frames, step):
        f1 = min(frames, f0 + step)
        block = np.asarray(x[f0 * N:f1 * N]).reshape(-1, N).astype(np.complex128)
        acc += np.sum(np.abs(np.fft.fft(block * w, axis=1)) ** 2, axis=0)
    p = np.fft.fftshift(acc / frames / (N * s2))
    freqs = CENTRE + (np.arange(N) - N // 2) * FS / N
    return freqs, p


def channel_dbfs(freqs, p, f0):
    mask = np.abs(freqs - f0) <= 100e3
    return db(np.sum(p[mask]))


def check_synth(results):
    work = RUNS / "synth"
    if work.exists():
        shutil.rmtree(work)
    rc, out = run_graph(["--synth", "--seconds", 2, "--dump", work / "dump.c64"], work)
    if rc != 0:
        results.append(("a", False, f"graph failed (rc {rc}): {out[-400:]}"))
        return
    truth_path = work / "synth_truth.json"
    if not truth_path.is_file():
        results.append(("a", False, "synth_truth.json not written"))
        return
    truth = json.loads(truth_path.read_text())
    ok_truth = (truth["centre_hz"] == CENTRE and truth["sample_rate_hz"] == FS
                and truth["floor_dbfs_per_200khz"] == -60.0
                and abs(truth["floor_effective_dbfs_per_200khz"] - (-59.6)) < 0.1
                and truth["ripple_db"] == 1.0 and truth["ripple_period_hz"] == 1.5e6
                and truth["dc"] == [0.01, 0.005] and truth["synth_gain_db"] == 0
                and [(s["freq_mhz"], s["level_dbfs"]) for s in truth["stations"]] == SYNTH_STATIONS
                and all(s["deviation_hz"] == SYNTH_DEVIATION_HZ[s["freq_mhz"]] and s["audio_hz"] == 1000
                        for s in truth["stations"]))
    results.append(("a.truth", ok_truth, "synth_truth.json matches the contract section 2"
                    + ("" if ok_truth else f": {truth}")))

    freqs, p = psd(work / "dump.c64")
    worst = 0.0
    lines = []
    for freq, level in SYNTH_STATIONS:
        f = freq * 1e6
        measured = channel_dbfs(freqs, p, f)
        expected = db(10 ** (level / 10) + 10 ** (effective_floor_dbfs(f - CENTRE) / 10))
        err = measured - expected
        worst = max(worst, abs(err))
        lines.append(f"{freq}:{measured:.2f}/{expected:.2f}")
    ok_st = worst <= TOL_DB
    results.append(("a.stations", ok_st, f"max |measured - truth| = {worst:.2f} dB (tol {TOL_DB}); "
                    f"measured/truth dBFS: " + " ".join(lines)))

    # Empty raster positions (100 kHz, usable zone), away from stations and the DC mask.
    st = np.array([f for f, _ in SYNTH_STATIONS]) * 1e6
    worst_empty = -999.0
    checked = 0
    for m in range(-80, 81):
        f = CENTRE + m * 100e3
        if abs(f - CENTRE) <= 150e3 or np.min(np.abs(st - f)) < 300e3:
            continue
        checked += 1
        margin = channel_dbfs(freqs, p, f) - (effective_floor_dbfs(f - CENTRE) + 6.0)
        worst_empty = max(worst_empty, margin)
    ok_empty = worst_empty <= 0.0
    results.append(("a.empty", ok_empty, f"{checked} empty positions: worst margin over floor+6 dB = "
                    f"{worst_empty:.2f} dB (must be <= 0)"))
    (work / "dump.c64").unlink(missing_ok=True)


def check_gain(results):
    work = RUNS / "gain_high"
    rc, out = run_graph(["--synth", "--synth-gain", 20, "--seconds", 1], work)
    msgs = read_lines(work / "source_status.ndjson")
    clip_console = "warning: clipping" in out
    clip_msg = bool(msgs) and "clipping" in msgs[-1]["warnings"]
    ok = rc == 0 and clip_console and clip_msg
    results.append(("b.clip", ok, f"--synth-gain 20: rc {rc}, console clipping {clip_console}, "
                    f"message warnings {msgs[-1]['warnings'] if msgs else None}, clip {msgs[-1]['clip_pct']:.3f} %"
                    if msgs else f"--synth-gain 20: rc {rc}, no messages: {out[-300:]}"))

    work = RUNS / "gain_low"
    rc, out = run_graph(["--synth", "--synth-gain", -30, "--seconds", 1.5], work)
    msgs = read_lines(work / "source_status.ndjson")
    weak_console = "warning: weak_peak" in out
    peak = msgs[-1]["peak_dbfs"] if msgs else float("nan")
    ok = rc == 0 and weak_console and peak < -20
    results.append(("b.weak", ok, f"--synth-gain -30: rc {rc}, console weak_peak {weak_console}, "
                    f"run-to-date peak {peak:.1f} dBFS"))


def check_database(results):
    work = RUNS / "database"
    if work.exists():
        shutil.rmtree(work)
    rc, out = run_graph(["--database", "--capture", 1, "--seconds", 3.2], work, timeout=400)
    if rc != 0:
        results.append(("c", False, f"graph failed (rc {rc}; needs the cached or downloadable capture 01): "
                        f"{out.strip().splitlines()[-1][:300]}"))
        return
    centre_ok = "centre 98000000 Hz, 20000000 S/s" in out
    tags = json.loads((work / "tags.json").read_text())
    items = tags["items"]
    data = sorted((ROOT / "runs" / "inputs").glob("01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-data"))
    loop_len = data[0].stat().st_size // 2 if data else None
    t_offsets = [t[0] for t in tags["t_samples"]]
    t_ok = all(o % WINDOW == 0 for o in t_offsets) and t_offsets == list(range(0, items - items % 1, WINDOW))[:len(t_offsets)] \
        and len(t_offsets) == -(-items // WINDOW)
    loops = tags["loop_boundary"]
    loop_ok = loop_len is not None and len(loops) >= 1 and all(o % loop_len == 0 and o > 0 for o in loops) \
        and loops[0] == loop_len
    msgs = read_lines(work / "source_status.ndjson")
    flagged = [m for m in msgs if m["loop_boundary"]]
    msg_ok = bool(msgs) and all(m["centre_hz"] == 98_000_000 and m["sample_rate_hz"] == FS for m in msgs) \
        and len(flagged) >= 1
    ok = centre_ok and t_ok and loop_ok and msg_ok
    results.append(("c", ok, f"capture 01: rc {rc}, centre/rate line {centre_ok}; {items} samples "
                    f"({items / FS:.2f} s); t_samples tags {len(t_offsets)} at multiples of {WINDOW}: {t_ok}; "
                    f"loop_boundary at {loops[:3]} (file length {loop_len}): {loop_ok}; "
                    f"windows flagged in messages {len(flagged)}: {msg_ok}"))
    (work / "dump.c64").unlink(missing_ok=True)


IQ_GAIN_DB, IQ_PHASE_DEG = 0.9, 6.0


def check_iq_imbalance(results):
    work = RUNS / "synth_iq"
    if work.exists():
        shutil.rmtree(work)
    rc, out = run_graph(["--synth", "--synth-iq-gain", IQ_GAIN_DB, "--synth-iq-phase", IQ_PHASE_DEG,
                         "--seconds", 2, "--dump", work / "dump.c64"], work)
    if rc != 0:
        results.append(("e", False, f"graph failed (rc {rc}): {out[-400:]}"))
        return
    truth = json.loads((work / "synth_truth.json").read_text())
    iq = truth.get("iq_imbalance") or {}
    g, phi = 10 ** (IQ_GAIN_DB / 20), np.radians(IQ_PHASE_DEG)
    alpha, beta = 0.5 * (1 + g * np.exp(-1j * phi)), 0.5 * (1 - g * np.exp(1j * phi))
    a2, b2 = abs(alpha) ** 2, abs(beta) ** 2
    images = {round(2 * CENTRE / 1e6 - f, 4): lvl + db(b2) for f, lvl in SYNTH_STATIONS}
    ok_truth = (iq.get("gain_db") == IQ_GAIN_DB and iq.get("phase_deg") == IQ_PHASE_DEG
                and abs(complex(*iq["alpha"]) - alpha) < 1e-9 and abs(complex(*iq["beta"]) - beta) < 1e-9
                and abs(iq["image_rejection_db"] - db(a2 / b2)) < 1e-3
                and {i["freq_mhz"]: round(i["level_dbfs"], 3) for i in iq["images"]}
                == {f: round(v, 3) for f, v in images.items()})
    results.append(("e.truth", ok_truth, f"iq_imbalance truth: rejection {iq.get('image_rejection_db')} dB, "
                    f"{len(iq.get('images', []))} images" + ("" if ok_truth else f": {iq}")))

    q = 2 * (1 / 128) ** 2 / 12 * 200e3 / FS

    def expected(freq_mhz):
        f_rel = freq_mhz * 1e6 - CENTRE
        lin = a2 * 10 ** (floor_dbfs(f_rel) / 10) + b2 * 10 ** (floor_dbfs(-f_rel) / 10) + q
        lin += sum(10 ** ((lvl + db(a2)) / 10) for f, lvl in SYNTH_STATIONS if abs(f - freq_mhz) < 1e-6)
        lin += sum(10 ** (v / 10) for f, v in images.items() if abs(f - freq_mhz) < 1e-6)
        return db(lin)

    freqs, p = psd(work / "dump.c64")
    stations = [f for f, _ in SYNTH_STATIONS]
    # Images that land in empty channels and stand at least 3 dB over the floor are measurable on their own.
    lone = [f for f in images if f not in stations and expected(f) - expected_floor(f, a2, b2, q) >= 3.0]
    worst, lines = 0.0, []
    for freq in stations + lone:
        measured, want = channel_dbfs(freqs, p, freq * 1e6), expected(freq)
        worst = max(worst, abs(measured - want))
        lines.append(f"{freq}:{measured:.2f}/{want:.2f}")
    ok = worst <= TOL_DB and bool(lone)
    results.append(("e.channels", ok, f"stations + lone images {lone}: max |measured - truth| = {worst:.2f} dB "
                    f"(tol {TOL_DB}); measured/truth dBFS: " + " ".join(lines)))
    (work / "dump.c64").unlink(missing_ok=True)


def expected_floor(freq_mhz, a2, b2, q):
    f_rel = freq_mhz * 1e6 - CENTRE
    return db(a2 * 10 ** (floor_dbfs(f_rel) / 10) + b2 * 10 ** (floor_dbfs(-f_rel) / 10) + q)


def check_refusal(results):
    meta_dir = RUNS / "refusal"
    if meta_dir.exists():
        shutil.rmtree(meta_dir)
    meta_dir.mkdir(parents=True)
    data = meta_dir / "wrong_rate.sigmf-data"
    data.write_bytes(bytes(1000))
    cases = {
        "rate": ("core:sample_rate", 8_000_000, "ci8", "sample rate"),
        "datatype": ("core:datatype", 20_000_000, "cf32", "datatype"),
    }
    for name, (key, rate, datatype, word) in cases.items():
        meta = meta_dir / f"{name}.sigmf-meta"
        g = {"core:datatype": datatype, "core:sample_rate": rate, "core:version": "1.0.0"}
        meta.write_text(json.dumps({"global": g, "captures": [{"core:sample_start": 0,
                                                               "core:frequency": 98_000_000}],
                                    "annotations": []}))
        shutil.copyfile(data, meta.with_suffix(".sigmf-data"))
        rc, out = run_graph(["--database", "--meta", meta, "--seconds", 1], meta_dir / f"run_{name}")
        refused = rc != 0 and word in out and "Traceback" not in out and "source:" not in out
        results.append((f"d.{name}", refused, f"--meta with {name} wrong: rc {rc}, "
                        f"message {out.strip().splitlines()[-1][:160] if out.strip() else ''!r}"))


def main():
    parser = argparse.ArgumentParser(description="Verify the fm_source block (contracts section 2).")
    parser.add_argument("--skip-build", action="store_true", help="do not run tools/build.py first")
    parser.add_argument("--only", choices=["a", "b", "c", "d", "e"], help="run one group of checks")
    args = parser.parse_args()
    if not args.skip_build:
        build = subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], capture_output=True, text=True,
                               cwd=str(ROOT))
        if build.returncode:
            print("FAIL build: " + (build.stderr or build.stdout)[-600:])
            return 1
    RUNS.mkdir(parents=True, exist_ok=True)
    results = []
    groups = {"a": check_synth, "b": check_gain, "c": check_database, "d": check_refusal, "e": check_iq_imbalance}
    for key, fn in groups.items():
        if args.only and args.only != key:
            continue
        fn(results)
    failures = 0
    for name, ok, text in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<11} {text}")
        failures += 0 if ok else 1
    print(f"{len(results) - failures} of {len(results)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

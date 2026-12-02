"""Replay check of the FM occupancy flow against an independent Welch estimate (tooling only, no flow logic).

Task T11, offline part. For one SigMF recording (ci8, HackRF layout) it:

1. compiles fm_occupancy_full.grc with grcc into a temporary folder and runs it with
   `--database --meta PATH` (no SDR is opened; QT_QPA_PLATFORM=offscreen);
2. computes the channel powers again from the raw IQ with numpy and scipy.signal.welch only (no code from the
   graphs), using the definitions of docs/contracts.md;
3. compares the per-channel power, the floor and the margin of every window with measurands.ndjson, and checks
   the occupied / empty classification of the clearly separated channel-windows.

Choices made where the contract leaves room (all are stated here and in the code):

- Input: ci8, one signed byte per I and Q, value / 128 (the flow's interleaved_char_to_complex(True, 128.0)).
  The whole recording is replayed (the flow ignores --seconds for --database). The file is read with np.memmap
  in chunks; only one window (about 2e6 samples) is in memory at a time.
- DC offset: the complex mean of all samples of the recording, removed before the FFT. It is checked against
  acquisition.json (dc_i, dc_q). The flow removes DC with a GNU Radio block, so small differences are possible;
  they only touch the DC-masked bins.
- Window: symmetric Blackman, scipy.signal.windows.blackman(N, sym=True), equal to numpy's np.blackman.
- Frames: non-overlapping, frames_per_window = round(window_s * fs / N) = 244 at 20 MS/s, one window = 244 frames
  of N = 8192 samples (0.0999424 s). A window starts at sample w * frames * N; a trailing part shorter than one
  window is dropped (the flow does the same).
- Power per bin: scipy's welch with scaling='density', no overlap, detrend=False (no per-segment detrend) and
  average='mean'. Density is |FFT(w x)|^2 / (fs * sum w^2), so P = density * fs / N is the contract's
  P[k] = mean_frames |FFT(w x)[k]|^2 / (N * sum w^2). Self-check: the sum of P of a unit tone is 0 dBFS.
- Bin frequencies: f_k = centre + (k - N/2) * fs / N (FFT-shifted, lowest frequency first).
- Channels: centres 87.9 MHz + 0.2 MHz * k whose centre lies within span_half_hz (8 MHz) of the tuned centre.
  A bin belongs to a channel when |f_k - f_channel| <= 100 kHz (both ends included). Bins with
  |f_k - centre| <= dc_mask_hz (30 kHz) are masked, and the channel sum is scaled by bins_total / bins_used.
  The channel plan is also compared with channels.json (bin ranges and masked bins).
- Channel power: 10 log10 of the linear sum (floored at 1e-20). Noise floor: 10th percentile of the 80 channel
  powers of the window (numpy linear interpolation). Margin: channel power minus floor.
- Classification: "clearly occupied" = independent margin above 10 dB; "clearly empty" = below 3 dB. The
  flow's own thresholds (t_on = 10, t_off = 7 from run.json / contracts.md) decide how its margin is read: a
  clearly occupied channel-window must not be at or below t_off (it would be cleared), and a clearly empty one
  must stay below t_on (it would be raised). Persistence (n_on, n_off) is not tested here.
- Tolerances: channel power within +-3 dB for every channel and window (max and RMS are reported); floor within
  3 dB; DC within 1e-3 of full scale.

Run from the repository root or from the flow folder:

    uv run python -m unittest -v flows/fm-occupancy/tools/verify_replay_welch.py   (default recording)
    uv run python tools/verify_replay_welch.py --meta PATH/TO/recording.sigmf-meta         (any ci8 recording)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy import signal

TOOLS = Path(__file__).resolve().parent
FLOW = TOOLS.parent
REPO = FLOW.parents[1]
GRC_FULL = FLOW / "grc" / "fm_occupancy_full.grc"
DEFAULT_META = REPO / "flows/fm-deviation/runs/inputs/01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-meta"
sys.path.insert(0, str(TOOLS))
from occ_testing import psd_from_iq  # noqa: E402  (test helper: contract normalisation, numpy only)

FFT = 8192
WINDOW_S = 0.1
SPAN_HALF_HZ = 8e6
FIRST_CHANNEL_HZ = 87.9e6
CHANNEL_SPACING_HZ = 200e3
CHANNEL_HALF_HZ = 100e3
DC_MASK_HZ = 30e3
T_ON, T_OFF = 10.0, 7.0          # run.json defaults (contracts.md)
CLEAR_OCCUPIED_DB = 10.0         # independent margin above this: clearly occupied
CLEAR_EMPTY_DB = 3.0             # independent margin below this: clearly empty
POWER_TOL_DB = 3.0
FLOOR_TOL_DB = 3.0
DC_TOL = 1e-3
CHUNK = 1 << 22
RESULTS = []                     # (check, measured, limit, PASS/FAIL)
META = DEFAULT_META


def record(check, measured, limit, ok, status=None):
    RESULTS.append((check, str(measured), str(limit), status or ("PASS" if ok else "FAIL")))


def run(cmd, env=None, timeout=900):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout, env=env)


def to_iq(raw):
    """ci8 pairs (int8, shape (n, 2)) to complex, value / 128 (full scale = 1)."""
    a = np.asarray(raw, dtype=np.float64)
    return (a[:, 0] + 1j * a[:, 1]) / 128.0


def dc_mean(raw):
    """Complex mean of the whole recording, in chunks."""
    total, n = 0j, raw.shape[0]
    for a in range(0, n, CHUNK):
        total += to_iq(raw[a:a + CHUNK]).sum()
    return total / n


def bin_freqs(centre, fs):
    """Contract bin frequencies, FFT-shifted: lowest first, bin N/2 at the centre."""
    return centre + (np.arange(FFT) - FFT // 2) * (fs / FFT)


def channel_plan(centre, fs):
    """Channels of the span with their bins (contract rules). Returns a list of dicts."""
    f = bin_freqs(centre, fs)
    plan = []
    for k in range(0, 201):
        fc = FIRST_CHANNEL_HZ + k * CHANNEL_SPACING_HZ
        if abs(fc - centre) > SPAN_HALF_HZ + 1e-3:
            continue
        bins = np.nonzero(np.abs(f - fc) <= CHANNEL_HALF_HZ + 1e-6)[0]
        masked = bins[np.abs(f[bins] - centre) <= DC_MASK_HZ + 1e-6]
        used = np.setdiff1d(bins, masked)
        plan.append({"index": k, "freq_hz": fc, "bins": bins, "masked": masked, "used": used})
    return plan


def welch_bin_power(x, fs):
    """Bin powers of one window: mean over the non-overlapping frames of |FFT(w x)|^2 / (N sum w^2).

    scipy.signal.welch computes exactly this as density = |FFT|^2 / (fs sum w^2), so P = density * fs / N.
    Returns (FFT-shifted frequencies, FFT-shifted bin powers).
    """
    w = signal.windows.blackman(FFT, sym=True)
    f, pxx = signal.welch(x, fs=fs, window=w, nperseg=FFT, noverlap=0, nfft=FFT, detrend=False,
                          return_onesided=False, scaling="density", average="mean")
    return np.fft.fftshift(f), np.fft.fftshift(pxx) * fs / FFT


def independent(meta):
    """Channel power, floor and margin per window from the raw IQ, with scipy.signal.welch only."""
    m = json.loads(Path(meta).read_text())
    fs = float(m["global"]["core:sample_rate"])
    centre = float(m["captures"][0]["core:frequency"])
    data = Path(meta).with_suffix(".sigmf-data")
    n = data.stat().st_size // 2                       # ci8: one byte each for I and Q
    raw = np.memmap(data, dtype=np.int8, mode="r", shape=(n, 2))
    dc = dc_mean(raw)
    frames = max(1, round(WINDOW_S * fs / FFT))
    span = frames * FFT
    plan = channel_plan(centre, fs)
    power, floor, margin = [], [], []
    freq_ok = True
    for w in range(n // span):
        x = to_iq(raw[w * span:(w + 1) * span]) - dc
        f, p = welch_bin_power(x, fs)
        # welch returns offsets from the tuned centre; compare them with the contract offsets.
        freq_ok = freq_ok and np.allclose(f, bin_freqs(centre, fs) - centre, rtol=0, atol=1e-6)
        lin = np.array([p[c["used"]].sum() * (c["bins"].size / c["used"].size) for c in plan])
        db = 10.0 * np.log10(np.maximum(lin, 1e-20))
        fl = float(np.percentile(db, 10))
        power.append(db)
        floor.append(fl)
        margin.append(db - fl)
    return {"n": n, "fs": fs, "centre": centre, "dc": dc, "frames": frames, "span": span, "plan": plan,
            "power": np.array(power), "floor": np.array(floor), "margin": np.array(margin),
            "freq_ok": freq_ok}


def flow_results(work):
    ch = json.loads((work / "channels.json").read_text())
    acq = json.loads((work / "acquisition.json").read_text())
    rows = [json.loads(line) for line in (work / "measurands.ndjson").read_text().splitlines()]

    def arr(key):
        return np.array([[np.nan if v is None else v for v in r[key]] for r in rows], dtype=float)

    return {"channels": ch, "acq": acq, "rows": rows, "power": arr("power_dbfs"), "margin": arr("margin_db"),
            "floor": np.array([np.nan if r["floor_dbfs"] is None else r["floor_dbfs"] for r in rows])}


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fm_occ_welch_"))
        cls.env = dict(os.environ, QT_QPA_PLATFORM="offscreen", FM_OCC_ROOT=str(FLOW))
        cls.gen = cls.tmp / "gen"
        cls.work = cls.tmp / "W"
        cls.compile_error = ""
        cls.run_result = None
        cls.flow = None
        cls.ref = None
        r = run(["grcc", "-o", cls.gen, GRC_FULL])
        if r.returncode:
            cls.compile_error = (r.stdout + r.stderr)[-1500:]
            return
        cls.run_result = run([sys.executable, cls.gen / "fm_occupancy_full.py", "--database", "--meta", META,
                              "--work", cls.work], env=cls.env)
        if cls.run_result.returncode == 0:
            cls.flow = flow_results(cls.work)
        cls.ref = independent(META)

    @classmethod
    def tearDownClass(cls):
        print_table()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # --- flow compile and run ---------------------------------------------------------------
    def test_01_compiles(self):
        self.assertEqual(self.compile_error, "", "grcc failed")
        record("grcc compiles fm_occupancy_full.grc", "ok", "no error", True)

    def test_02_replay_runs(self):
        r = self.run_result
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-1500:])
        acq = self.flow["acq"]
        meta_n = json.loads(META.read_text())["global"]["hackrf:trace_length_samples"]
        ok = acq["samples"] == self.ref["n"] == meta_n
        record("flow --database --meta: exit status; samples (flow / file / metadata)",
               "%d; %d / %d / %d" % (r.returncode, acq["samples"], self.ref["n"], meta_n),
               "0; all equal", ok)
        self.assertTrue(ok)

    # --- definitions shared by both estimates -------------------------------------------------
    def test_03_channel_plan_and_windows(self):
        ch = self.flow["channels"]
        plan = self.ref["plan"]
        flow_plan = ch["channels"]
        same_index = [c["index"] for c in plan] == [c["index"] for c in flow_plan]
        same_bins = all(
            c["bins"][0] == f["bin_first"] and c["bins"][-1] == f["bin_last"]
            and list(c["masked"]) == list(f["bins_masked"])
            for c, f in zip(plan, flow_plan)) if same_index else False
        n_win = self.ref["power"].shape[0]
        ok = same_index and same_bins and n_win == len(self.flow["rows"]) and self.ref["freq_ok"]
        record("channel plan (80 channels, bin ranges, masked bins) and window count, independent / flow",
               "%d / %d channels, %d / %d windows, bins equal %s" % (len(plan), len(flow_plan), n_win,
                                                                     len(self.flow["rows"]), same_bins),
               "equal", ok)
        self.assertTrue(ok, "index %s bins %s freq %s" % (same_index, same_bins, self.ref["freq_ok"]))

    def test_04_dc_and_frames(self):
        acq = self.flow["acq"]
        dc = self.ref["dc"]
        err = max(abs(dc.real - acq["dc_i"]), abs(dc.imag - acq["dc_q"]))
        ok = err <= DC_TOL
        record("DC offset, independent mean vs acquisition.json (max abs difference, full scale)",
               "%.2e (dc %.4f%+.4fj)" % (err, dc.real, dc.imag), "<= %.0e" % DC_TOL, ok)
        self.assertTrue(ok)
        rows = self.flow["rows"]
        starts = [r["sample_start"] for r in rows]
        ok = starts == [w * self.ref["span"] for w in range(len(rows))]
        record("window starts (sample_start) equal w * frames * N", "%d windows, %d samples each" % (
            len(rows), self.ref["span"]), "equal", ok)
        self.assertTrue(ok)

    # --- powers, floor, margin ---------------------------------------------------------------
    def test_05_channel_power_within_3db(self):
        d = self.flow["power"] - self.ref["power"]
        finite = np.isfinite(d)
        self.assertTrue(finite.all(), "non-finite power in flow output")
        mx = float(np.max(np.abs(d)))
        rms = float(np.sqrt(np.mean(d ** 2)))
        ok = mx <= POWER_TOL_DB
        i, c = np.unravel_index(np.argmax(np.abs(d)), d.shape)
        record("channel power, flow - independent (dB): max |diff| (window, channel) and RMS",
               "max %.5f (w%d, ch %d), RMS %.5f" % (mx, i, self.flow["channels"]["channels"][c]["index"], rms),
               "max <= %.1f dB" % POWER_TOL_DB, ok)
        self.assertTrue(ok, "max |diff| %.3f dB" % mx)

    def test_06_floor_within_3db(self):
        d = self.flow["floor"] - self.ref["floor"]
        mx = float(np.max(np.abs(d)))
        ok = mx <= FLOOR_TOL_DB
        record("noise floor (10th percentile), flow - independent (dB): max |diff|", "%.3f" % mx,
               "<= %.1f dB" % FLOOR_TOL_DB, ok)
        self.assertTrue(ok)

    def test_07_classification_clearly_separated(self):
        mine = self.ref["margin"]
        flow = self.flow["margin"]
        occ = mine > CLEAR_OCCUPIED_DB
        emp = mine < CLEAR_EMPTY_DB
        bad_occ = int(np.sum(flow[occ] <= T_OFF))
        bad_emp = int(np.sum(flow[emp] >= T_ON))
        max_indep = float(np.max(mine))
        # Recording 01 (16 dB gains) has no channel-window more than 10 dB above its floor (highest independent
        # margin is printed below), so the occupied side is not testable here: reported as N/A, not as a pass.
        if occ.any():
            record("classification, clearly occupied (independent margin > 10 dB): flow margin <= t_off (7 dB)",
                   "%d of %d channel-windows, min flow margin %.2f dB" % (bad_occ, int(occ.sum()),
                                                                        float(np.min(flow[occ]))),
                   "0 cleared", bad_occ == 0)
        else:
            record("classification, clearly occupied (independent margin > 10 dB): flow margin <= t_off (7 dB)",
                   "0 channel-windows; highest independent margin %.2f dB" % max_indep, "not testable here",
                   False, status="N/A")
        record("classification, clearly empty (independent margin < 3 dB): flow margin >= t_on (10 dB)",
               "%d of %d channel-windows, max flow margin %.2f dB" % (bad_emp, int(emp.sum()),
                                                                    float(np.max(flow[emp]))),
               "0 raised", bad_emp == 0 and emp.any())
        self.assertEqual(bad_emp, 0)
        self.assertTrue(emp.any(), "no clearly empty channel-windows")
        if occ.any():
            self.assertEqual(bad_occ, 0)

    # --- self-checks of the independent estimate ---------------------------------------------
    def test_08_reference_normalisation(self):
        fs = self.ref["fs"]
        n = np.arange(FFT * 8)
        tone = np.exp(2j * np.pi * 1.234e6 * n / fs)           # unit amplitude, |x| = 1
        _, p = welch_bin_power(tone, fs)
        total_db = 10 * np.log10(p.sum())
        rng = np.random.default_rng(1)
        x = rng.standard_normal(FFT * 4) + 1j * rng.standard_normal(FFT * 4)
        _, p2 = welch_bin_power(x, fs)
        ref = psd_from_iq(x, FFT)
        rel = float(np.max(np.abs(p2 - ref)) / np.max(ref))
        ok = abs(total_db) < 0.01 and rel < 1e-9
        record("independent estimate: unit tone sums to 0 dBFS; equals occ_testing.psd_from_iq (max rel)",
               "%.4f dB; %.1e" % (total_db, rel), "|0| < 0.01 dB; < 1e-9", ok)
        self.assertTrue(ok)


def print_table():
    print("\n%-100s %-60s %-22s %s" % ("check", "measured", "limit", "result"))
    for check, measured, limit, status in RESULTS:
        print("%-100s %-60s %-22s %s" % (check, measured, limit, status))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Replay check against an independent Welch estimate")
    ap.add_argument("--meta", type=Path, default=None,
                    help="SigMF .sigmf-meta of a ci8 recording (its .sigmf-data beside it); "
                         "default: the cached recording 01, skipped if it is not present")
    args, rest = ap.parse_known_args()
    META = (args.meta or DEFAULT_META).resolve()
    if not META.is_file():
        if args.meta is None:
            print("skipped: cached recording not present (%s); pass --meta to use another one" % META)
            sys.exit(0)
        sys.exit("recording not found: %s" % META)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Replay)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)

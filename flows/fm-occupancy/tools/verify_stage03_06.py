"""End-to-end and stand-alone verification of stages 03 to 06 of the FM occupancy flow (tooling only).

Pipeline run: stage 01 and 02 are generated with the existing graphs on the synthetic source (--synth,
2 s), then stages 03, 04, 05 and 06 are compiled with grcc and run in order on the same --work folder.
The results are checked against truth.json (and the synthetic channel table it holds).

Stand-alone runs: each of stages 03 to 06 runs alone on hand-made known inputs written into its own
work folder, so it does not depend on the earlier stages.

Schedule check: a reference state machine (written here, independent of occ_lib.OccupancyRule) gives the
expected state of every synthetic channel in every window, from the truth intervals and the measured
margin of each window with the run's t_on, t_off, n_on and n_off. A window is classed "on" or "off" only
when it lies entirely inside an on or off interval of the truth. A window that straddles a switch is
"unknown": it is excluded from the comparison, and the reference advances its counters with the measured
margin alone (the rule's own definition), so the reference keeps the same streaks as the rule. Every other
window must match the reference exactly.

"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import yaml

TOOLS = Path(__file__).resolve().parent
FLOW = TOOLS.parent
GRC = FLOW / "grc"
sys.path.insert(0, str(TOOLS))
from occ_testing import psd_from_iq, synth_iq  # noqa: E402  (test helpers only)

FFT = 8192
FRAMES = 244                    # frames_per_window = round(0.1 * 20e6 / 8192)
SAMPLES_PER_WINDOW = FRAMES * FFT
WIN_S = FRAMES * FFT / 20e6     # window_s_actual
STAGES = [("03", "fm_occ03_channel_signal"), ("04", "fm_occ04_measurands"),
          ("05", "fm_occ05_rule"), ("06", "fm_occ06_report")]
EMBEDDING = ["fm_occ03_channel_signal", "fm_occ04_measurands", "fm_occ05_rule", "fm_occ06_report"]
RESULTS = []


def record(name, measured, expected, ok):
    RESULTS.append((name, str(measured), str(expected), "PASS" if ok else "FAIL"))


def run(cmd, env=None, timeout=900):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout, env=env)


def _reject_constant(token):
    raise ValueError(f"non-standard JSON token {token}")


def strict_json(text):
    return json.loads(text, parse_constant=_reject_constant)


def read_ndjson(path):
    return [strict_json(line) for line in path.read_text(encoding="utf-8").splitlines()]


def compile_graphs(gen, names):
    gen.mkdir(parents=True, exist_ok=True)
    for name in names:
        r = run(["grcc", "-o", gen, GRC / f"{name}.grc"])
        if r.returncode:
            raise RuntimeError(f"grcc failed for {name}: {r.stdout}{r.stderr}")


def on_at(ch, t):
    return any(a <= t < b for a, b in ch["on_intervals_s"])


def settled_state(ch, t_end, span=0.35):
    """True / False when the channel was constantly on / off over the span before t_end, else None."""
    ts = np.linspace(t_end - span, t_end, 36)
    vals = [on_at(ch, t) for t in ts]
    if all(vals):
        return True
    if not any(vals):
        return False
    return None


def window_end(w):
    """Stage 02 has no warm-up window: output window w covers [w, w + 1) * window length (Integrate with
    decimation = frames per window), so it ends at (w + 1) * WIN_S."""
    return (w + 1) * WIN_S


def window_class(ch, w):
    """'on' / 'off' when window w (ending at window_end(w), length WIN_S) lies entirely inside an on or
    an off interval of the truth; 'unknown' when it straddles a switch."""
    end = window_end(w)
    start = end - WIN_S
    if any(a <= start and end <= b for a, b in ch["on_intervals_s"]):
        return "on"
    if not any(start < b and a < end for a, b in ch["on_intervals_s"]):
        return "off"
    return "unknown"


def reference_states(ch, margins, windows, params):
    """Reference state machine: per window the expected occupied flag (True / False).

    Known windows: a window of class "on" advances the raise streak only when its margin is at least
    t_on (otherwise the streak breaks); a window of class "off" advances the clear streak only when its
    margin is at most t_off (otherwise it breaks). Unknown (straddling) windows advance the streaks by the
    margin alone (margin >= t_on for raise, margin <= t_off for clear). Returns (states, unknown windows).
    The comparison later skips the unknown windows; their states are still carried forward.
    """
    t_on, t_off = float(params["t_on"]), float(params["t_off"])
    n_on, n_off = int(params["n_on"]), int(params["n_off"])
    occupied, on_run, off_run = False, 0, 0
    states, unknown = [], set()
    for w in range(windows):
        cls = window_class(ch, w)
        m = margins[w]
        if cls == "unknown":
            unknown.add(w)
            cls = "on" if m >= t_on else ("off" if m <= t_off else "between")
        if cls == "on":
            on_run, off_run = (on_run + 1, 0) if m >= t_on else (0, 0)
        elif cls == "off":
            on_run, off_run = (0, off_run + 1) if m <= t_off else (0, 0)
        else:
            on_run, off_run = 0, 0
        if not occupied and on_run >= n_on:
            occupied, on_run, off_run = True, 0, 0
        elif occupied and off_run >= n_off:
            occupied, on_run, off_run = False, 0, 0
        states.append(occupied)
    return states, unknown


def run_profile(**over):
    cfg = dict(schema_version=1, source="synthetic", sample_rate=20_000_000, center_hz=98_000_000,
               bandwidth_hz=20_000_000, lna_db=None, vga_db=None, amp_db=None, remove_dc=True, fft_size=FFT,
               window_s=0.1, span_half_hz=8_000_000, dc_mask_hz=30_000, t_on=10, t_off=7, n_on=3,
               n_off=5, rolling_s=60, clip_limit=1e-5, run_id="hand-made",
               prepared_utc="2026-12-01T00:00:00+00:00")
    cfg.update(over)
    return cfg


def hand_channels(indices):
    return {"center_hz": 98_000_000, "sample_rate": 20_000_000, "fft_size": FFT, "window_s": 0.1,
            "window_s_actual": WIN_S,
            "channels": [{"index": k, "freq_hz": 87_900_000 + 200_000 * k, "bin_first": 0,
                          "bin_last": 0, "bins_masked": []} for k in indices]}


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_ndjson(path, records):
    path.write_text("".join(json.dumps(r, allow_nan=False) + "\n" for r in records), encoding="utf-8")


def sha_map(folder):
    import hashlib
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}


class Pipeline(unittest.TestCase):
    """Stages 01 and 02 generated, then stages 03 to 06 run in order on the same work folder."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fm_occ_s36_"))
        cls.gen = cls.tmp / "gen"
        compile_graphs(cls.gen, ["fm_occ01_acquisition", "fm_occ02_channelization"]
                       + EMBEDDING)
        cls.env = dict(os.environ, FM_OCC_ROOT=str(FLOW))
        cls.work = cls.tmp / "W"
        cls.logs = {}
        r1 = run([sys.executable, cls.gen / "fm_occ01_acquisition.py", "--synth", "--work", cls.work,
                  "--seconds", "2"], env=cls.env)
        cls.logs["01"] = (r1.returncode, r1.stdout + r1.stderr)
        r2 = run([sys.executable, cls.gen / "fm_occ02_channelization.py", "--work", cls.work], env=cls.env)
        cls.logs["02"] = (r2.returncode, r2.stdout + r2.stderr)
        for stage, module in STAGES:
            r = run([sys.executable, cls.gen / f"{module}.py", "--work", cls.work], env=cls.env)
            cls.logs[stage] = (r.returncode, r.stdout + r.stderr)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def w(self, name):
        return self.work / name

    # --- runs -----------------------------------------------------------------
    def test_01_stages_compile_and_run(self):
        for stage in ["01", "02", "03", "04", "05", "06"]:
            rc, out = self.logs[stage]
            self.assertEqual(rc, 0, f"stage {stage}: {out[-600:]}")
        record("stages 01-06 run with exit status 0", "6 of 6", "6 of 6", True)

    # --- stage 03 --------------------------------------------------------------
    def test_02_channel_power_shape_and_levels(self):
        chans = json.loads(self.w("channels.json").read_text())["channels"]
        C = len(chans)
        expected_C = sum(1 for k in range(0, 200) if abs(87.9e6 + 0.2e6 * k - 98e6) <= 8e6 + 1)
        psd = np.fromfile(self.w("psd.f32"), dtype="<f4").reshape(-1, FFT)
        P = np.fromfile(self.w("chan_power.f32"), dtype="<f4")
        self.assertEqual(P.size % C, 0)
        P = P.reshape(-1, C)
        windows = psd.shape[0]
        record("chan_power.f32 shape (windows x C)", f"{P.shape[0]} x {P.shape[1]}",
               f"{windows} x {expected_C}", P.shape == (windows, expected_C))
        self.assertEqual(P.shape, (windows, expected_C))
        expected_windows = 40_000_000 // SAMPLES_PER_WINDOW
        record("windows (40 M samples / 244 frames per window)", windows, expected_windows,
               windows == expected_windows)
        db = 10 * np.log10(np.maximum(P.astype(float), 1e-20))
        idx = {round(c["freq_hz"]): i for i, c in enumerate(chans)}
        truth = json.loads(self.w("truth.json").read_text())
        on_levels, off_levels = [], []
        for ch in truth["channels"]:
            k = round(ch["channel_hz"])
            i = idx[k]
            on_w, off_w = [], []
            for w in range(windows):
                st = settled_state(ch, window_end(w))
                if ch["kind"] == "noise" or st is True:
                    on_w.append(w)
                elif st is False:
                    off_w.append(w)
            self.assertTrue(on_w, ch["name"])
            err = np.abs(db[on_w, i] - ch["level_dbfs"])
            ok = bool(err.max() <= 2.0)  # T6: within 2 dB of the synthetic truth
            record(f"{ch['name']} ({ch['kind']}, {ch['channel_hz'] / 1e6:.1f} MHz) on-windows, "
                   f"mean dBFS", f"{db[on_w, i].mean():.2f} (max err {err.max():.2f})",
                   f"{ch['level_dbfs']:.1f} +-2", ok)
            self.assertTrue(ok, f"{ch['name']} {db[on_w, i]}")
            if ch["kind"] == "tone" and off_w:
                off_levels.append(db[off_w, i])
        # floor: channels that never carry a signal
        quiet = [i for i, c in enumerate(chans)
                 if not any(abs(c["freq_hz"] - t["channel_hz"]) < 1 for t in truth["channels"])]
        floor = float(np.median(db[:, quiet]))
        record("floor of empty channels (median, all windows)", f"{floor:.2f}",
               f"{truth['floor_per_200khz_dbfs']:.1f} +-3", abs(floor - truth["floor_per_200khz_dbfs"]) <= 3)
        self.assertLessEqual(abs(floor - truth["floor_per_200khz_dbfs"]), 3)
        self.assertTrue(off_levels)

    # --- stage 04 --------------------------------------------------------------
    def test_03_measurands_records(self):
        chans = json.loads(self.w("channels.json").read_text())["channels"]
        C = len(chans)
        P = np.fromfile(self.w("chan_power.f32"), dtype="<f4").reshape(-1, C).astype(float)
        windows = P.shape[0]
        recs = read_ndjson(self.w("measurands.ndjson"))
        record("measurands.ndjson records = windows", len(recs), windows, len(recs) == windows)
        self.assertEqual(len(recs), windows)
        fields = {"window", "sample_start", "power_dbfs", "floor_dbfs", "margin_db", "floor_unreliable",
                  "clipping", "units", "calibration", "screening_only", "gain"}
        self.assertTrue(all(fields <= set(r) for r in recs))
        acq = strict_json(self.w("acquisition.json").read_text())
        dev_p, dev_f = 0.0, 0.0
        for r in recs:
            db = 10 * np.log10(np.maximum(P[r["window"]], 1e-20))
            dev_p = max(dev_p, float(np.max(np.abs(np.array(r["power_dbfs"]) - db))))
            floor = float(np.percentile(db, 10))
            dev_f = max(dev_f, abs(r["floor_dbfs"] - floor))
            self.assertEqual(r["sample_start"], r["window"] * SAMPLES_PER_WINDOW)
            self.assertEqual(len(r["margin_db"]), C)
            self.assertEqual((r["units"], r["calibration"], r["screening_only"]), ("dBFS", "none", True))
            self.assertEqual(r["clipping"], acq["clipping"])
        record("power_dbfs against chan_power.f32 (max abs diff)", f"{dev_p:.2e}", "< 1e-3 dB", dev_p < 1e-3)
        record("floor_dbfs against 10th percentile (max abs diff)", f"{dev_f:.2e}", "< 1e-6 dB", dev_f < 1e-6)
        unreliable = sum(1 for r in recs if r["floor_unreliable"])
        record("records with floor_unreliable", unreliable, "0", unreliable == 0)
        record("record marks units/calibration/screening_only", "dBFS / none / True", "as contract",
               True)

    # --- stage 05 --------------------------------------------------------------
    def test_04_decision_schedule(self):
        """decisions.ndjson equals the reference state machine on every window that is not straddling a switch."""
        chans = json.loads(self.w("channels.json").read_text())["channels"]
        dec = read_ndjson(self.w("decisions.ndjson"))
        meas = read_ndjson(self.w("measurands.ndjson"))
        params = strict_json(self.w("run.json").read_text())
        truth = json.loads(self.w("truth.json").read_text())["channels"]
        windows = len(dec)
        ids = [c["index"] for c in chans]
        freq_to_pos = {round(c["freq_hz"]): i for i, c in enumerate(chans)}
        record("decisions.ndjson records = windows", windows, len(meas), windows == len(meas))
        compared_total = excluded_total = 0
        for ch in truth:
            pos = freq_to_pos[round(ch["channel_hz"])]
            k = ids[pos]
            margins = [m["margin_db"][pos] for m in meas]
            ref, unknown = reference_states(ch, margins, windows, params)
            got = [dec[w]["state"][pos] == "occupied" for w in range(windows)]
            bad = [(w, got[w], ref[w]) for w in range(windows) if w not in unknown and got[w] != ref[w]]
            compared = windows - len(unknown)
            compared_total += compared
            excluded_total += len(unknown)
            record(f"{ch['name']} (raster {k}) decisions vs reference state machine",
                   f"{len(bad)} mismatches, {compared} compared, {len(unknown)} excluded (straddling)",
                   "0 mismatches", not bad)
            self.assertEqual(bad, [], f"{ch['name']} (window, decision, reference): {bad[:10]}")
        record("windows compared / excluded (straddling a switch), all channels",
               f"{compared_total} / {excluded_total}", "all known windows compared", True)
        # noise channels are never off
        for ch in truth:
            if ch["kind"] != "noise":
                continue
            pos = freq_to_pos[round(ch["channel_hz"])]
            late = sum(1 for w in range(3, windows) if dec[w]["state"][pos] != "occupied")
            record(f"{ch['name']} (noise, always on) windows occupied after start-up",
                   f"{windows - 3 - late} of {windows - 3}", "all", late == 0)
            self.assertEqual(late, 0)

    def test_05_transitions_only_on_state_changes(self):
        chans = json.loads(self.w("channels.json").read_text())["channels"]
        dec = read_ndjson(self.w("decisions.ndjson"))
        ids = [c["index"] for c in chans]
        bad = []
        total = 0
        for pos, k in enumerate(ids):
            prev = False
            for d in dec:
                cur = d["state"][pos] == "occupied"
                listed = sorted(t["action"] for t in d["transitions"] if t["channel"] == k)
                want = ["raise"] if (cur and not prev) else (["clear"] if (prev and not cur) else [])
                if listed != want:
                    bad.append((k, d["window"], listed, want))
                total += len(want)
                prev = cur
        record("transitions (raise/clear) only where the state changes", f"{total} transitions, {len(bad)} wrong",
               "0 wrong", not bad)
        self.assertEqual(bad, [])

    # --- stage 06 --------------------------------------------------------------
    def test_06_report_counts_and_checksums(self):
        dec = read_ndjson(self.w("decisions.ndjson"))
        meas = read_ndjson(self.w("measurands.ndjson"))
        chans = json.loads(self.w("channels.json").read_text())["channels"]
        rep_dir = self.w("report")
        self.assertTrue(rep_dir.is_dir())
        self.assertFalse(self.w("report.partial").exists())
        rep = strict_json((rep_dir / "report.json").read_text())
        record("report.json windows = decisions", rep["windows"], len(dec), rep["windows"] == len(dec))
        ok = True
        for pos, c in enumerate(chans):
            occ = sum(1 for d in dec if d["state"][pos] == "occupied")
            raises = sum(1 for d in dec for t in d["transitions"] if t["channel"] == c["index"]
                         and t["action"] == "raise")
            clears = sum(1 for d in dec for t in d["transitions"] if t["channel"] == c["index"]
                         and t["action"] == "clear")
            vals = [m["power_dbfs"][pos] for m in meas if m["power_dbfs"][pos] is not None]
            r = rep["channels"][pos]
            ok &= (r["occupied_windows"] == occ and r["raise_count"] == raises
                   and r["clear_count"] == clears and abs(r["occupancy_fraction"] - occ / len(dec)) < 1e-12
                   and abs(r["mean_power_dbfs"] - float(np.mean(vals))) < 1e-9)
        total_t = sum(1 for d in dec for _ in d["transitions"])
        record("report.json per-channel counts match decisions and measurands", "all channels", "all", ok)
        record("report.json transitions listed", len(rep["transitions"]), total_t,
               len(rep["transitions"]) == total_t)
        self.assertTrue(ok)
        rows = (rep_dir / "occupancy.csv").read_text().splitlines()
        record("occupancy.csv rows (header + one per channel)", len(rows), len(chans) + 1,
               len(rows) == len(chans) + 1)
        sums = (rep_dir / "SHA256SUMS").read_text()
        names = sorted(line.split()[1] for line in sums.splitlines())
        proc = subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=rep_dir, capture_output=True, text=True)
        record("sha256sum -c SHA256SUMS", f"rc {proc.returncode}, files {names}", "rc 0, 2 files",
               proc.returncode == 0 and names == ["occupancy.csv", "report.json"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_07_report_refuses_overwrite(self):
        before = sha_map(self.w("report"))
        r = run([sys.executable, self.gen / "fm_occ06_report.py", "--work", self.work], env=self.env)
        after = sha_map(self.w("report"))
        refused = r.returncode != 0 and "exists" in (r.stdout + r.stderr)
        record("second report run in the same --work", f"rc {r.returncode}, report unchanged {before == after}",
               "refused, unchanged", refused and before == after and not self.w("report.partial").exists())
        self.assertTrue(refused, r.stdout + r.stderr)
        self.assertEqual(before, after)

    # --- generic -----------------------------------------------------------
    def test_08_every_json_line_parses_without_nan(self):
        """Every .json document and every line of every .ndjson parses with NaN/Infinity refused."""
        files = [p for p in self.work.iterdir() if p.suffix in (".json", ".ndjson")]
        files += [p for p in (self.work / "report").iterdir() if p.suffix == ".json"]
        lines = 0
        for p in files:
            if p.suffix == ".json":
                strict_json(p.read_text(encoding="utf-8"))
                continue
            for line in p.read_text(encoding="utf-8").splitlines():
                strict_json(line)
                lines += 1
        record("JSON documents and NDJSON lines parse (NaN and Infinity refused)",
               f"{len(files)} files, {lines} lines", "all parse", True)

    def test_09_generated_imports_are_own_modules(self):
        for py in sorted(self.gen.glob("fm_occ0[3-6]*.py")):
            for line in py.read_text().splitlines():
                m = re.match(r"\s*(?:import|from)\s+([A-Za-z_][\w.]*)", line)
                if not m:
                    continue
                mod = m.group(1)
                if mod.startswith("fm_"):
                    self.assertTrue(mod.startswith("fm_occ0"), f"{py.name}: {line}")
                for foreign in ("fm-deviation", "fm_deviation", "fm_lab", "fm_blocks", "fm_pipeline"):
                    self.assertNotIn(foreign, line, f"{py.name}: {line}")
        record("generated code imports nothing from fm-deviation", "none", "none", True)

    def test_10_embedded_library_identical(self):
        texts = {}
        for name in EMBEDDING:
            with open(GRC / f"{name}.grc", encoding="utf-8") as fh:
                doc = yaml.safe_load(fh)
            texts[name] = [b["parameters"]["source_code"] for b in doc["blocks"]
                           if b.get("id") == "epy_module" and b.get("name") == "occ_lib"][0]
        same = len(set(texts.values())) == 1
        record("occ_lib text identical in graphs 03, 04, 05, 06", "identical" if same else "differs",
               "identical", same)
        self.assertTrue(same)


def write_hand_inputs(folder, cfg, chans, measurands=None):
    folder.mkdir(parents=True, exist_ok=True)
    write_json(folder / "run.json", cfg)
    write_json(folder / "channels.json", chans)


class Stage03Alone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fm_occ_s36_alone_"))
        cls.gen = cls.tmp / "gen"
        compile_graphs(cls.gen, EMBEDDING)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_stage03_refuses_bad_configuration(self):
        work = self.tmp / "s03bad"
        work.mkdir()
        write_json(work / "run.json", run_profile(bandwidth_hz=0))
        np.zeros((2, FFT), dtype="<f4").tofile(work / "psd.f32")
        r = run([sys.executable, self.gen / "fm_occ03_channel_signal.py", "--work", work])
        record("stage 03 alone: bandwidth_hz 0 in run.json", f"rc {r.returncode}", "refused",
               r.returncode != 0 and "bandwidth_hz" in (r.stdout + r.stderr))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("bandwidth_hz", r.stdout + r.stderr)
        self.assertFalse((work / "channels.json").exists())

    def test_stage03_alone_on_known_tone(self):
        work = self.tmp / "s03"
        work.mkdir()
        write_json(work / "run.json", run_profile())
        tone_hz, level = 96_310_000 - 98_000_000, -30.0   # tone 10 kHz above the 96.3 MHz channel centre
        psd = []
        for w in range(2):
            x = synth_iq(FRAMES * FFT, 20e6, tones=[(tone_hz, level)], noise_power=0.0, seed=w)
            psd.append(psd_from_iq(x, FFT))
        np.asarray(psd, dtype="<f4").tofile(work / "psd.f32")
        r = run([sys.executable, self.gen / "fm_occ03_channel_signal.py", "--work", work])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        chans = json.loads((work / "channels.json").read_text())["channels"]
        P = np.fromfile(work / "chan_power.f32", dtype="<f4").reshape(2, -1).astype(float)
        i = next(n for n, c in enumerate(chans) if abs(c["freq_hz"] - 96_300_000) < 1)
        got = 10 * np.log10(P[:, i])
        ok = bool(np.all(np.abs(got - level) <= 2.0))
        record("stage 03 alone: tone channel 96.3 MHz (windows)", f"{got.mean():.2f} dBFS",
               f"{level:.1f} +-2", ok)
        others = np.delete(10 * np.log10(P), i, axis=1)
        record("stage 03 alone: other channels, max", f"{others.max():.1f} dBFS", "< -60", others.max() < -60)
        self.assertTrue(ok, got)
        self.assertLess(others.max(), -60)


class Stages04To06Alone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fm_occ_s36_alone_"))
        cls.gen = cls.tmp / "gen"
        compile_graphs(cls.gen, EMBEDDING)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _acq(self, folder, clipping):
        write_json(folder / "acquisition.json", {"source": "synthetic", "clipping": clipping,
                                                 "units": "dBFS", "calibration": "none",
                                                 "screening_only": True})

    def test_stage04_alone(self):
        work = self.tmp / "s04"
        chans = hand_channels(range(11, 91))
        C = len(chans["channels"])
        write_hand_inputs(work, run_profile(), chans)
        self._acq(work, True)
        db = np.full((10, C), -67.0)
        db[:, 5] = -40.0
        db[:, 7] = -25.0
        np.power(10, db / 10).astype("<f4").tofile(work / "chan_power.f32")
        r = run([sys.executable, self.gen / "fm_occ04_measurands.py", "--work", work])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        recs = read_ndjson(work / "measurands.ndjson")
        ok_n = len(recs) == 10
        record("stage 04 alone: records = windows", len(recs), 10, ok_n)
        got = np.array([r_["power_dbfs"] for r_ in recs])
        record("stage 04 alone: power_dbfs (max error, flat channels)",
               f"{np.max(np.abs(got - db)):.4f} dB", "< 0.01 dB", np.max(np.abs(got - db)) < 0.01)
        floors = [r_["floor_dbfs"] for r_ in recs]
        record("stage 04 alone: noise floor (10th percentile)", f"{np.mean(floors):.2f}", "-67.00",
               abs(np.mean(floors) + 67) < 0.01)
        margin = np.array([r_["margin_db"] for r_ in recs])
        record("stage 04 alone: margin of the two signal channels", f"{margin[0, 5]:.2f} / {margin[0, 7]:.2f}",
               "27.00 / 42.00", abs(margin[0, 5] - 27) < 0.01 and abs(margin[0, 7] - 42) < 0.01)
        record("stage 04 alone: floor_unreliable / clipping flags", f"{recs[0]['floor_unreliable']} / {recs[0]['clipping']}",
               "False / True", (not recs[0]["floor_unreliable"]) and recs[0]["clipping"] is True)
        self.assertTrue(ok_n)
        self.assertEqual(recs[3]["sample_start"], 3 * SAMPLES_PER_WINDOW)
        # floor unreliable: powers spread so that fewer than 5 channels lie within 3 dB of the floor
        work2 = self.tmp / "s04b"
        write_hand_inputs(work2, run_profile(), chans)
        self._acq(work2, False)
        levels = [-60.0 - 2.5 * k for k in range(56)] + [0.0] * (C - 56)   # sparse levels near the floor
        db2 = np.tile(np.array(levels), (10, 1))
        np.power(10, db2 / 10).astype("<f4").tofile(work2 / "chan_power.f32")
        r2 = run([sys.executable, self.gen / "fm_occ04_measurands.py", "--work", work2])
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        recs2 = read_ndjson(work2 / "measurands.ndjson")
        record("stage 04 alone: spread spectrum gives floor_unreliable", recs2[0]["floor_unreliable"],
               True, recs2[0]["floor_unreliable"] is True and recs2[0]["clipping"] is False)
        self.assertTrue(recs2[0]["floor_unreliable"])

    def test_stage05_alone_and_truncated_line(self):
        work = self.tmp / "s05"
        chans = hand_channels([11, 12, 13, 14])
        write_hand_inputs(work, run_profile(), chans)
        base = dict(floor_dbfs=-67.0, floor_unreliable=False, clipping=False, units="dBFS",
                    calibration="none", screening_only=True, gain={"lna_db": None, "vga_db": None, "amp_db": None})
        ch0 = [12, 12, 12, 12, 0, 0, 0, 0, 0, 0]
        ch1 = [8.0] * 10                      # between the thresholds: marginal, never occupied
        ch2 = [12, 12, 0, 12, 12, 12, 12, 12, 12, 12]
        ch3 = [12.0] * 10                     # window 1 has an unreliable floor: not counted for any channel
        recs = []
        for w in range(10):
            recs.append(dict(base, window=w, sample_start=w * SAMPLES_PER_WINDOW,
                             power_dbfs=[0.0] * 4,
                             margin_db=[ch0[w], ch1[w], ch2[w], ch3[w]],
                             floor_unreliable=(w == 1)))   # the flag applies to the whole window
        write_ndjson(work / "measurands.ndjson", recs)
        r = run([sys.executable, self.gen / "fm_occ05_rule.py", "--work", work])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        dec = read_ndjson(work / "decisions.ndjson")
        got = sorted((t["channel"], t["action"], d["window"]) for d in dec for t in d["transitions"])
        want = sorted([(11, "raise", 3), (11, "clear", 8), (13, "raise", 5), (14, "raise", 3)])
        record("stage 05 alone: transitions (channel, action, window)", str(got), str(want), got == want)
        marginal_ok = all(d["marginal"] == [False, True, False, False] for d in dec)
        record("stage 05 alone: marginal flag between thresholds", "only channel 12", "only channel 12",
               marginal_ok)
        occ = [sum(1 for d in dec if d["state"][p] == "occupied") for p in range(4)]
        record("stage 05 alone: windows occupied per channel", str(occ), "[5, 0, 5, 7]", occ == [5, 0, 5, 7])
        self.assertEqual(got, want)
        self.assertEqual(occ, [5, 0, 5, 7])
        self.assertTrue(marginal_ok)
        # truncated final line: refused, the complete records are kept
        work2 = self.tmp / "s05t"
        write_hand_inputs(work2, run_profile(), chans)
        text = (work / "measurands.ndjson").read_text()
        (work2 / "measurands.ndjson").write_text(text + '{"window": 10, "sample_start": 19988')
        r2 = run([sys.executable, self.gen / "fm_occ05_rule.py", "--work", work2])
        kept = len(read_ndjson(work2 / "decisions.ndjson"))
        record("stage 05 alone: truncated final line", f"rc {r2.returncode}, kept {kept} records",
               "refused (rc != 0), 10 kept", r2.returncode != 0 and "truncated" in (r2.stdout + r2.stderr)
               and kept == 10)
        self.assertNotEqual(r2.returncode, 0)
        self.assertIn("truncated", r2.stdout + r2.stderr)
        self.assertEqual(kept, 10)

    def test_stage06_alone_on_hand_made_files(self):
        work = self.tmp / "s06"
        chans = hand_channels([11, 12, 13, 14])
        write_hand_inputs(work, run_profile(), chans)
        states = {0: [1, 1, 1, 0, 0, 0, 0, 0, 0, 0], 1: [0] * 10, 2: [0, 0, 0, 0, 0, 1, 1, 1, 1, 1],
                  3: [0, 0, 0, 1, 1, 1, 1, 1, 1, 1]}
        dec = []
        for w in range(10):
            st = [states[p][w] for p in range(4)]
            trans = []
            for p, k in enumerate([11, 12, 13, 14]):
                prev = states[p][w - 1] if w else 0
                if st[p] and not prev:
                    trans.append({"channel": k, "action": "raise"})
                if prev and not st[p]:
                    trans.append({"channel": k, "action": "clear"})
            dec.append(dict(window=w, state=["occupied" if s else "absent" for s in st],
                            marginal=[False] * 4, transitions=trans,
                            occupancy_fraction=[0.0] * 4, floor_unreliable=False,
                            units="dBFS", calibration="none", screening_only=True,
                            gain={"lna_db": None, "vga_db": None, "amp_db": None}))
        write_ndjson(work / "decisions.ndjson", dec)
        means = [-40.0, -60.0, -50.0, -45.0]
        meas = [dict(window=w, sample_start=w * SAMPLES_PER_WINDOW, power_dbfs=means,
                     floor_dbfs=-67.0, margin_db=[0.0] * 4, floor_unreliable=False, clipping=False,
                     units="dBFS", calibration="none", screening_only=True,
                     gain={"lna_db": None, "vga_db": None, "amp_db": None}) for w in range(10)]
        write_ndjson(work / "measurands.ndjson", meas)
        r = run([sys.executable, self.gen / "fm_occ06_report.py", "--work", work])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rep = strict_json((work / "report" / "report.json").read_text())
        occ = [c["occupied_windows"] for c in rep["channels"]]
        record("stage 06 alone: occupied windows per channel", str(occ), "[3, 0, 5, 7]", occ == [3, 0, 5, 7])
        raises = [c["raise_count"] for c in rep["channels"]]
        clears = [c["clear_count"] for c in rep["channels"]]
        record("stage 06 alone: raise / clear counts", f"{raises} / {clears}", "[1,0,1,1] / [1,0,0,0]",
               raises == [1, 0, 1, 1] and clears == [1, 0, 0, 0])
        mp = [round(c["mean_power_dbfs"], 6) for c in rep["channels"]]
        record("stage 06 alone: mean power per channel", str(mp), str(means), mp == means)
        proc = subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=work / "report", capture_output=True,
                              text=True)
        record("stage 06 alone: sha256sum -c", f"rc {proc.returncode}", "rc 0", proc.returncode == 0)
        before = sha_map(work / "report")
        r2 = run([sys.executable, self.gen / "fm_occ06_report.py", "--work", work])
        record("stage 06 alone: second run refused", f"rc {r2.returncode}", "refused",
               r2.returncode != 0 and sha_map(work / "report") == before)
        self.assertEqual(occ, [3, 0, 5, 7])
        self.assertEqual(proc.returncode, 0)
        self.assertNotEqual(r2.returncode, 0)
        self.assertEqual(sha_map(work / "report"), before)


if __name__ == "__main__":
    suite = unittest.TestSuite()
    for case in (Pipeline, Stage03Alone, Stages04To06Alone):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(case))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    print("\n%-74s %-44s %-30s %s" % ("check", "measured", "truth / limit", "result"))
    for name, measured, expected, status in RESULTS:
        print("%-74s %-44s %-30s %s" % (name, measured, expected, status))
    failed = sum(1 for r in RESULTS if r[3] != "PASS")
    print(f"\n{len(RESULTS) - failed} PASS, {failed} FAIL")
    sys.exit(0 if result.wasSuccessful() and not failed else 1)

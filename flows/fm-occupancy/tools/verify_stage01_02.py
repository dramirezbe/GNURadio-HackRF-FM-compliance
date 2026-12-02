"""Verification of stages 01 and 02 of the FM occupancy flow (tooling, no flow logic).

Compiles the two graphs with grcc into a temporary folder, runs the synthetic source with known
truth (truth.json written by stage 01), then checks acquisition.json, iq.c64, psd.f32 and the
per-channel powers against the truth. Also checks the refusals (bandwidth 0, different
configuration in one --work) and the import rules of the generated code. The --real path is never
run here.

    uv run python flows/fm-occupancy/tools/verify_stage01_02.py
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

FLOW = Path(__file__).resolve().parents[1]
REPO = FLOW.parents[1]
GRC = FLOW / "grc"
FFT = 8192
RESULTS = []  # rows printed as a table at the end


def record(name, value, truth, ok, unit="dB"):
    RESULTS.append((name, value, truth, unit, "PASS" if ok else "FAIL"))


def run(cmd, timeout=900, env=None):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout, env=env)


class Stages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fm_occ_verify_"))
        cls.gen = cls.tmp / "gen"
        cls.gen.mkdir()
        cls.env = dict(os.environ, FM_OCC_ROOT=str(FLOW))
        for grc in ("fm_occ01_acquisition", "fm_occ02_channelization"):
            r = run(["grcc", "-o", cls.gen, GRC / f"{grc}.grc"])
            assert r.returncode == 0, r.stdout + r.stderr
        cls.work = cls.tmp / "work"
        r = run([sys.executable, cls.gen / "fm_occ01_acquisition.py", "--synth", "--work", cls.work,
                 "--seconds", "2"], env=cls.env)
        cls.stage1_rc = r.returncode
        cls.stage1_out = r.stdout + r.stderr
        r2 = run([sys.executable, cls.gen / "fm_occ02_channelization.py", "--work", cls.work], env=cls.env)
        cls.stage2_rc = r2.returncode
        cls.stage2_out = r2.stdout + r2.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # --- stage 01 ---------------------------------------------------------
    def test_01_stages_run(self):
        self.assertEqual(self.stage1_rc, 0, self.stage1_out[-800:])
        self.assertEqual(self.stage2_rc, 0, self.stage2_out[-800:])

    def test_02_acquisition_json(self):
        acq = json.loads((self.work / "acquisition.json").read_text())
        self.assertEqual(acq["samples"], 40_000_000)
        self.assertEqual(acq["sample_rate"], 20_000_000)
        self.assertEqual(acq["center_hz"], 98_000_000)
        self.assertEqual(acq["bandwidth_hz"], 20_000_000)
        self.assertIsNone(acq["lna_db"])
        self.assertIsNone(acq["amp_db"])
        self.assertEqual((acq["units"], acq["calibration"], acq["screening_only"]), ("dBFS", "none", True))
        self.assertFalse(acq["clipping"])
        self.assertFalse(acq["gain_selected"])
        self.assertLess(acq["near_full_scale_ratio"], 1e-4)
        truth = json.loads((self.work / "truth.json").read_text())
        dc_ok = abs(acq["dc_i"] - truth["dc_i"]) < 0.002 and abs(acq["dc_q"] - truth["dc_q"]) < 0.002
        record("raw DC I,Q (truth 0.037, 0.006)", f"{acq['dc_i']:.4f}, {acq['dc_q']:.4f}",
               "0.037, 0.006", dc_ok, "")
        self.assertTrue(dc_ok)
        record("near_full_scale_ratio", f"{acq['near_full_scale_ratio']:.1e}", "< 1e-4", True, "")
        record("power raw / conditioned", f"{acq['power_dbfs_raw']:.2f} / {acq['power_dbfs']:.2f}",
               "-", True, "dBFS")

    def test_03_iq_file_and_dc_removal(self):
        size = (self.work / "iq.c64").stat().st_size
        self.assertEqual(size, round(20e6 * 2) * 8)
        iq = np.fromfile(self.work / "iq.c64", dtype="<c8")
        mean = complex(iq.mean())
        ok = abs(mean) < 0.002
        record("conditioned mean |I+jQ| (after DC removal)", f"{abs(mean):.5f}", "~0", ok, "")
        self.assertTrue(ok, mean)

    def test_04_refuse_bandwidth_zero(self):
        d = self.tmp / "bw0"
        d.mkdir()
        run_json = json.loads((self.work / "run.json").read_text())
        run_json["bandwidth_hz"] = 0
        (d / "run.json").write_text(json.dumps(run_json))
        r = run([sys.executable, self.gen / "fm_occ01_acquisition.py", "--synth", "--work", d], env=self.env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("bandwidth_hz", r.stdout + r.stderr)
        r2 = run([sys.executable, self.gen / "fm_occ02_channelization.py", "--work", d], env=self.env)
        self.assertNotEqual(r2.returncode, 0)
        self.assertIn("bandwidth_hz", r2.stdout + r2.stderr)
        record("bandwidth_hz 0 in run.json", "refused (stage 01 and 02)", "refused", True, "")

    def test_05_refuse_different_configuration(self):
        r = run([sys.executable, self.gen / "fm_occ01_acquisition.py", "--synth", "--work", self.work,
                 "--lna", "16"], env=self.env)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--lna", r.stderr)
        r2 = run([sys.executable, self.gen / "fm_occ01_acquisition.py", "--synth", "--work", self.work,
                  "--center", "98100000"], env=self.env)
        self.assertNotEqual(r2.returncode, 0)
        self.assertIn("different configuration", r2.stdout + r2.stderr)
        r3 = run([sys.executable, self.gen / "fm_occ01_acquisition.py", "--synth", "--work", self.work,
                  "--amp"], env=self.env)
        self.assertEqual(r3.returncode, 2)
        self.assertIn("--amp", r3.stderr)
        record("second --synth with --lna 16 in same --work", "refused (argparse)", "refused", True, "")
        record("--synth with --amp", "refused (argparse)", "refused", True, "")
        record("second --synth with other centre in same --work", "refused (config)", "refused", True, "")

    def test_06_channel_powers(self):
        psd = np.fromfile(self.work / "psd.f32", dtype="<f4")
        self.assertEqual(psd.size % FFT, 0)
        psd = psd.reshape(-1, FFT)
        windows = psd.shape[0]
        # Window w is the exact mean of frames w*N .. (w+1)*N-1, i.e. samples [w*win, (w+1)*win).
        frames_per_window = 244
        win = frames_per_window * FFT / 20e6
        expected = (40_000_000 // FFT) // frames_per_window
        record("windows (expected 20)", windows, expected, windows == expected, "")
        self.assertEqual(windows, expected)
        fs, fc = 20e6, 98e6
        f = fc + (np.arange(FFT) - FFT // 2) * fs / FFT
        truth = json.loads((self.work / "truth.json").read_text())
        chans = truth["channels"]

        def on_at(ch, t):
            return any(a <= t < b for a, b in ch["on_intervals_s"])

        def state(ch, t0, t1):
            """True: on all through [t0, t1]; False: off all through; None: a switch inside."""
            vals = [on_at(ch, t) for t in np.linspace(t0 + 1e-4, t1 - 1e-4, 64)]
            if all(vals):
                return True
            if not any(vals):
                return False
            return None

        def win_state(ch, w):
            return state(ch, w * win, (w + 1) * win)

        def chan_db(c):
            total = np.abs(f - c) <= 100e3
            used = total & (np.abs(f - fc) > 30e3)
            p = psd[:, used].sum(axis=1) * (total.sum() / used.sum())
            return 10 * np.log10(p)

        meas = {ch["name"]: chan_db(ch["channel_hz"]) for ch in chans}

        # 1. Every window with a definite state is within 3 dB of the truth (tones on, noise always on).
        floor_vals = []
        for ch in chans:
            name = ch["name"]
            on_w, off_w = [], []
            for w in range(windows):
                st = True if ch["kind"] == "noise" else win_state(ch, w)
                if st is True:
                    on_w.append(w)
                elif st is False:
                    off_w.append(w)
            if on_w:
                err = np.abs(meas[name][on_w] - ch["level_dbfs"])
                ok = bool(err.max() <= 3.0)
                record(f"{name} {ch['kind']} on-windows vs truth {ch['level_dbfs']:.0f} dBFS",
                       f"mean {meas[name][on_w].mean():.2f}, max err {err.max():.2f}", "+-3 dB", ok)
                self.assertTrue(ok, f"{name}: {meas[name][on_w]}")
            if off_w:
                floor_vals.append(meas[name][off_w])
                record(f"{name} off-windows", f"mean {meas[name][off_w].mean():.2f}", "floor", True)
        floor_all = np.concatenate(floor_vals)
        floor_ref = float(np.median(floor_all))
        floor_ok = -70 <= floor_ref <= -60
        record("off-channel floor (all off windows)", f"{floor_ref:.1f}", "-67 +-3", floor_ok)
        self.assertTrue(floor_ok)

        # 2. Switch edges: the first window lying entirely after a switch shows the new state.
        #    Off -> floor (within 3 dB of the measured floor); on -> truth (within 3 dB).
        edge_rows = []
        for ch in chans:
            if ch["kind"] != "tone":
                continue
            edges = sorted({t for a, b in ch["on_intervals_s"] for t in (a, b)
                            if 0 < t < truth["seconds"]})
            for t_sw in edges:
                w = int(np.ceil(t_sw / win - 1e-9))
                if w >= windows:
                    continue
                st = win_state(ch, w)
                if st is None:
                    continue
                m = meas[ch["name"]][w]
                if st:
                    ok = abs(m - ch["level_dbfs"]) <= 3.0
                    ref = ch["level_dbfs"]
                    kind = "on"
                else:
                    ok = abs(m - floor_ref) <= 3.0
                    ref = floor_ref
                    kind = "off"
                edge_rows.append((ch["name"], kind, t_sw, w, m, ref, ok))
                self.assertTrue(ok, f"{ch['name']} {kind} at {t_sw}: window {w} = {m:.2f}, ref {ref:.2f}")
        n_on = sum(1 for r in edge_rows if r[1] == "on")
        n_off = sum(1 for r in edge_rows if r[1] == "off")
        worst_on = max((abs(r[4] - r[5]) for r in edge_rows if r[1] == "on"), default=float("nan"))
        worst_off = max((abs(r[4] - r[5]) for r in edge_rows if r[1] == "off"), default=float("nan"))
        record(f"first window after switch-on ({n_on} edges): max err",
               f"{worst_on:.2f}", "+-3 dB", worst_on <= 3.0, "dB")
        record(f"first window after switch-off ({n_off} edges): max err from floor",
               f"{worst_off:.2f}", "+-3 dB", worst_off <= 3.0, "dB")
        self.assertGreater(n_on + n_off, 0)

        # 3. Margin: on-channel windows against the strongest settled-off tone in the same window
        #    (off for the window and the 0.5 s before it).
        def settled_off(ch, w):
            return state(ch, max(0.0, w * win - 0.5), (w + 1) * win) is False

        margins = []
        for w in range(windows):
            on_tones = [c for c in chans if c["kind"] == "tone" and win_state(c, w) is True]
            off_tones = [c for c in chans if c["kind"] == "tone" and settled_off(c, w)]
            for c in on_tones:
                if off_tones:
                    margins.append(meas[c["name"]][w] - max(meas[o["name"]][w] for o in off_tones))
        margin = min(margins) if margins else float("nan")
        record("min on-vs-settled-off margin across windows", f"{margin:.1f}", "> 15", margin > 15)
        self.assertGreater(margin, 15)
        self.assertTrue(len(margins) > 0)

        # 4. A tone changes state between windows.
        changes = 0
        for ch in chans:
            if ch["kind"] != "tone":
                continue
            # Compare consecutive windows with a definite state (a window holding a switch is skipped).
            states = [st for st in (win_state(ch, w) for w in range(windows)) if st is not None]
            changes += sum(1 for a, b in zip(states, states[1:]) if a != b)
        record("tone state changes between windows", changes, ">= 1", changes >= 1, "")
        self.assertGreaterEqual(changes, 1, "no tone changes state between windows")

    def test_15_psd_matches_numpy_reference(self):
        """psd.f32 equals an independent numpy average of the same iq.c64, window by window."""
        from gnuradio.fft import window as gr_window  # the same Blackman taps as the graph
        fft, frames = 8192, 244
        taps = np.asarray(gr_window.blackman(fft), dtype=np.float64)
        norm = 1.0 / (fft * np.sum(taps ** 2) * frames)  # 1/(N sum w^2), and 1/N for the mean
        psd = np.fromfile(self.work / "psd.f32", dtype="<f4").reshape(-1, fft).astype(np.float64)
        iq = np.memmap(self.work / "iq.c64", dtype="<c8", mode="r")
        worst_rel_peak, worst_rel_elem = 0.0, 0.0
        for w in range(psd.shape[0]):
            block = np.asarray(iq[w * frames * fft:(w + 1) * frames * fft]).reshape(frames, fft)
            spec = np.fft.fftshift(np.fft.fft(block.astype(np.complex128) * taps, axis=1), axes=1)
            ref = np.sum(np.abs(spec) ** 2, axis=0) * norm
            diff = np.abs(psd[w] - ref)
            worst_rel_peak = max(worst_rel_peak, float(diff.max() / ref.max()))
            significant = ref > 1e-6 * ref.max()
            worst_rel_elem = max(worst_rel_elem, float((diff[significant] / ref[significant]).max()))
        ok = worst_rel_peak < 1e-5 and worst_rel_elem < 1e-4
        record("psd.f32 vs numpy reference (max diff / window peak)", f"{worst_rel_peak:.2e}", "< 1e-5", ok, "")
        record("psd.f32 vs numpy reference (max rel. diff, bins > -60 dB)", f"{worst_rel_elem:.2e}", "< 1e-4", ok, "")
        self.assertTrue(ok, (worst_rel_peak, worst_rel_elem))

    # --- generated code rules --------------------------------------------
    def test_07_generated_imports(self):
        allowed = re.compile(r"^(fm_occ01_acquisition|fm_occ02_channelization)_")
        for py in sorted(self.gen.glob("*.py")):
            for line in py.read_text().splitlines():
                m = re.match(r"\s*(?:import|from)\s+([A-Za-z_][\w.]*)", line)
                if not m:
                    continue
                mod = m.group(1)
                if mod.startswith("fm_") or mod.startswith("fm-"):
                    self.assertTrue(allowed.match(mod), f"{py.name}: {line}")
                self.assertNotIn("fm-deviation", line, f"{py.name}: {line}")
        record("generated imports of fm_* modules", "only own graph modules", "none foreign", True, "")

    def test_08_no_import_from_fm_deviation(self):
        bad = []
        for path in list(FLOW.rglob("*.grc")) + list(FLOW.rglob("*.py")):
            text = path.read_text(errors="ignore")
            for line in text.splitlines():
                if re.match(r"\s*(import|from)\s", line) and ("fm_deviation" in line or "fm-deviation" in line
                                                                or re.search(r"\bfm_(lab|blocks|live|pipeline|unified)\b", line)):
                    bad.append(f"{path.name}: {line.strip()}")
        self.assertEqual(bad, [])
        record("imports from flows/fm-deviation", "none", "none", True, "")

    # --- gain selection (--autogain). No hardware: the capture function is replaced. -----------
    def _cli(self):
        """The generated stage 01 CLI module (flows only use stdlib + numpy here)."""
        import importlib
        sys.path.insert(0, str(self.gen))
        os.environ["FM_OCC_ROOT"] = str(FLOW)
        return importlib.import_module("fm_occ01_acquisition_cli")

    def test_10_gain_ladder_fake_source(self):
        cli = self._cli()
        n = 200_000  # 0.01 s at 20 MS/s; clip_limit 1e-5 allows 2 samples
        clipped = {16: 0, 24: 0, 32: 0, 40: 4, 48: 0, 56: n}  # by total gain: 40 is over, 48 is fine again
        def fake(lna, vga, count):
            x = np.full(count, 0.1 + 0j, dtype=np.complex64)
            x[:min(count, clipped.get(lna + vga, count))] = 1.0
            return x
        chosen, ladder = cli.select_gain(fake, 1e-5, 20e6, seconds=0.01)
        ok = chosen is not None and chosen[0] + chosen[1] == 48
        record("gain ladder, fake source: chosen total (48 expected, non-monotone table)",
               None if chosen is None else chosen[0] + chosen[1], 48, ok, "dB")
        self.assertTrue(ok, chosen)
        self.assertEqual(len(ladder), len(cli.ladder_points()))

    def test_11_gain_ladder_scaled_synthetic(self):
        cli = self._cli()
        base = np.fromfile(self.work / "iq.c64", dtype="<c8", count=10_000_000)
        m = np.maximum(np.abs(base.real), np.abs(base.imag))
        v101 = float(np.sort(m)[-101])  # 101 samples are the first ones able to exceed the 100 allowed
        points = [(0, 16), (8, 16), (16, 16), (24, 16), (32, 16), (40, 16)]  # totals 16..56, 8 dB steps
        rows = []
        for g_clip in (40, 48, 56):  # the first total at which clipping begins
            scale = 0.9905 / (v101 * 10 ** (g_clip / 20))
            def cap(lna, vga, count, scale=scale):
                return (base[:count] * np.complex64(scale * 10 ** ((lna + vga) / 20)))
            chosen, ladder = cli.select_gain(cap, 1e-5, 20e6, points=points, seconds=0.5)
            ratios = {lna + vga: r for lna, vga, r in ladder}
            known = ratios[g_clip] > 1e-5 and ratios[g_clip - 8] <= 1e-5
            got = None if chosen is None else chosen[0] + chosen[1]
            ok = known and got == g_clip - 8
            rows.append((g_clip, got, ratios[g_clip - 8], ratios[g_clip], ok))
            record(f"scaled synthetic, clipping begins at {g_clip} dB: chosen total",
                   f"{got} (ratio {ratios[g_clip - 8]:.1e} / {ratios[g_clip]:.1e})", g_clip - 8, ok, "dB")
            self.assertTrue(ok, rows[-1])

    def test_12_autogain_profile_path(self):
        cli = self._cli()
        base = np.fromfile(self.work / "iq.c64", dtype="<c8", count=10_000_000)
        m = np.maximum(np.abs(base.real), np.abs(base.imag))
        scale = 0.9905 / (float(np.sort(m)[-101]) * 10 ** (40 / 20))  # clipping begins at total 40 dB
        calls = []
        def fake_hackrf(lna, vga, count, cfg):
            calls.append((lna, vga))
            return base[:count] * np.complex64(scale * 10 ** ((lna + vga) / 20))
        work = self.tmp / "autogain"
        original = cli.hackrf_capture
        cli.hackrf_capture = fake_hackrf  # the only hardware call is replaced; the HackRF is never opened
        try:
            cli.main(["--real", "--autogain", "--work", str(work)])
            run_json = json.loads((work / "run.json").read_text())
            # Expected: the highest total whose ratio is at most clip_limit, from the ladder in run.json.
            passing = [lna + vga for lna, vga, r in run_json["gain_ladder"] if r <= 1e-5]
            expected_total = max(passing)
            got_total = run_json["lna_db"] + run_json["vga_db"]
            ok = got_total == expected_total and run_json["gain_selected"] is True
            ok = ok and len(run_json["gain_ladder"]) == 28 and len(calls) == 28
            record("autogain profile: run.json total gain (fake capture, clip at 40 dB)",
                   f"lna {run_json['lna_db']}, vga {run_json['vga_db']} (total {got_total})",
                   f"total {expected_total}", ok, "dB")
            self.assertTrue(ok, run_json)
            calls.clear()
            cli.main(["--real", "--autogain", "--work", str(work)])  # reuse: no new ladder
            self.assertEqual(calls, [])
        finally:
            cli.hackrf_capture = original

    def test_13_autogain_refuses_without_a_passing_gain(self):
        cli = self._cli()
        def always_clipped(lna, vga, count, cfg):
            return np.ones(count, dtype=np.complex64)
        original = cli.hackrf_capture
        cli.hackrf_capture = always_clipped
        try:
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["--real", "--autogain", "--work", str(self.tmp / "noclip")])
            self.assertIn("no gain", str(ctx.exception))
            record("autogain with no passing gain", "refused", "refused", True, "")
        finally:
            cli.hackrf_capture = original

    def test_14_autogain_argument_refusals(self):
        cli = self._cli()
        with self.assertRaises(SystemExit) as ctx:
            cli.parse(["--synth", "--autogain"])
        self.assertEqual(ctx.exception.code, 2)
        with self.assertRaises(SystemExit) as ctx2:
            cli.parse(["--real", "--autogain", "--lna", "16"])
        self.assertEqual(ctx2.exception.code, 2)
        record("--autogain with --synth or with --lna", "refused (argparse)", "refused", True, "")

    def test_16_choose_gain_tie_break_prefers_higher_lna(self):
        cli = self._cli()
        self.assertEqual(cli.choose_gain([(8, 16, 0.0), (24, 16, 0.0), (16, 16, 0.0)], 1e-5)[:2], (24, 16))
        self.assertEqual(cli.choose_gain([(24, 16, 0.0), (8, 16, 0.0)], 1e-5)[:2], (24, 16))
        self.assertEqual(cli.choose_gain([(8, 30, 0.0), (16, 22, 0.0)], 1e-5)[:2], (16, 22))
        self.assertIsNone(cli.choose_gain([(8, 16, 2e-5)], 1e-5))
        points = cli.ladder_points()
        totals = [l + v for l, v in points]
        ok = totals == list(range(16, 71, 2)) and len(points) == 28
        record("ladder: one rung per total gain, highest LNA per total", len(points), 28, ok, "rungs")
        self.assertTrue(ok)
        record("choose_gain tie-break: equal total, prefer higher LNA", "(24,16) and (16,22) cases", "higher LNA", True, "")

    # --- optional replay (cached recording, read only) -------------------
    def test_09_replay_cached_recording(self):
        meta = REPO / "flows/fm-deviation/runs/inputs/01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-meta"
        if not meta.is_file():
            self.skipTest("cached recording not present")
        d = self.tmp / "replay"
        r = run([sys.executable, self.gen / "fm_occ01_acquisition.py", "--database", "--meta", meta,
                 "--work", d], env=self.env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        acq = json.loads((d / "acquisition.json").read_text())
        ok = acq["samples"] == 26214400
        record("replay: samples = whole recording (not looped)", acq["samples"], 26214400, ok, "")
        self.assertTrue(ok)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Stages)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    print("\n%-58s %-34s %-14s %s" % ("check", "measured", "truth/limit", "result"))
    for name, value, truth, unit, status in RESULTS:
        print("%-58s %-34s %-14s %s %s" % (name, value, truth, status, unit))
    sys.exit(0 if result.wasSuccessful() else 1)

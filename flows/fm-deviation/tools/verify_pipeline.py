#!/usr/bin/env python3
"""Compile all designs and check synthetic and 20-MS/s replay end to end."""
import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import fm_lab as lab


def cli(base, *args):
    subprocess.run([sys.executable, str(ROOT/"tools/run_pipeline.py"),
                    "--work", str(base), *args], cwd=ROOT, check=True)


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="fm-lab-verify-")
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)

    def test_batch_grc_compile(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT), FM_LAB_RUN=str(self.root/"not-prepared"))
        graphs = sorted((ROOT/"grc").glob("fm0*.grc"))
        self.assertEqual(len(graphs), 7)
        subprocess.run(["grcc", "-o", str(self.root/"compile"), *map(str, graphs)],
                       cwd=ROOT, env=env, check=True)
        for graph in graphs:
            self.assertTrue((self.root/"compile"/f"{graph.stem}.py").is_file())

    def test_grc_visible_text_is_not_null(self):
        for graph in sorted((ROOT/"grc").glob("*.grc")):
            with self.subTest(graph=graph.name):
                params = yaml.safe_load(graph.read_text())["options"]["parameters"]
                for key in ("title", "author", "copyright", "description"):
                    self.assertIsInstance(params.get(key), str, key)

    def test_grc_f6_without_xterm(self):
        project, work = self.root/"grc-project", self.root/"grc-run"
        shutil.copytree(ROOT/"tools", project/"tools", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT/"grc", project/"grc", ignore=shutil.ignore_patterns("*.py", "__pycache__"))
        for name in ("fm_lab.py", "fm_blocks.py"):
            shutil.copyfile(ROOT/name, project/name)
        launcher = project/"tools/open_grc.py"
        env = dict(os.environ, PYTHONPATH=str(project), FM_LAB_RUN=str(work),
                   GR_CONF_GRC_XTERM_EXECUTABLE=str(launcher))
        grc = project/"grc"
        first = grc/"fm01_acquire_sigmf.grc"
        second = grc/"fm02_channelization_tracking.grc"
        driver_probe = """from gnuradio import gr
from gnuradio.grc.workflows.common import add_xterm_to_run_command
import subprocess
import sys
terminal = gr.prefs().get_string('grc', 'xterm_executable', 'xterm')
sys.exit(subprocess.run(add_xterm_to_run_command(
    [sys.executable, '-u', sys.argv[1]], terminal)).returncode)
"""
        subprocess.run(["grcc", "-o", grc, first, second], cwd=project, env=env, check=True)
        arg = [sys.executable, "-c", driver_probe]
        before = subprocess.run(arg+[str(second.with_suffix(".py"))], cwd=grc, env=env,
                                capture_output=True, text=True)
        self.assertNotEqual(before.returncode, 0)
        self.assertIn("Run prepare first", before.stderr)
        for graph in (first, second):
            result = subprocess.run(arg+[str(graph.with_suffix(".py"))], cwd=grc, env=env,
                                    capture_output=True, text=True, check=True)
            self.assertIn("verified", result.stdout)
        self.assertEqual(json.loads((work/"acquisition.json").read_text())["samples"], 2_000_000)
        self.assertTrue((work/"02.done").is_file())

    def test_measurement_gates(self):
        n = lab.WINDOW
        time = np.arange(n)/lab.CHANNEL_RATE
        x = 3000*np.sin(2*np.pi*19000*time)
        p = np.full(n, 0.25)
        result = lab.measure(x, p, 2)
        self.assertEqual(result["sample_start"], 16000)
        self.assertAlmostEqual(result["pilot_amplitude_hz"], 3000, places=6)
        self.assertAlmostEqual(result["mpx_mean_square_hz2"], 4_500_000)
        self.assertAlmostEqual(result["power_db_relative"], -6.0205999)
        self.assertEqual(lab.measure(x, p*0, 0)["quality"], "low_iq_power")
        x[0] = 195_000
        self.assertEqual(lab.measure(x, p, 0)["quality"], "phase_near_wrap")
        x[0] = np.nan
        self.assertEqual(lab.measure(x, p, 0)["quality"], "nonfinite_or_invalid")

    def test_rule_gap_and_hysteresis(self):
        rule = lab.LabRule("test")

        def row(i, value, quality="ok_lab"):
            return dict(window=i, sample_start=i*lab.WINDOW, sample_count=lab.WINDOW,
                        quality=quality, peak_hz=value)

        self.assertIsNone(rule.evaluate(row(0, 65_000))["action"])
        self.assertEqual(rule.evaluate(row(2, 65_000))["reason"], "missing_windows")
        self.assertIsNone(rule.evaluate(row(3, 65_000))["action"])
        self.assertIsNone(rule.evaluate(row(4, 65_000))["action"])
        self.assertEqual(rule.evaluate(row(5, 65_000))["action"], "raise")
        self.assertIsNone(rule.evaluate(row(6, 53_000))["action"])
        self.assertEqual(rule.evaluate(row(7, None, "low_iq_power"))["state"], "indeterminate")
        self.assertEqual(rule.evaluate(row(8, 60_000))["state"], "active")
        self.assertIsNone(rule.evaluate(row(9, 53_000))["action"])
        self.assertEqual(rule.evaluate(row(10, 50_000))["action"], "clear")
        with self.assertRaisesRegex(ValueError, "Out-of-order"):
            rule.evaluate(row(10, 65_000))

    def test_synthetic_chain(self):
        base = self.root/"synth"
        cli(base, "prepare", "synthetic")
        cli(base, "run")
        raw = np.fromfile(base/"source.sigmf-data", dtype=np.int8).reshape(-1, 2)
        wide = np.fromfile(base/"wide.c64", dtype="<c8")
        expected = (raw[:, 0].astype(np.float32)+1j*raw[:, 1])/128.0
        np.testing.assert_array_equal(wide, expected)
        power = np.fromfile(base/"wide_power.f32", dtype="<f4")
        np.testing.assert_allclose(power, np.mean(
            np.abs(wide.reshape(50, -1))**2, axis=1), rtol=2e-5)
        tracking = lab.rows(base/"tracking.ndjson")
        self.assertAlmostEqual(tracking[0]["estimate_hz"], 139, delta=4)
        self.assertGreater(tracking[24]["applied_hz"], 150)
        self.assertLess(abs(tracking[24]["applied_hz"]-tracking[24]["estimate_hz"]), 12)
        self.assertIn("hold_low_quality", {r["status"] for r in tracking})
        metrics = lab.rows(base/"measurands.ndjson")
        self.assertEqual(len(metrics), 49)
        self.assertAlmostEqual(metrics[4]["peak_hz"], 31_000, delta=1000)
        self.assertAlmostEqual(metrics[4]["pilot_amplitude_hz"], 3000, delta=50)
        self.assertGreater(metrics[17]["peak_hz"], 69_000)
        self.assertEqual(metrics[40]["quality"], "low_iq_power")
        self.assertIn("phase_near_wrap", {r["quality"] for r in metrics})
        self.assertTrue(all(not r["legal_eligible"] for r in metrics))
        rds = np.fromfile(base/"rds_band.f32", dtype="<f4")[8000:16000]
        tone = 2*abs(rds @ np.exp(-2j*np.pi*57_000*np.arange(len(rds))/400_000))/len(rds)
        self.assertAlmostEqual(tone, 900, delta=70)
        decisions = lab.rows(base/"decisions.ndjson")
        self.assertEqual([r["action"] for r in decisions if r["action"]], ["raise", "clear"])
        archive = base/"archive"
        report = lab.rows(archive/"decisions.ndjson")
        self.assertEqual(decisions, report)
        raise_event = next(r for r in decisions if r["action"] == "raise")
        start = raise_event["sample_start"]
        data = archive/(raise_event["event_id"]+".sigmf-data")
        meta = archive/(raise_event["event_id"]+".sigmf-meta")
        x = np.fromfile(base/"channel.c64", dtype="<c8")
        np.testing.assert_array_equal(np.fromfile(data, dtype="<c8"), x[start-8000:start+16000])
        self.assertIn(hashlib.sha512(data.read_bytes()).hexdigest(), meta.read_text())
        subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=archive, check=True)

    def test_replay_20_msps_format(self):
        # A fabricated ci8_le pair with the public dataset's format, rate and size.
        # Does not use or claim to verify the actual capture.
        original, base = self.root/"fixture20", self.root/"replay20"
        original.mkdir()
        cfg = dict(lab.DEFAULT, sample_rate=20_000_000, seconds=0.14)
        lab.make_synthetic(original, cfg)
        meta, data = original/"source.sigmf-meta", original/"source.sigmf-data"
        md = json.loads(meta.read_text())
        iq = data.read_bytes()
        count = 52_428_800
        complete, tail = divmod(count, len(iq))
        with data.open("wb") as f:
            for _ in range(complete):
                f.write(iq)
            f.write(iq[:tail])
        md["global"].update({"core:datatype": "ci8_le", "core:sha512": lab.digest(data, "sha512"),
                             "hackrf:trace_length_bytes": count,
                             "hackrf:trace_length_samples": count//2})
        lab.dump(meta, md)
        cli(base, "prepare", "replay", "--meta", str(meta), "--no-track")
        cli(base, "run")
        metrics = lab.rows(base/"measurands.ndjson")
        self.assertEqual(len(metrics), 64)
        self.assertAlmostEqual(metrics[2]["pilot_amplitude_hz"], 3000, delta=70)
        self.assertEqual({r["status"] for r in lab.rows(base/"tracking.ndjson")}, {"disabled"})
        self.assertEqual({r["action"] for r in lab.rows(base/"decisions.ndjson")}, {None})
        self.assertEqual(len(list((base/"archive").glob("*.sigmf-data"))), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)

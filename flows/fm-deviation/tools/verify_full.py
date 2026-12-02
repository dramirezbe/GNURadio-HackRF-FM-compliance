#!/usr/bin/env python3
"""Validate the single-file distribution and the equivalent exported GRC."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT/"runs/inputs/01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-meta"


class FullTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fm-final-check-")
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.standalone = self.dir/"fm_pipeline.py"
        shutil.copy2(ROOT/"fm_pipeline.py", self.standalone)
        self.env = dict(os.environ, QT_QPA_PLATFORM="offscreen",
                        XDG_CONFIG_HOME=str(self.dir/"config"), XDG_CACHE_HOME=str(self.dir/"cache"),
                        MPLCONFIGDIR=str(self.dir/"matplotlib"))
        for key in ("PYTHONPATH", "FM_LAB_RUN", "FM_FULL_MODE"):
            self.env.pop(key, None)

    def run_live(self, command, work, expected, minimum):
        log = self.dir/"qt.log"
        with log.open("w") as f:
            proc = subprocess.Popen(command, env=self.env, cwd=self.dir, stdout=f, stderr=f)
            try:
                deadline = time.monotonic()+18
                while time.monotonic() < deadline and proc.poll() is None:
                    for report in (work/"live").glob("*/report.json"):
                        obj = json.loads(report.read_text())
                        if obj["windows"] >= minimum:
                            self.assertEqual(obj["input"]["source"], expected)
                            print(f"{expected}: {obj['windows']} windows, {obj['windows_per_s']:.1f}/s",
                                  flush=True)
                            return obj, report
                    time.sleep(0.15)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
        self.fail(log.read_text())

    def test_synth_standalone(self):
        work = self.dir/"profile"
        obj, report = self.run_live(
            [sys.executable, self.standalone, "--synth", "--demo-iq-image", "--work", work],
            work, "synthetic", 112)
        self.assertGreaterEqual(obj["last"]["cycle"], 2)
        self.assertGreater(len(obj["retained_clips"]), 0)
        self.assertFalse(obj["legal_eligible"])
        self.assertEqual(obj["input"]["iq_image_real"], 0.14)
        for clip in obj["retained_clips"]:
            with (report.parent/clip["iq"]).open("rb") as stream:
                self.assertEqual(hashlib.file_digest(stream, "sha256").hexdigest(), clip["sha256"])

    @unittest.skipUnless(EXAMPLE.is_file() and EXAMPLE.with_suffix(".sigmf-data").is_file(),
                         "Database capture 01 is not cached.")
    def test_actual_database_standalone(self):
        work = self.dir/"database"
        obj, _ = self.run_live(
            [sys.executable, self.standalone, "--database", "--meta", EXAMPLE, "--work", work],
            work, "replay", 135)
        self.assertEqual(obj["input"]["sample_rate"], 20_000_000)
        self.assertEqual(obj["input"]["center_hz"], 98_000_000)
        self.assertEqual(obj["input"]["original_sigmf_meta"], str(EXAMPLE))
        self.assertGreaterEqual(obj["last"]["cycle"], 2)
        with EXAMPLE.with_suffix(".sigmf-data").open("rb") as stream:
            self.assertEqual(hashlib.file_digest(stream, "sha256").hexdigest(),
                             obj["input"]["input_iq_sha256"])

    def test_grc_runs_without_pythonpath_or_companion_file(self):
        graph = self.dir/"fm_pipeline_full.grc"
        shutil.copy2(ROOT/"grc"/graph.name, graph)
        self.standalone.unlink()
        work = self.dir/"direct-run"
        self.env["FM_LAB_RUN"] = str(work)
        build = self.dir/"compiled"
        subprocess.run(["grcc", "-o", build, graph], cwd=self.dir, env=self.env, check=True)
        self.run_live([sys.executable, build/"fm_pipeline_full.py"], work, "synthetic", 60)

    def test_real_profile_can_be_selected_without_opening_device(self):
        work = self.dir/"rx"
        graph = self.dir/"fm_pipeline_full.grc"
        shutil.copy2(ROOT/"grc"/graph.name, graph)
        # Stand in for the editor. --edit must set up the requested profile but not open Soapy.
        editor = self.dir/"gnuradio-companion"
        editor.write_text('#!/bin/sh\nprintf "%s\\n%s\\n" "$FM_FULL_MODE" "$1"\n')
        editor.chmod(0o755)
        self.env["PATH"] = f'{self.dir}{os.pathsep}{self.env["PATH"]}'
        prep = subprocess.run([sys.executable, self.standalone, "--real", "--edit", "--work", work],
                              cwd=self.dir, env=self.env, capture_output=True, text=True, check=True)
        self.assertIn(f"real\n{graph}", prep.stdout)
        self.assertEqual(json.loads((work/"run.json").read_text())["sample_rate"], 8_000_000)
        self.assertFalse((work/"source.sigmf-data").exists())
        bad_flags = subprocess.run([sys.executable, self.standalone, "--real", "--synth"],
                                   cwd=self.dir, env=self.env, capture_output=True, text=True)
        self.assertEqual(bad_flags.returncode, 2)

    def test_zip_compilations(self):
        with zipfile.ZipFile(ROOT/"dist/compiled-python.zip") as z:
            self.assertIsNone(z.testzip())
            listings = z.namelist()
            for folder, sources in (("batch", (ROOT/"grc").glob("fm0*.grc")),
                                    ("live", (ROOT/"grc/live").glob("*.grc"))):
                programs = {f"{folder}/{path.stem}.py" for path in sources}
                self.assertEqual(len(programs), 7)
                self.assertTrue(programs.issubset(listings))
            self.assertIn("generated_final/fm_pipeline_full.py", listings)
            self.assertEqual(z.read("fm_pipeline.py"), (ROOT/"fm_pipeline.py").read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)

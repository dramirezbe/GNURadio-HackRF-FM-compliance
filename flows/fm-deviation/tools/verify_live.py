#!/usr/bin/env python3
"""Compile all live GRCs and exercise repeat, Qt, messages and archival offscreen."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from run_pipeline import ROOT
import fm_lab as lab


def wait_for_windows(args, base, work, minimum):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_CONFIG_HOME=str(base/"conf"),
               XDG_CACHE_HOME=str(base/"cache"), MPLCONFIGDIR=str(base/"matplotlib"))
    start = time.monotonic()
    log = base/(work.name+".log")
    with log.open("w") as f:
        proc = subprocess.Popen([sys.executable, str(ROOT/"tools/live.py"),
                                 "--work", str(work), *args],
                                env=env, stdout=f, stderr=f, cwd=ROOT)
        try:
            while time.monotonic()-start < 20 and proc.poll() is None:
                for report in (work/"live").glob("*/report.json"):
                    value = json.loads(report.read_text())
                    if value["windows"] >= minimum:
                        return report, value, time.monotonic()-start
                time.sleep(0.15)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    raise AssertionError(log.read_text())


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="fm-live-check-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def test_compile_seven(self):
        graphs = sorted((ROOT/"grc/live").glob("*.grc"))
        self.assertEqual(len(graphs), 7)
        env = dict(os.environ, FM_LAB_RUN=str(self.base/"missing"), PYTHONPATH=str(ROOT))
        subprocess.run(["grcc", "-o", str(self.base/"build"), *map(str, graphs)],
                       env=env, cwd=ROOT, check=True)

    def test_synthetic_repeat_events_and_evidence(self):
        path, report, elapsed = wait_for_windows(
            ["--source", "synthetic", "--demo-iq-image"], self.base, self.base/"synthetic", 166)
        print(f"Synthetic: {report['windows']} windows in {elapsed:.1f}s including setup, "
              f"{report['windows_per_s']:.1f} windows/s while running", flush=True)
        self.assertEqual(report["input"]["loop_frames"], 50)
        self.assertEqual(report["input"]["iq_image_real"], lab.DEMO_IMAGE.real)
        raised = [r for r in report["recent_transitions"] if r["action"] == "raise"]
        self.assertGreaterEqual(len(raised), 3)
        self.assertEqual(raised[1]["window"]-raised[0]["window"], 50)
        self.assertEqual(raised[2]["window"]-raised[1]["window"], 50)
        self.assertGreaterEqual(report["quality"]["loop_boundary"], 6)
        self.assertFalse(report["legal_eligible"])
        for event in report["retained_clips"]:
            data, meta = path.parent/event["iq"], path.parent/event["meta"]
            self.assertEqual(data.stat().st_size, 24_000*8)
            self.assertEqual(lab.digest(data), event["sha256"])
            self.assertEqual(lab.digest(meta), event["meta_sha256"])

    def test_format_of_public_20_msps_pair(self):
        fixture = self.base/"fixture"
        fixture.mkdir()
        cfg = dict(lab.DEFAULT, sample_rate=20_000_000, seconds=0.14)
        lab.make_synthetic(fixture, cfg)
        iq, meta = fixture/"source.sigmf-data", fixture/"source.sigmf-meta"
        raw = iq.read_bytes()
        size = 52_428_800
        chunks, tail = divmod(size, len(raw))
        with iq.open("wb") as f:
            for _ in range(chunks):
                f.write(raw)
            f.write(raw[:tail])
        metadata = json.loads(meta.read_text())
        metadata["global"].update({"core:datatype": "ci8_le",
            "core:sha512": lab.digest(iq, "sha512"), "hackrf:trace_length_bytes": size,
            "hackrf:trace_length_samples": size//2})
        lab.dump(meta, metadata)
        _, report, elapsed = wait_for_windows(
            ["--source", "dataset", "--meta", str(meta)], self.base, self.base/"replay", 135)
        print(f"Replay 20 MS/s: {report['windows']} windows in {elapsed:.1f}s including setup, "
              f"{report['windows_per_s']:.1f} windows/s while running", flush=True)
        self.assertEqual(report["input"]["loop_frames"], 65)
        self.assertEqual(report["input"]["omitted_samples"], 214_400)
        self.assertEqual(report["input"]["input_iq_sha256"], lab.digest(iq))
        self.assertEqual(report["input"]["original_sigmf_meta"], str(meta))
        self.assertGreaterEqual(report["last"]["cycle"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)

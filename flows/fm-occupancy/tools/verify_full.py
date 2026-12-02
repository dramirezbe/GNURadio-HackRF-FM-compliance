"""Verification of the complete chain, fm_occupancy_full.grc (tooling only, no flow logic).

Compiles the full graph and the six stage graphs with grcc into temporary folders, then:

- runs the full graph on the synthetic source (2 s) into W1, and the six stage graphs in order on the same
  synthetic signal (same profile) into W2, and compares the two results;
- does the same for the cached SigMF recording 01 (read only, copied into the run folder), D1 against D2;
- checks the refusals: bandwidth_hz 0 in run.json, conflicting source flags, a second run with a different
  configuration in the same --work, an existing report, and --autogain without hardware (argument errors only);
- measures the wall-time slope of the full graph on the paced (throttled) replay, asserted < 1.2 s per data-s,
  that is, the graph keeps up with the sample rate; the CPU slope and the CPU of a 10 s synthetic run are recorded
  only (the test-only generator is not real time). The live criterion, no overflow at 20 MS/s on the HackRF, is
  checked by hand (see the plan);
- checks the generated code (no foreign fm_ modules, no import from flows/fm-deviation) and that the occ_lib
  text is byte-identical in the full graph and in the stage graphs.

No SDR is opened: no run uses --real. Python: the .venv of ./setup_env.sh (uv run python), from the repository root:

    uv run python -m unittest -v flows/fm-occupancy/tools/verify_full.py
"""
import csv
import hashlib
import json
import math
import os
import re
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

import yaml

TOOLS = Path(__file__).resolve().parent
FLOW = TOOLS.parent
REPO = FLOW.parents[1]
GRC = FLOW / "grc"
FULL_GRC = GRC / "fm_occupancy_full.grc"
STAGE_GRCS = ["fm_occ01_acquisition", "fm_occ02_channelization", "fm_occ03_channel_signal",
              "fm_occ04_measurands", "fm_occ05_rule", "fm_occ06_report"]
OCC_LIB_GRAPHS = ["fm_occ03_channel_signal", "fm_occ04_measurands", "fm_occ05_rule", "fm_occ06_report"]
RECORDING = REPO / "flows/fm-deviation/runs/inputs/01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-meta"
RESULTS = []          # (check, measured, limit, PASS/FAIL)
REL_TOL = 1e-6
RESULT_FILES = ("measurands.ndjson", "decisions.ndjson", "report/report.json", "report/occupancy.csv",
                "report/SHA256SUMS", "acquisition.json", "channels.json", "truth.json", "run.json")


def record(check, measured, limit, ok):
    RESULTS.append((check, str(measured), str(limit), "PASS" if ok else "FAIL"))


def run(cmd, env=None, timeout=900, cwd=None):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout, env=env,
                          cwd=cwd)


def cpu_children():
    ru = resource.getrusage(resource.RUSAGE_CHILDREN)
    return ru.ru_utime + ru.ru_stime


def close(a, b, stats):
    """Recursive comparison: floats within REL_TOL (relative to max(1, |b|)); other values exactly.
    stats collects the largest absolute and relative differences. Returns (ok, path)."""
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a == b, ""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and (isinstance(a, float) or isinstance(b, float)):
        d = abs(float(a) - float(b))
        stats["abs"] = max(stats.get("abs", 0.0), d)
        stats["rel"] = max(stats.get("rel", 0.0), d / max(1.0, abs(float(b))))
        return d <= REL_TOL * max(1.0, abs(float(b))), ""
    if isinstance(a, dict):
        if set(a) != set(b):
            return False, "keys %s" % sorted(set(a) ^ set(b))
        for k in a:
            ok, p = close(a[k], b[k], stats)
            if not ok:
                return False, "/%s%s" % (k, p)
        return True, ""
    if isinstance(a, list):
        if len(a) != len(b):
            return False, "length %d != %d" % (len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            ok, p = close(x, y, stats)
            if not ok:
                return False, "[%d]%s" % (i, p)
        return True, ""
    return a == b, ""


def ndjson(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def compare_ndjson(a_path, b_path):
    a, b = ndjson(a_path), ndjson(b_path)
    stats = {}
    if len(a) != len(b):
        return False, len(a), len(b), stats, "record count"
    for i, (x, y) in enumerate(zip(a, b)):
        ok, p = close(x, y, stats)
        if not ok:
            return False, len(a), len(b), stats, "record %d%s" % (i, p)
    return True, len(a), len(b), stats, ""


def without_run_fields(report):
    doc = json.loads(json.dumps(report))
    for key in ("run_id", "prepared_utc"):
        doc["parameters"].pop(key, None)
    return doc


def sha_ok(folder):
    lines = (folder / "report" / "SHA256SUMS").read_text().splitlines()
    names = sorted(line.split("  ", 1)[1] for line in lines)
    listed = all(hashlib.sha256((folder / "report" / n).read_bytes()).hexdigest() == h
                 for h, n in (line.split("  ", 1) for line in lines))
    present = sorted(p.name for p in (folder / "report").iterdir() if p.name != "SHA256SUMS")
    return listed and names == present


def occ_lib_text(grc_path):
    doc = yaml.safe_load(grc_path.read_text(encoding="utf-8"))
    for block in doc["blocks"]:
        if block.get("id") == "epy_module" and block.get("name") == "occ_lib":
            return block["parameters"]["source_code"]
    raise KeyError(grc_path)


class Full(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fm_occ_full_verify_"))
        cls.env = dict(os.environ, QT_QPA_PLATFORM="offscreen", FM_OCC_ROOT=str(FLOW))
        cls.gen_full = cls.tmp / "gen_full"
        cls.gen_stage = cls.tmp / "gen_stage"
        cls.gen_full.mkdir()
        cls.gen_stage.mkdir()
        cls.compile_errors = []
        r = run(["grcc", "-o", cls.gen_full, FULL_GRC])
        if r.returncode:
            cls.compile_errors.append(r.stdout + r.stderr)
        for name in STAGE_GRCS:
            r = run(["grcc", "-o", cls.gen_stage, GRC / f"{name}.grc"])
            if r.returncode:
                cls.compile_errors.append(r.stdout + r.stderr)
        cls.full_py = cls.gen_full / "fm_occupancy_full.py"
        cls.W1 = cls.tmp / "W1"
        cls.W2 = cls.tmp / "W2"
        cls.D1 = cls.tmp / "D1"
        cls.D2 = cls.tmp / "D2"
        cls.outputs = {}
        if cls.compile_errors:
            return
        cls.outputs["full_synth"] = run([sys.executable, cls.full_py, "--synth", "--work", cls.W1,
                                         "--seconds", "2"], env=cls.env)
        cls.outputs["staged_synth"] = cls.run_stages(cls.W2, ["--synth", "--seconds", "2"])
        if RECORDING.is_file():
            cls.outputs["full_db"] = run([sys.executable, cls.full_py, "--database", "--meta", RECORDING,
                                          "--work", cls.D1], env=cls.env)
            cls.outputs["staged_db"] = cls.run_stages(cls.D2, ["--database", "--meta", RECORDING])

    @classmethod
    def tearDownClass(cls):
        print_table()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def run_stages(cls, work, source_args):
        """The six stage graphs in order on the same source and profile, all into one work folder."""
        r = run([sys.executable, cls.gen_stage / "fm_occ01_acquisition.py", *source_args, "--work", work],
                env=cls.env)
        if r.returncode:
            return r
        for name in STAGE_GRCS[1:]:
            r = run([sys.executable, cls.gen_stage / f"{name}.py", "--work", work], env=cls.env)
            if r.returncode:
                return r
        return r

    # --- compile and run -----------------------------------------------------------------
    def test_01_compiles(self):
        self.assertEqual(self.compile_errors, [], "grcc failed")
        record("grcc compiles fm_occupancy_full.grc", "ok", "no error", True)

    def test_02_full_run_synthetic(self):
        r = self.outputs["full_synth"]
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-1500:])
        expected = ["acquisition.json", "channels.json", "decisions.ndjson", "measurands.ndjson",
                    "report", "run.json", "truth.json"]
        missing = [n for n in expected if not (self.W1 / n).exists()]
        self.assertEqual(missing, [])
        self.assertEqual(sorted(p.name for p in (self.W1 / "report").iterdir()),
                         ["SHA256SUMS", "occupancy.csv", "report.json"])
        record("full graph, synthetic 2 s: exit status", r.returncode, 0, r.returncode == 0)

    def test_03_stages_run_synthetic(self):
        r = self.outputs["staged_synth"]
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-1500:])
        record("six stage graphs in order, same synthetic profile: exit status", r.returncode, 0, True)

    def test_04_measurands_equal(self):
        ok, n1, n2, stats, where = compare_ndjson(self.W1 / "measurands.ndjson", self.W2 / "measurands.ndjson")
        record("measurands.ndjson: windows (full / staged), max diff (abs, rel)",
               "%d / %d, %.1e, %.1e" % (n1, n2, stats.get("abs", 0), stats.get("rel", 0)),
               "equal, rel <= 1e-6", ok and n1 == 20)
        self.assertTrue(ok, where)
        self.assertEqual(n1, 20)

    def test_05_decisions_equal(self):
        ok, n1, n2, stats, where = compare_ndjson(self.W1 / "decisions.ndjson", self.W2 / "decisions.ndjson")
        ntr = sum(len(r["transitions"]) for r in ndjson(self.W1 / "decisions.ndjson"))
        record("decisions.ndjson: windows, transitions, record-by-record equal",
               "%d windows, %d transitions, %s" % (n1, ntr, "equal" if ok else where),
               "equal", ok)
        self.assertTrue(ok, where)

    def test_06_report_counts_and_fractions(self):
        ra = json.loads((self.W1 / "report/report.json").read_text())
        rb = json.loads((self.W2 / "report/report.json").read_text())
        counts_ok = (ra["windows"] == rb["windows"] == 20 and ra["window_first"] == rb["window_first"]
                     and ra["windows_floor_unreliable"] == rb["windows_floor_unreliable"]
                     and len(ra["transitions"]) == len(rb["transitions"]))
        fr_ok = all(a["occupancy_fraction"] == b["occupancy_fraction"] and a["occupied_windows"] ==
                    b["occupied_windows"] and a["raise_count"] == b["raise_count"] and
                    a["clear_count"] == b["clear_count"] for a, b in zip(ra["channels"], rb["channels"]))
        stats = {}
        whole_ok, where = close(without_run_fields(ra), without_run_fields(rb), stats)
        occupied = sum(1 for c in ra["channels"] if c["occupancy_fraction"] and c["occupancy_fraction"] > 0)
        record("report.json: windows, transitions, per-channel fractions equal (channels with occupancy %d)"
               % occupied, "%d windows, %d channels, %d transitions" % (ra["windows"], len(ra["channels"]),
                                                                         len(ra["transitions"])),
               "equal", counts_ok and fr_ok)
        record("report.json (all fields but run_id, prepared_utc): max rel diff",
               "%.1e" % stats.get("rel", 0.0), "<= 1e-6", whole_ok)
        self.assertTrue(counts_ok and fr_ok)
        self.assertTrue(whole_ok, where)

    def test_07_occupancy_csv_equal(self):
        def rows(p):
            return list(csv.reader(p.read_text().splitlines()))
        a, b = rows(self.W1 / "report/occupancy.csv"), rows(self.W2 / "report/occupancy.csv")
        ok = len(a) == len(b) and a[0] == b[0]
        worst = 0.0
        for ra, rb in zip(a[1:], b[1:]):
            for x, y in zip(ra, rb):
                try:
                    fx, fy = float(x), float(y)
                    worst = max(worst, abs(fx - fy) / max(1.0, abs(fy)))
                except ValueError:
                    ok = ok and x == y
        ok = ok and worst <= REL_TOL
        record("occupancy.csv: rows and columns equal, max rel diff", "%d rows, %.1e" % (len(a) - 1, worst),
               "<= 1e-6", ok)
        self.assertTrue(ok)

    def test_08_sha256sums_verify(self):
        ok_full, ok_staged = sha_ok(self.W1), sha_ok(self.W2)
        record("SHA256SUMS verify: full / staged", "%s / %s" % (ok_full, ok_staged), "True / True",
               ok_full and ok_staged)
        self.assertTrue(ok_full and ok_staged)

    def test_09_truth_and_channels_equal(self):
        truth_ok = (self.W1 / "truth.json").read_bytes() == (self.W2 / "truth.json").read_bytes()
        chan_ok = json.loads((self.W1 / "channels.json").read_text()) == json.loads(
            (self.W2 / "channels.json").read_text())
        record("truth.json byte-equal; channels.json equal", "%s; %s" % (truth_ok, chan_ok), "True; True",
               truth_ok and chan_ok)
        self.assertTrue(truth_ok and chan_ok)

    def test_10_acquisition_equal(self):
        a = json.loads((self.W1 / "acquisition.json").read_text())
        b = json.loads((self.W2 / "acquisition.json").read_text())
        stats = {}
        ok, where = close(a, b, stats)
        record("acquisition.json: DC, near-full-scale, clipping, power (max rel diff)",
               "%.1e (dc_i %.4f, nfs %s)" % (stats.get("rel", 0.0), a["dc_i"], a["near_full_scale_ratio"]),
               "<= 1e-6", ok)
        self.assertTrue(ok, where)

    def test_11_no_intermediate_files(self):
        left = [n for n in ("iq.c64", "psd.f32", "chan_power.f32") if (self.W1 / n).exists()]
        record("full run leaves iq.c64 / psd.f32 / chan_power.f32", "none" if not left else left, "none",
               not left)
        self.assertEqual(left, [])

    # --- replay of the cached recording (read only) -----------------------------------------
    def test_12_database_recording_equal(self):
        if not RECORDING.is_file():
            self.skipTest("cached recording not present")
        r = self.outputs["full_db"]
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-1500:])
        self.assertEqual(self.outputs["staged_db"].returncode, 0, self.outputs["staged_db"].stderr[-800:])
        ok_m, n1, n2, sm, wm = compare_ndjson(self.D1 / "measurands.ndjson", self.D2 / "measurands.ndjson")
        ok_d, _, _, sd, wd = compare_ndjson(self.D1 / "decisions.ndjson", self.D2 / "decisions.ndjson")
        ra = json.loads((self.D1 / "report/report.json").read_text())
        rb = json.loads((self.D2 / "report/report.json").read_text())
        stats = {}
        ok_r, wr = close(without_run_fields(ra), without_run_fields(rb), stats)
        acq_a = json.loads((self.D1 / "acquisition.json").read_text())
        acq_b = json.loads((self.D2 / "acquisition.json").read_text())
        ok_a, wa = close(acq_a, acq_b, {})
        ok = ok_m and ok_d and ok_r and ok_a and sha_ok(self.D1) and sha_ok(self.D2)
        record("cached recording 01 (--database --meta, read only): full vs staged, windows %d, samples %d"
               % (n1, acq_a["samples"]), "equal (rel %.1e)" % max(sm.get("rel", 0), sd.get("rel", 0),
                                                              stats.get("rel", 0)), "<= 1e-6", ok)
        self.assertTrue(ok, "%s %s %s %s" % (wm, wd, wr, wa))

    # --- refusals ------------------------------------------------------------------------------
    def test_13_refuse_bandwidth_zero(self):
        work = self.tmp / "bw0"
        work.mkdir()
        doc = json.loads((self.W1 / "run.json").read_text())
        doc["bandwidth_hz"] = 0
        (work / "run.json").write_text(json.dumps(doc))
        r = run([sys.executable, self.full_py, "--synth", "--work", work, "--seconds", "2"], env=self.env)
        ok = r.returncode != 0 and "bandwidth_hz" in r.stdout + r.stderr
        record("run.json with bandwidth_hz 0 is refused", "exit %d" % r.returncode, "refused", ok)
        self.assertTrue(ok, r.stderr)

    def test_14_refuse_conflicting_flags(self):
        r = run([sys.executable, self.full_py, "--real", "--synth", "--work", self.tmp / "conf"], env=self.env)
        r2 = run([sys.executable, self.full_py, "--synth", "--database", "--work", self.tmp / "conf"],
                 env=self.env)
        ok = r.returncode == 2 and r2.returncode == 2 and not (self.tmp / "conf").exists()
        record("--real with --synth (and --synth with --database) refused", "exit %d, %d" % (r.returncode,
               r2.returncode), "exit 2", ok)
        self.assertTrue(ok, r.stderr)

    def test_15_refuse_different_configuration(self):
        r = run([sys.executable, self.full_py, "--synth", "--work", self.W1, "--seconds", "2",
                 "--center", "98100000"], env=self.env)
        ok = r.returncode != 0 and "different configuration" in r.stdout + r.stderr
        record("second run with another centre in the same --work refused", "exit %d" % r.returncode,
               "refused", ok)
        self.assertTrue(ok, r.stderr)

    def test_16_refuse_overwriting_report(self):
        before = (self.W1 / "report/SHA256SUMS").read_bytes()
        r = run([sys.executable, self.full_py, "--synth", "--work", self.W1, "--seconds", "2"], env=self.env)
        after = (self.W1 / "report/SHA256SUMS").read_bytes()
        ok = r.returncode != 0 and "never overwritten" in r.stdout + r.stderr and before == after
        record("run into a work folder that holds a report refused, report untouched",
               "exit %d, unchanged %s" % (r.returncode, before == after), "refused", ok)
        self.assertTrue(ok, r.stderr)

    def test_17_autogain_argument_refusals(self):
        """Argument errors only: no run reaches the hardware."""
        r = run([sys.executable, self.full_py, "--synth", "--autogain", "--work", self.tmp / "ag"], env=self.env)
        r2 = run([sys.executable, self.full_py, "--real", "--autogain", "--lna", "16",
                  "--work", self.tmp / "ag"], env=self.env)
        ok = r.returncode == 2 and r2.returncode == 2
        record("--autogain with --synth, or with --lna: argument error (no hardware)",
               "exit %d, %d" % (r.returncode, r2.returncode), "exit 2", ok)
        self.assertTrue(ok)

    def test_18_autogain_ladder_with_fake_capture(self):
        """The gain selection of the copied stage 01 code, with a fake capture (no hardware)."""
        sys.path.insert(0, str(self.gen_full))
        try:
            import importlib
            cli = importlib.import_module("fm_occupancy_full_cli")
            chosen, ladder = cli.select_gain(lambda lna, vga, n: __import__("numpy").full(n, 0.1 + 0j),
                                             1e-5, 20e6, points=[(0, 16), (8, 16)], seconds=0.001)
            ok = chosen is not None and chosen[0] + chosen[1] == 24
        finally:
            sys.path.remove(str(self.gen_full))
        record("autogain ladder (copied code, fake capture): highest passing gain", "total 24 (2 rungs)",
               "24", ok)
        self.assertTrue(ok)

    def test_18b_amp_option(self):
        """--amp: argument error off --real; amp_db 14/0 in the profile; validate refuses other values."""
        r = run([sys.executable, self.full_py, "--synth", "--amp", "--work", self.tmp / "amp"], env=self.env)
        sys.path.insert(0, str(self.gen_full))
        try:
            import importlib
            cli = importlib.import_module("fm_occupancy_full_cli")
            base = ["--real", "--lna", "24", "--vga", "8", "--seconds", "1"]
            on, _ = cli.build(cli.parse(base + ["--amp"]))
            off, _ = cli.build(cli.parse(base))
            synth, _ = cli.build(cli.parse(["--synth"]))
            bad = dict(on, amp_db=7)
            try:
                cli.validate(bad)
                refused = False
            except SystemExit:
                refused = True
        finally:
            sys.path.remove(str(self.gen_full))
        ok = (r.returncode == 2 and "--amp" in r.stderr and on["amp_db"] == 14 and off["amp_db"] == 0
              and synth["amp_db"] is None and refused)
        record("--amp: refused with --synth; amp_db 14 / 0 / null (synth); amp_db 7 refused",
               "exit %d; %r / %r / %r; refused %s" % (r.returncode, on["amp_db"], off["amp_db"],
                                                      synth["amp_db"], refused), "2; 14 / 0 / None; True", ok)
        self.assertTrue(ok, r.stderr)

    # --- generated code and copies -------------------------------------------------------------
    def test_19_generated_imports(self):
        allowed = re.compile(r"^fm_occupancy_full_(acq|channel_power|cli|measurands|meter|meter_tail|occ_lib|report|"
                             r"rule|selected_source)$")
        bad = []
        for py in sorted(self.gen_full.glob("*.py")):
            for line in py.read_text().splitlines():
                m = re.match(r"\s*(?:import|from)\s+([A-Za-z_][\w.]*)", line)
                if not m:
                    continue
                mod = m.group(1)
                if (mod.startswith("fm_") or mod.startswith("fm-")) and not allowed.match(mod):
                    bad.append("%s: %s" % (py.name, line.strip()))
                if "fm-deviation" in line or "fm_deviation" in line or re.search(
                        r"\bfm_(lab|blocks|live|pipeline|unified)\b", line):
                    bad.append("%s: %s" % (py.name, line.strip()))
        record("generated imports: only fm_occupancy_full modules; no fm-deviation", "%d problems" % len(bad),
               "0", not bad)
        self.assertEqual(bad, [])

    def test_20_no_flow_import_in_grc(self):
        doc = yaml.safe_load(FULL_GRC.read_text(encoding="utf-8"))
        bad = []
        for block in doc["blocks"]:
            text = str(block.get("parameters", {}).get("source_code", "")) + str(block.get("parameters", {}).get(
                "_source_code", ""))
            for line in text.splitlines():
                if re.match(r"\s*(import|from)\s", line) and ("deviation" in line or re.search(
                        r"\bfm_(lab|blocks|live|pipeline|unified)\b", line)):
                    bad.append(line.strip())
        record("embedded code of the .grc: no import from fm-deviation", "%d problems" % len(bad), "0", not bad)
        self.assertEqual(bad, [])

    def test_21_occ_lib_identical(self):
        texts = {name: occ_lib_text(GRC / f"{name}.grc") for name in OCC_LIB_GRAPHS}
        texts["fm_occupancy_full"] = occ_lib_text(FULL_GRC)
        ref = texts[OCC_LIB_GRAPHS[0]]
        same = all(t == ref for t in texts.values())
        generated = (self.gen_full / "fm_occupancy_full_occ_lib.py").read_text(encoding="utf-8") == ref
        record("occ_lib text byte-identical: full graph and stages 03 to 06", "%d copies, %d bytes" % (
            len(texts), len(ref.encode("utf-8"))), "identical", same and generated)
        self.assertTrue(same and generated)

    # --- CPU: slope on replay (short data) and a 10 s synthetic run ----------------------------
    def _replay_meta(self, copies, folder):
        """A recording made of `copies` repetitions of the cached recording 01, in a temporary folder
        (its metadata is the recording's, with the trace length changed). The original is only read."""
        folder.mkdir()
        meta = json.loads(RECORDING.read_text())
        data = folder / "rep.sigmf-data"
        with open(data, "wb") as out:
            for _ in range(copies):
                with open(RECORDING.with_suffix(".sigmf-data"), "rb") as src:
                    shutil.copyfileobj(src, out)
        meta["global"]["hackrf:trace_length_samples"] = copies * 26214400
        meta["global"]["hackrf:trace_length_bytes"] = copies * 52428800
        (folder / "rep.sigmf-meta").write_text(json.dumps(meta))
        return folder / "rep.sigmf-meta"

    def _cpu_of(self, args, work):
        cpu0 = cpu_children()
        t0 = time.time()
        r = run([sys.executable, self.full_py, *args, "--work", work], env=self.env, timeout=900)
        return r, cpu_children() - cpu0, time.time() - t0

    def test_22_replay_cpu_slope(self):
        """Slope between two replay lengths, start-up cancels: (T(T2) - T(T1)) / (T2 - T1).

        The asserted criterion is wall time: the graph runs one thread per block, so a single saturated block
        limits the wall time, while CPU time adds up over the threads. The replay is paced by a Throttle at the
        sample rate, so the slope cannot go below 1.0; a slope under 1.2 means the graph keeps up. The CPU slope
        is recorded for information only."""
        if not RECORDING.is_file():
            self.skipTest("cached recording not present")
        meta2 = self._replay_meta(2, self.tmp / "rep2")
        work1, work2 = self.tmp / "R1", self.tmp / "R2"
        r1, c1, w1 = self._cpu_of(["--database", "--meta", RECORDING], work1)
        shutil.rmtree(work1, ignore_errors=True)
        r2, c2, w2 = self._cpu_of(["--database", "--meta", meta2], work2)
        shutil.rmtree(work2, ignore_errors=True)
        t1, t2 = 26214400 / 20e6, 2 * 26214400 / 20e6
        wall_slope = (w2 - w1) / (t2 - t1)
        cpu_slope = (c2 - c1) / (t2 - t1)
        ok = r1.returncode == 0 and r2.returncode == 0
        record("wall slope, replay 20 MS/s, full graph: (wall(%.2f s) - wall(%.2f s)) / data difference" % (t2, t1),
               "%.2f s per data-s (wall %.1f / %.1f s)" % (wall_slope, w1, w2), "< 1.2 (paced)", ok and wall_slope < 1.2)
        record("CPU slope, replay 20 MS/s, full graph (information only, not asserted)",
               "%.2f CPU-s per data-s (cpu %.1f / %.1f s)" % (cpu_slope, c1, c2), "recorded", ok)
        self.assertEqual((r1.returncode, r2.returncode), (0, 0), (r1.stderr + r2.stderr)[-1200:])
        self.assertLess(wall_slope, 1.2, "replay wall slope %.2f s per data-s" % wall_slope)

    def test_23_cpu_ratio_10s_synthetic(self):
        """Test-only source: the synthetic generator (three Gaussian noise sources, six tones, filters) is not
        real time, so the ratio is recorded but not asserted. Only completion and the absence of intermediate
        files are checked."""
        work = self.tmp / "W10"
        r, cpu, wall = self._cpu_of(["--synth", "--seconds", "10"], work)
        leftovers = [n for n in ("iq.c64", "psd.f32", "chan_power.f32") if (work / n).exists()]
        ratio = cpu / 10.0
        ok = r.returncode == 0 and not leftovers
        record("CPU / data duration, 10 s synthetic, full graph (user+sys): recorded, not asserted",
               "%.2f (cpu %.1f s, wall %.1f s)" % (ratio, cpu, wall), "completes (test-only)", ok)
        record("10 s synthetic run: intermediate files left", "none" if not leftovers else leftovers, "none",
               not leftovers)
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-1200:])
        self.assertEqual(leftovers, [])


def print_table():
    print("\n%-84s %-44s %-22s %s" % ("check", "measured", "limit", "result"))
    for check, measured, limit, status in RESULTS:
        print("%-84s %-44s %-22s %s" % (check, measured, limit, status))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Full)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)

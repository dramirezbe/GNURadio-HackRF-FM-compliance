#!/usr/bin/env python3
"""After building, run from flows/fm-full: uv run python tools/verify_measurement_margin.py."""
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

import pmt


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generated"))


def verify_boundaries():
    from fm_psd_analysis import FS, HALF, N, blk
    from fm_records_join import _deviation

    window = dict(startup=False, phase_near_wrap=False, nonfinite=False, p99_hz=50_000, peak_hz=51_000, offset_hz=0)
    for gate in (10.0, 20.0):
        for margin in (9.99, 10.0, 15.0, 19.99, 20.0):
            analysis = blk(measurement_min_margin_db=gate)
            channel = HALF + 20
            indices = analysis.geo["obw_bins"][channel]
            mid = int(indices[len(indices) // 2])
            analysis.bl_p[[mid - 20, mid + 20]] = 1.0
            analysis.bl_n = analysis.bl_det[channel] = analysis.bl_floor_n[channel] = 1
            analysis.bl_floor_lin[channel] = 1
            analysis.bl_c[channel] = 10 ** (margin / 10)
            analysis._emit_block()
            output = pmt.to_python(analysis.last_block)
            actual = _deviation([window], margin, gate)
            if margin >= gate:
                assert output["obw_status"][channel] == "ok", (gate, margin, output["margin_db"][channel])
                assert math.isclose(output["obw_khz"][channel], 40 * FS / N / 1000)
                assert actual["dev_status"] == "ok" and actual["dev_p99_hz"] == 50_000
            else:
                assert output["obw_status"][channel] == "invalid_low_margin"
                assert math.isnan(output["obw_khz"][channel])
                assert actual["dev_reason"] == "low_margin" and actual["dev_p99_hz"] is None
        assert _deviation([dict(window, startup=True)], gate, gate)["dev_reason"] == "no_valid_windows"
        assert _deviation([window], None, gate)["dev_reason"] == "low_margin"
    print("PASS  measurement boundaries, known OBW and deviation aggregation, and invalid windows")


def paired_synthetic():
    with tempfile.TemporaryDirectory(prefix="fm-full-margin-") as tmp:
        observed = []
        for gate in (20, 10):
            work = Path(tmp) / str(gate)
            cmd = [sys.executable, "tools/run_full.py", "--synth", "--seconds", "1.25", "--freq", "101.7",
                   "--work", str(work)]
            if gate == 10:
                cmd.extend(("--measurement-min-margin-db", "10"))
            subprocess.run(cmd, cwd=ROOT, check=True, timeout=60)
            summary = json.loads((work / "summary.json").read_text())
            assert summary["measurement_min_margin_db"] == gate
            rows = [json.loads(line) for line in (work / "records.ndjson").read_text().splitlines()]
            assert all(row["measurement_min_margin_db"] == gate for row in rows)
            truth = json.loads((work / "synth_truth.json").read_text())
            deviation = next(station["deviation_hz"] for station in truth["stations"] if station["freq_mhz"] == 101.7)
            observed.append({(row["block_index"], row["freq_mhz"]): row for row in rows})

    default, trial = observed
    assert default.keys() == trial.keys()
    for key in default:
        for field in ("detection_fraction", "channel_power_dbfs", "margin_db", "threshold_db"):
            assert default[key][field] == trial[key][field], (key, field, default[key][field], trial[key][field])
    before, after = default[(0, 101.7)], trial[(0, 101.7)]
    assert 10 < before["margin_db"] < 20
    assert (before["obw_status"], before["dev_reason"]) == ("invalid_low_margin", "low_margin")
    assert (after["obw_status"], after["dev_status"]) == ("ok", "ok")
    print(f"PASS  same detection, power and margin at both gates. At 101.7 MHz, margin {after['margin_db']:.2f} dB, "
          f"OBW {after['obw_khz']:.2f} kHz, deviation P99 {after['dev_p99_hz']:.0f} Hz "
          f"vs {deviation:.0f} Hz truth")


if __name__ == "__main__":
    verify_boundaries()
    paired_synthetic()

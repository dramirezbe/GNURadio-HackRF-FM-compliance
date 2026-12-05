#!/usr/bin/env python3
"""Verify the full source → PSD/demod → records path with synthetic IQ only.

From flows/fm-full/: uv run python tools/verify_full.py [--skip-build]
The verifier uses the same hierarchical blocks as the operator graph, headless
and without an audio device. Each invocation leaves its outputs under runs/.
"""

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FS = 20_000_000
CENTRE = 97_700_000
FFT_SIZE = 8192
WINDOW_SAMPLES = FFT_SIZE * 244
WINDOWS_PER_BLOCK = 100
BLOCK_SAMPLES = WINDOWS_PER_BLOCK * WINDOW_SAMPLES
WINDOW_S = WINDOW_SAMPLES / FS
BLOCK_S = BLOCK_SAMPLES / FS
DEMOD_WINDOW_SAMPLES = FS // 50  # 20 ms in source samples
DEMOD_DISCARD_SAMPLES = FS // 20  # 50 ms in source samples
EXPECTED_STATIONS = {91.7, 95.7, 99.7, 101.2, 101.7, 103.7, 105.7}
MARKS = {
    "schema_version": 1,
    "units": "dBFS",
    "calibration": "none",
    "screening_only": True,
    "mark": "FOR SCREENING ONLY",
    "source": "synth",
}
LICENSE_KEYS = (
    "call_sign", "station_class", "power_kw", "status", "licensed_in", "licensed_dane", "ane_id",
)
DEV_NUMBERS = ("dev_p99_hz", "dev_peak_hz", "dev_offset_hz")
DEV_SUMMARY_NUMBERS = ("dev_range_lo_hz", "dev_range_hi_hz", "dev_over_75khz_pct")
DEV_COUNTS = ("dev_valid_windows", "dev_total_windows")


@dataclass(frozen=True)
class Scenario:
    name: str
    seconds: float
    freq_mhz: float | None = None
    expected_status: str = "not_measured"
    expected_reason: str | None = None
    deviation_hz: int | None = None
    strong_fixture: bool = False


SCENARIOS = (
    Scenario("75khz-full-and-partial", 11.3, 91.7, "ok", deviation_hz=75_000),
    Scenario("50khz", 1.25, 95.7, "ok", deviation_hz=50_000, strong_fixture=True),
    Scenario("low-margin", 1.25, 103.7, "invalid", "low_margin"),
    Scenario("startup-only", 0.105, 91.7, "invalid", "no_valid_windows"),
    Scenario("demod-off", 1.25),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def no_nonfinite(token):
    raise ValueError(f"invalid JSON number {token}")


def decode(text):
    return json.loads(text, parse_constant=no_nonfinite)


def read_json(path):
    return decode(path.read_text(encoding="utf-8"))


def utc(text):
    timestamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    require(timestamp.utcoffset() == timedelta(0), f"timestamp is not UTC: {text!r}")
    return timestamp


def check_marks(obj, label):
    for key, value in MARKS.items():
        require(type(obj[key]) is type(value) and obj[key] == value, f"{label}: wrong {key}: {obj[key]!r}")


def check_summary(work, scenario, summary, block_windows):
    check_marks(summary, "summary")
    require(re.fullmatch(r"[0-9]{8}_[0-9]{6}_synth", summary["run_id"]), "invalid synth run ID")
    started = utc(summary["started_utc"])
    require(utc(summary["ended_utc"]) >= started, "summary ends before it starts")
    for key, expected in (
        ("centre_hz", CENTRE), ("sample_rate_hz", FS), ("baseband_filter_hz", FS),
        ("fft_size", FFT_SIZE), ("block_windows", WINDOWS_PER_BLOCK), ("overflows", 0),
    ):
        require(type(summary[key]) is int and summary[key] == expected, f"summary: wrong {key}")
    for key, expected in (("window_s_actual", WINDOW_S), ("block_s", BLOCK_S)):
        require(finite(summary[key]) and math.isclose(summary[key], expected, abs_tol=1e-10),
                f"summary: wrong {key}")
    require(summary["gains"] is None, "synthetic runs must not carry HackRF gains")
    require(summary["warnings"] == [], f"unexpected synth warnings: {summary['warnings']}")
    require(finite(summary["clip_pct"]) and summary["clip_pct"] == 0, "unexpected synth clipping")
    require(finite(summary["peak_dbfs"]) and summary["peak_dbfs"] >= -20, "unexpected weak peak")
    for key in ("dc_i", "dc_q", "global_floor_dbfs_median"):
        require(finite(summary[key]), f"summary: non-finite {key}")

    run = summary["run"]
    for key, expected in (
        ("windows", sum(block_windows)), ("blocks", len(block_windows)),
        ("partial_block_windows", sum(block_windows) % WINDOWS_PER_BLOCK),
    ):
        require(type(run[key]) is int and run[key] == expected,
                f"summary: expected {key}={expected}, got {run[key]!r}")
    require(finite(run["seconds_requested"]) and run["seconds_requested"] == scenario.seconds,
            "summary: wrong requested duration")
    require(finite(run["seconds_actual"])
            and math.isclose(run["seconds_actual"], scenario.seconds, rel_tol=0, abs_tol=1 / FS),
            f"summary: wrong sample-based duration {run['seconds_actual']!r}")

    files = summary["files"]
    require(isinstance(files, list) and all(isinstance(name, str) for name in files), "invalid files list")
    require({"records.ndjson", "summary.json", "synth_truth.json"} <= set(files), "incomplete files list")
    require(all((work / name).is_file() for name in files), "summary refers to missing files")
    truth_path = Path(summary["source_detail"]["synth_truth"])
    expected_path = work / "synth_truth.json"
    require(expected_path in {(work / truth_path).resolve(), (ROOT / truth_path).resolve()},
            "synthetic provenance points to the wrong truth file")
    return started, read_json(expected_path)


def expected_power(station, truth):
    """Linear sum of station power and added floor, including white int8 quantisation noise."""
    gain = truth["synth_gain_db"]
    offset_hz = round(station["freq_mhz"] * 1e6) - truth["centre_hz"]
    ripple = truth["ripple_db"] * math.sin(math.tau * offset_hz / truth["ripple_period_hz"])
    noise = 10 ** ((truth["floor_dbfs_per_200khz"] + ripple + gain) / 10)
    quantisation = 2 * (1 / 128) ** 2 / 12 * (200_000 / truth["sample_rate_hz"])
    carrier = 10 ** ((station["level_dbfs"] + gain) / 10)
    return 10 * math.log10(carrier + noise + quantisation)


def check_record(row, label, summary, started, windows, licenses, stations, powers, scenario):
    check_marks(row, label)
    index, freq = row["block_index"], row["freq_mhz"]
    require(row["run_id"] == summary["run_id"], f"{label}: mismatched run ID")
    require(type(row["windows"]) is int and row["windows"] == windows, f"{label}: wrong window count")
    require(finite(row["block_start_s"]) and math.isclose(row["block_start_s"], index * BLOCK_S, abs_tol=1e-8),
            f"{label}: wrong sample-based block start")
    require(abs((utc(row["block_start_utc"]) - started).total_seconds() - index * BLOCK_S) <= 1e-6,
            f"{label}: wrong UTC block start")

    expected_license = licenses.get(freq)
    local_matches = row["ane_local_matches"]
    if expected_license is not None:
        require(row["ane_match"] == "local" and isinstance(local_matches, list)
                and any(match["call_sign"] == expected_license["call_sign"]
                        and match["status"] == expected_license["status"] for match in local_matches),
                f"{label}: missing local catalog match")
    else:
        # No baseline scenario contains two complete blocks. Synthetic signals off the local list
        # must not be confirmed by national lookup on the first (or only partial) block.
        require(row["ane_match"] == "pending" and local_matches == [],
                f"{label}: unexpected catalog state before persistence")
    require(row["ane_candidate_count"] is None, f"{label}: premature national candidate count")
    require(row["licensed"] is (expected_license is not None) and row["license"] == expected_license,
            f"{label}: wrong license join")
    require(row["edge"] is (abs(round(freq * 1e6) - CENTRE) > 8_000_000), f"{label}: wrong edge flag")
    fraction, margin = row["detection_fraction"], row["margin_db"]
    require(finite(fraction) and 0 <= fraction <= 1, f"{label}: invalid detection fraction")
    require(math.isclose(fraction * windows, round(fraction * windows), abs_tol=1e-5),
            f"{label}: detection fraction is not a count divided by windows")
    if freq in stations:
        require(fraction >= 0.95 and not row["edge"], f"{label}: missed synthetic station ({fraction:.3f})")
    else:
        require(fraction == 0, f"{label}: unexpected detection")

    power, floor, threshold = (row[key] for key in ("channel_power_dbfs", "local_floor_dbfs", "threshold_db"))
    require(all(finite(x) for x in (power, floor, threshold, margin)), f"{label}: missing or nonfinite PSD values")
    require(threshold >= 3 and math.isclose(margin, power - floor, abs_tol=1e-4),
            f"{label}: inconsistent local floor, threshold or margin")
    if freq in powers:
        require(abs(power - powers[freq]) <= 0.5,
                f"{label}: power {power:.2f} dBFS vs. truth {powers[freq]:.2f} dBFS (±0.5 dB)")

    obw_status = "not_measured" if fraction < 0.5 else ("invalid_low_margin" if margin < 20 else "ok")
    require(row["obw_status"] == obw_status, f"{label}: expected OBW {obw_status}, got {row['obw_status']}")
    if freq in (91.7, 95.7):
        require(obw_status == "ok", f"{label}: strong signal must clear the OBW gate")
    obw = row["obw_khz"]
    if obw_status == "ok":
        require(finite(obw) and 100 <= obw <= 200, f"{label}: unexpected synthetic OBW {obw!r} kHz")
        bins = obw / (FS / FFT_SIZE / 1000)
        require(math.isclose(bins, round(bins), abs_tol=1e-4), f"{label}: OBW not on the FFT grid")
    else:
        require(obw is None, f"{label}: invalid/unmeasured OBW must be null")

    check_deviation(row, label, scenario if freq == scenario.freq_mhz else None)
    require(row["quality_flags"] == [], f"{label}: unexpected quality flags {row['quality_flags']!r}")
    require(type(row["overflows"]) is int and row["overflows"] == 0, f"{label}: wrong overflow count")
    require(finite(row["clip_pct"]) and row["clip_pct"] == 0, f"{label}: unexpected clipping")
    require(finite(row["dc_i"]) and finite(row["dc_q"]), f"{label}: missing DC estimates")
    require(all(row[key] is None for key in ("amp_db", "lna_db", "vga_db")),
            f"{label}: synthetic record carries HackRF gains")


def check_deviation(row, label, scenario):
    status = scenario.expected_status if scenario else "not_measured"
    reason = scenario.expected_reason if scenario else None
    require((row["dev_status"], row["dev_reason"]) == (status, reason),
            f"{label}: expected deviation {(status, reason)}, got {(row['dev_status'], row['dev_reason'])}")
    session = row["dev_session"]
    require((session is None if status == "not_measured" else type(session) is int and session >= 0),
            f"{label}: unexpected demod session {session!r}")
    if status != "ok":
        require(all(row[key] is None for key in (*DEV_NUMBERS, *DEV_SUMMARY_NUMBERS, *DEV_COUNTS)),
                f"{label}: invalid/unmeasured deviation fields must be null")
        if reason == "low_margin":
            require(row["margin_db"] < 20, f"{label}: low-margin gate applied above 20 dB")
        if reason == "no_valid_windows":
            require(row["margin_db"] >= 20, f"{label}: low-margin gate should precede startup gate")
        return

    require(row["margin_db"] >= 20, f"{label}: deviation accepted below the 20 dB gate")
    p99, peak, offset = (row[key] for key in DEV_NUMBERS)
    require(all(finite(x) for x in (p99, peak, offset)), f"{label}: missing or nonfinite deviation values")
    lo, hi, over = (row[key] for key in DEV_SUMMARY_NUMBERS)
    require(all(finite(x) for x in (lo, hi, over)) and lo < 0 < hi and 0 <= over <= 100,
            f"{label}: invalid signed range or exceedance {lo!r} {hi!r} {over!r}")
    require(abs(p99 - scenario.deviation_hz) <= 3000,
            f"{label}: deviation p99 {p99:.0f} Hz vs. truth {scenario.deviation_hz} Hz (±3 kHz)")
    require(peak >= p99 > 0 and abs(offset) <= 200, f"{label}: inconsistent peak or carrier offset {offset:.0f} Hz")
    valid, total = (row[key] for key in DEV_COUNTS)
    require(type(valid) is int and type(total) is int and total >= valid > 0,
            f"{label}: invalid demod counts {valid!r}/{total!r}")
    index = row["block_index"]
    first_sample = index * BLOCK_SAMPLES
    last_sample = min((index + 1) * BLOCK_SAMPLES - 1, round(scenario.seconds * FS))
    before_block = max(0, (first_sample - 1 - DEMOD_DISCARD_SAMPLES) // DEMOD_WINDOW_SAMPLES)
    at_end = (last_sample - DEMOD_DISCARD_SAMPLES) // DEMOD_WINDOW_SAMPLES
    # The decimating filter can leave a final demod window incomplete at EOF.
    expected_total = at_end - before_block
    require(abs(total - expected_total) <= 1,
            f"{label}: expected about {expected_total} demod windows from sample time, got {total}")
    if index == 0:
        require(total - valid == 2, f"{label}: first two demod windows were not removed as startup")
    else:
        require(total == valid, f"{label}: unexpected invalid demod windows after startup")


def verify_outputs(work, scenario, licenses):
    window_count = round(scenario.seconds * FS) // WINDOW_SAMPLES
    full, partial = divmod(window_count, WINDOWS_PER_BLOCK)
    block_windows = [WINDOWS_PER_BLOCK] * full + ([partial] if partial else [])
    summary = read_json(work / "summary.json")
    started, truth = check_summary(work, scenario, summary, block_windows)
    require(truth["centre_hz"] == CENTRE and truth["sample_rate_hz"] == FS and truth["synth_gain_db"] == 0,
            "wrong synthetic truth provenance")
    stations = {station["freq_mhz"]: station for station in truth["stations"]}
    require(set(stations) == EXPECTED_STATIONS and len(truth["stations"]) == len(stations),
            "wrong synthetic station set")
    if scenario.deviation_hz is not None:
        require(stations[scenario.freq_mhz]["deviation_hz"] == scenario.deviation_hz,
                "wrong reference deviation in synthetic truth")
    powers = {freq: expected_power(station, truth) for freq, station in stations.items()}
    seen = [set() for _ in block_windows]
    expected_rows = stations.keys() | licenses.keys()
    with (work / "records.ndjson").open(encoding="utf-8") as rows:
        for line in rows:
            row = decode(line)
            index, freq = row["block_index"], row["freq_mhz"]
            require(type(index) is int and 0 <= index < len(block_windows), f"unexpected block index {index!r}")
            require(type(freq) is float and freq == round(freq, 1), f"invalid record frequency {freq!r}")
            label = f"block {index}, {freq:.1f} MHz"
            require(freq in expected_rows, f"{label}: stray position (including edge/adjacent channels)")
            require(freq not in seen[index], f"{label}: duplicate record")
            seen[index].add(freq)
            check_record(row, label, summary, started, block_windows[index], licenses, stations, powers, scenario)
    for index, frequencies in enumerate(seen):
        require(frequencies == expected_rows, f"block {index}: missing records for {sorted(expected_rows - frequencies)}")
    return f"PSD windows per block {block_windows}, {sum(map(len, seen))} unique records"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-build", action="store_true", help="use already generated hierarchical blocks")
    args = parser.parse_args()
    if not args.skip_build:
        result = subprocess.run([sys.executable, "tools/build.py", "--only", "fm_full"], cwd=ROOT)
        if result.returncode:
            return result.returncode

    licenses = {
        station["freq_mhz"]: {key: station[key] for key in LICENSE_KEYS}
        for station in read_json(ROOT / "manizales_stations.json")["stations"]
    }
    base = ROOT / "runs" / "verify_full"
    base.mkdir(parents=True, exist_ok=True)
    run_root = Path(tempfile.mkdtemp(prefix="run-", dir=base))
    failures = 0
    for scenario in SCENARIOS:
        work = run_root / scenario.name
        cmd = [sys.executable, "tools/run_full.py", "--synth", "--work", str(work), "--seconds", str(scenario.seconds)]
        if scenario.freq_mhz is not None:
            cmd.extend(("--freq", str(scenario.freq_mhz)))
        if scenario.strong_fixture:
            cmd.append("--synth-strong-demod")
        try:
            subprocess.run(cmd, cwd=ROOT, check=True, timeout=180)
            detail = verify_outputs(work, scenario, licenses)
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            print(f"FAIL  {scenario.name}  {exc}", file=sys.stderr, flush=True)
            failures += 1
        else:
            print(f"PASS  {scenario.name}  {detail}", flush=True)
    print(f"{len(SCENARIOS) - failures}/{len(SCENARIOS)} checks passed. Outputs in {run_root}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

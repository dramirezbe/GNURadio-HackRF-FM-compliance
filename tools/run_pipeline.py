#!/usr/bin/env python3
"""Prepare a run, compile/run one stage, or run the chain headlessly."""
import argparse
from datetime import datetime, timezone
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import fm_lab as lab

GRAPHS = (
    "fm01_acquire_sigmf", "fm02_channelization_tracking",
    "fm03_per_channel_demodulation", "fm04_compliance_measurands",
    "fm05_rule_evaluation_alerting", "fm06_reporting_evidence",
)
HACKRF_GRAPH = "fm01b_acquire_hackrf"
OUTPUTS = (
    ("wide.c64", "wide_power.f32", "acquisition.json"),
    ("channel.c64", "adjacent.c64", "tracking.ndjson"),
    ("mpx.f32", "channel_power.f32", "audio_50k.f32", "rds_band.f32"),
    ("measurands.ndjson",), ("decisions.ndjson",), ("archive",),
)


def prepare(args):
    if args.demo_iq_image and args.source != "synthetic":
        raise ValueError("--demo-iq-image only applies to the synthetic generator.")
    coeff = lab.iq_coeff(args.iq_image if args.iq_image is not None else
                         lab.DEMO_IMAGE if args.demo_iq_image else 0j)
    cfg = dict(lab.DEFAULT, source=args.source, track=not args.no_track,
               center_hz=args.center, station_hz=args.station,
               adjacent_hz=args.adjacent or args.station+200_000,
               remove_dc=not args.no_dc, iq_image_real=coeff.real, iq_image_imag=coeff.imag,
               demo_iq_image=args.demo_iq_image)
    pair = None
    if args.source == "replay":
        if not args.meta or args.meta.suffix != ".sigmf-meta":
            raise ValueError("For replay, pass --meta /path/to/capture.sigmf-meta.")
        data = args.meta.with_suffix(".sigmf-data")
        fs, fc = lab.capture_metadata(args.meta, data)
        pair = (args.meta, data)
        cfg.update(sample_rate=fs, center_hz=fc, usable_half_hz=int(fs*0.45),
                   seconds=data.stat().st_size/(2*fs), dataset_basename=data.stem,
                   lna_db=None, vga_db=None, analog_bandwidth_hz=None)
    elif args.meta:
        raise ValueError("--meta is only used for replay.")
    elif args.source == "hackrf":
        if not math.isfinite(args.seconds) or not 0.2 <= args.seconds <= 5:
            raise ValueError("HackRF batch capture duration must be between 0.2 and 5 seconds.")
        if args.lna % 8 or not 0 <= args.lna <= 40 or args.vga % 2 or not 0 <= args.vga <= 62:
            raise ValueError("Use LNA 0–40 dB in steps of 8 and VGA 0–62 dB in steps of 2.")
        cfg.update(sample_rate=8_000_000, seconds=args.seconds, usable_half_hz=2_000_000,
                   lna_db=args.lna, vga_db=args.vga)
    else:
        cfg.update(lna_db=None, vga_db=None, analog_bandwidth_hz=None)
    initialize(cfg, pair)


def initialize(cfg, pair=None):
    cfg = dict(cfg, schema_version=1, run_id=str(uuid.uuid4()),
               prepared_utc=datetime.now(timezone.utc).isoformat())
    base = lab.run_path()
    if min(cfg["center_hz"], cfg["station_hz"], cfg["adjacent_hz"]) <= 0:
        raise ValueError("Use positive RF frequencies.")
    if abs(cfg["station_hz"]-cfg["adjacent_hz"]) < 200_000:
        raise ValueError("The comparison channel must be at least 200 kHz from the main channel.")
    lab.validate_band(cfg)
    if cfg["seconds"] < 0.08:
        raise ValueError("The startup guard and windows require at least 80 ms of IQ.")
    base.mkdir(parents=True, exist_ok=True)
    if any(base.iterdir()):
        raise FileExistsError(f"Use a new or empty directory: {base}")
    if pair:
        meta, data = pair
        shutil.copyfile(meta, base/"source.sigmf-meta")
        shutil.copyfile(data, base/"source.sigmf-data")
    elif cfg["source"] == "synthetic":
        lab.make_synthetic(base, cfg)
    lab.dump(base/"run.json", cfg)
    print(f"Prepared {cfg['source']} source in {base}", flush=True)


def verify_outputs(n):
    base = lab.run_path()
    absent = [name for name in OUTPUTS[n-1]
              if not (base/name).exists() or not (base/name).stat().st_size]
    if absent:
        raise ValueError(f"Step {n:02d}: missing or empty output: {', '.join(absent)}")
    if n == 2:
        iq = (base/"channel.c64").stat().st_size
        tracked = lab.rows(base/"tracking.ndjson")
        if iq != len(tracked)*lab.WINDOW*8:
            raise ValueError("The IQ length does not match the tracking log.")
    elif n == 3:
        target = (base/"channel.c64").stat().st_size//2
        for name in ("mpx.f32", "channel_power.f32"):
            if (base/name).stat().st_size != target:
                raise ValueError(f"{name} does not match the channel IQ length.")
    elif n in (4, 5):
        expected = (base/"mpx.f32").stat().st_size//(4*lab.WINDOW)
        filename = OUTPUTS[n-1][0]
        if len(lab.rows(base/filename)) != expected:
            raise ValueError(f"Unexpected record count in {filename}.")
    elif n == 6 and not (base/"archive"/"SHA256SUMS").is_file():
        raise ValueError("The final archive manifest is missing.")


def run_program(program, env, log, timeout):
    cmd = [sys.executable, "-u", str(program)]
    with subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=log) as child:
        cancelled = False

        def forward_stop(*_):
            nonlocal cancelled
            cancelled = True
            child.terminate()

        previous = signal.signal(signal.SIGTERM, forward_stop)
        try:
            code = child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            child.kill()
            raise
        finally:
            signal.signal(signal.SIGTERM, previous)
        if cancelled:
            raise RuntimeError("Execution stopped. The step was not marked as complete.")
        if code:
            raise subprocess.CalledProcessError(code, cmd)


def execute(n, generated=None):
    if not lab.run_path("run.json").is_file():
        raise ValueError("Run prepare first to configure an input source.")
    stage = GRAPHS[n-1]
    if n == 1 and lab.config()["source"] == "hackrf":
        stage = HACKRF_GRAPH
    if generated is not None and generated.stem != stage:
        raise ValueError(f"This run's source requires {stage}.grc.")
    if n > 1 and not lab.run_path(f"{n-1:02d}.done").exists():
        raise ValueError(f"Complete step {n-1:02d} in this run first.")
    if lab.run_path(f"{n:02d}.done").exists():
        print(f"{n:02d} is already complete in {lab.run_path()}. Use a new directory to repeat it.", flush=True)
        return
    env = dict(os.environ, FM_LAB_RUN=str(lab.run_path()),
               PYTHONPATH=os.pathsep.join(p for p in (str(ROOT), os.environ.get("PYTHONPATH")) if p))
    print(f"{n:02d} {stage}", flush=True)
    runtime_error = {5: "rules.error", 6: "archive.error"}.get(n)
    if runtime_error:
        lab.run_path(runtime_error).unlink(missing_ok=True)
    log = lab.run_path(f"{n:02d}.log")
    try:
        with log.open("w") as f:
            program = generated
            if program is None:
                build = lab.run_path("build")
                build.mkdir(exist_ok=True)
                subprocess.run(["grcc", "-o", str(build), str(ROOT/"grc"/f"{stage}.grc")],
                               cwd=ROOT, env=env, stdout=f, stderr=f, check=True)
                program = build/f"{stage}.py"
            run_program(program, env, f, timeout=25 if stage == HACKRF_GRAPH else None)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"{stage} failed. See {log}.") from exc
    if runtime_error and lab.run_path(runtime_error).exists():
        raise RuntimeError(lab.run_path(runtime_error).read_text().strip())
    if n == 1:
        lab.acquisition_summary()
    verify_outputs(n)
    if n == 2:
        cfg = lab.config()
        lab.dump(lab.run_path("preprocess.json"), dict(
            dc_block="Remove DC Spike" if cfg["remove_dc"] else "bypass",
            iq_image_real=cfg["iq_image_real"], iq_image_imag=cfg["iq_image_imag"],
            position="after raw IQ capture, before channelization", raw_iq="wide.c64"))
    lab.run_path(f"{n:02d}.done").touch(exist_ok=False)
    if generated is not None:
        print(f"Step {n:02d} verified. Outputs are in {lab.run_path()}", flush=True)


def execute_generated(program):
    if program.suffix != ".py" or not program.is_file():
        raise ValueError("The Python script generated by GNU Radio Companion is missing.")
    stage = program.stem
    if stage == HACKRF_GRAPH:
        n = 1
    elif stage in GRAPHS:
        n = GRAPHS.index(stage) + 1
        if n == 1 and not lab.run_path("run.json").is_file():
            initialize(dict(lab.DEFAULT, lna_db=None, vga_db=None, analog_bandwidth_hz=None))
    else:
        raise ValueError(f"Unrecognized flowgraph: {stage}")
    execute(n, generated=program)


def add_preprocess_args(parser):
    parser.add_argument("--no-dc", action="store_true", help="Bypass digital DC removal.")
    parser.add_argument("--iq-image", metavar="REAL+IMAGj", type=complex,
                        help="Compensate the image using this measured complex coefficient.")
    parser.add_argument("--demo-iq-image", action="store_true",
                        help="Inject a known image in the synthetic source and correct it by default.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path, help="Run directory.")
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare", help="Generate synthetic IQ or prepare a replay or RX source.")
    prep.add_argument("source", choices=("synthetic", "replay", "hackrf"))
    prep.add_argument("--meta", type=Path, help="Original .sigmf-meta path for replay.")
    prep.add_argument("--center", type=int, default=98_000_000, help="Synthetic or HackRF center frequency in Hz.")
    prep.add_argument("--station", type=int, default=98_500_000, help="FM station frequency to isolate, in Hz.")
    prep.add_argument("--adjacent", type=int, help="Comparison channel in Hz. Default: main channel + 200 kHz.")
    prep.add_argument("--seconds", type=float, default=0.5, help="Capture duration, for HackRF RX only.")
    prep.add_argument("--lna", type=int, default=16, help="LNA gain in dB, for HackRF only.")
    prep.add_argument("--vga", type=int, default=16, help="VGA gain in dB, for HackRF only.")
    prep.add_argument("--no-track", action="store_true", help="Estimate frequency offset without applying the correction.")
    add_preprocess_args(prep)
    sub.add_parser("run", help="Run all remaining stages.")
    step = sub.add_parser("step", help="Run one stage.")
    step.add_argument("number", type=int, choices=range(1, 7))
    generated = sub.add_parser("generated", help="Run the Python program generated by GRC.")
    generated.add_argument("program", type=Path)
    args = parser.parse_args()
    os.environ["FM_LAB_RUN"] = str(args.work.resolve())
    try:
        if sys.byteorder != "little":
            raise ValueError("The laboratory uses raw little-endian outputs.")
        if args.command == "prepare":
            prepare(args)
        elif args.command == "step":
            execute(args.number)
        elif args.command == "generated":
            execute_generated(args.program.resolve())
        else:
            for k in range(1, 7):
                execute(k)
            print(f'Report: {lab.run_path("archive", "report.json")}')
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()

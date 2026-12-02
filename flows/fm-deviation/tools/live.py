#!/usr/bin/env python3
"""Open or run a continuous GNU Radio diagram with a selected FM source."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from run_pipeline import ROOT, add_preprocess_args
from build_live_grc import filename
import fm_lab as lab

REPOSITORY = "https://github.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz"
RAW = "https://raw.githubusercontent.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz/main"
DATASET_DEFAULTS = (20_000_000, 98_000_000)


def acquire_from_repo(index):
    stem = f"{index:02d}_98MHz_20Ms_L16dB_G16dB_NoAmp"
    folder = ROOT/"runs/inputs"
    meta, iq = (folder/f"{stem}.sigmf-{ext}" for ext in ("meta", "data"))
    folder.mkdir(parents=True, exist_ok=True)
    incomplete = []
    downloaded = {}
    try:
        for target in (meta, iq):
            if not target.is_file():
                pending = target.with_suffix(target.suffix+".part")
                incomplete.append(pending)
                subprocess.run(["curl", "-fL", "--silent", "--show-error", "--connect-timeout",
                                "8", "--max-time", "150", f"{RAW}/{target.name}",
                                "-o", str(pending)], check=True)
                downloaded[target] = pending
        fs, fc = lab.capture_metadata(downloaded.get(meta, meta), downloaded.get(iq, iq))
        if (fs, fc) != DATASET_DEFAULTS:
            raise ValueError("The downloaded file does not match 20 MS/s and 98 MHz.")
        for target, pending in downloaded.items():
            pending.replace(target)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(
            "Could not download the SigMF pair from GitHub. Download it in a browser, then pass "
            f'--meta "/path/{meta.name}" with its matching .sigmf-data file.\n'
            f"Metadata: {REPOSITORY}/blob/main/{meta.name}\n"
            f"IQ: {REPOSITORY}/blob/main/{iq.name}") from exc
    finally:
        for pending in incomplete:
            pending.unlink(missing_ok=True)
    return meta


def prepare(args, work, source):
    cfg_path = work/"run.json"
    if cfg_path.is_file():
        cfg = json.loads(cfg_path.read_text())
        if (cfg["source"] != source
                or (args.station is not None and cfg["station_hz"] != args.station)
                or (args.adjacent is not None and cfg["adjacent_hz"] != args.adjacent)
                or (args.center is not None and cfg["center_hz"] != args.center)
                or (args.no_dc and cfg.get("remove_dc", True))
                or (args.demo_iq_image and not cfg.get("demo_iq_image", False))
                or (args.iq_image is not None and args.iq_image != complex(
                    cfg.get("iq_image_real", 0), cfg.get("iq_image_imag", 0)))):
            raise ValueError("This directory already contains a different profile. Choose a new --work directory.")
        if args.meta is not None:
            chosen = args.meta.expanduser().resolve()
            if (cfg.get("original_sigmf_meta") != str(chosen)
                    and not (chosen.is_file() and lab.digest(chosen) ==
                             lab.digest(work/"source.sigmf-meta")
                             and lab.digest(chosen.with_suffix(".sigmf-data")) ==
                             lab.digest(work/"source.sigmf-data"))):
                raise ValueError("This SigMF recording does not match the existing run. Choose a new --work directory.")
        if source == "replay" and args.meta is None:
            expected = f"{args.capture:02d}_98MHz_20Ms_L16dB_G16dB_NoAmp"
            if cfg.get("dataset_basename") != expected:
                raise ValueError("The prepared capture number does not match. Choose a new --work directory.")
        return cfg

    meta = None
    cmd = [sys.executable, str(ROOT/"tools/run_pipeline.py"), "--work", str(work),
           "prepare", source]
    for name in ("center", "station", "adjacent"):
        val = getattr(args, name)
        if val is not None:
            cmd.extend((f"--{name}", str(val)))
    if args.no_dc:
        cmd.append("--no-dc")
    if args.iq_image is not None:
        cmd.append(f"--iq-image={args.iq_image}")
    if args.demo_iq_image:
        cmd.append("--demo-iq-image")
    if source == "replay":
        meta = args.meta.expanduser().resolve() if args.meta else acquire_from_repo(args.capture)
        cmd.extend(("--meta", str(meta)))
    subprocess.run(cmd, cwd=ROOT, check=True)
    cfg = json.loads(cfg_path.read_text())
    if source != "hackrf":
        cfg["input_iq_sha256"] = lab.digest(work/"source.sigmf-data")
    if meta is not None:
        cfg["original_sigmf_meta"] = str(meta)
        if args.meta is None:
            cfg["dataset_url"] = f"{REPOSITORY}/blob/main/{meta.name}"
    lab.dump(cfg_path, cfg)
    return cfg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="dataset", choices=("dataset", "synthetic", "hackrf"))
    parser.add_argument("--capture", type=int, default=1, choices=range(1, 31),
                        metavar="01..30", help="GitHub capture number.")
    parser.add_argument("--meta", type=Path, help="Use a local SigMF pair without downloading.")
    parser.add_argument("--work", type=Path, help="Directory for input data and results.")
    parser.add_argument("--stage", type=int, choices=range(1, 7), default=6)
    parser.add_argument("--station", type=int, help="Main channel in Hz. Default: 98500000.")
    parser.add_argument("--adjacent", type=int, help="Comparison frequency in Hz for the shared run profile.")
    parser.add_argument("--center", type=int, help="RF center in Hz, for synthetic or HackRF sources only.")
    parser.add_argument("--edit", action="store_true", help="Open the GRC for editing instead of starting the display.")
    add_preprocess_args(parser)
    args = parser.parse_args()
    if args.meta and args.source != "dataset":
        parser.error("--meta is only used with --source dataset.")
    if args.source == "dataset" and args.center is not None:
        parser.error("The database center frequency is read from SigMF metadata.")
    if args.source == "hackrf" and args.stage != 6:
        parser.error("The live Soapy RX graph includes all six stages. Use --stage 6.")
    if args.demo_iq_image and args.source != "synthetic":
        parser.error("--demo-iq-image only applies to --source synthetic.")
    tag = ("dataset-local" if args.meta else f"dataset-{args.capture:02d}"
           if args.source == "dataset" else "synthetic-iq" if args.demo_iq_image else args.source)
    work = (args.work or ROOT/"runs"/f"live-{tag}").resolve()
    source = "replay" if args.source == "dataset" else args.source
    try:
        cfg = prepare(args, work, source)
        if cfg["sample_rate"] % 2_000_000:
            raise ValueError("Continuous graphs require a sample rate that is a multiple of 2 MS/s.")
        origin = cfg.get("original_sigmf_meta", cfg["source"])
        print(f"Source: {origin} | Fs {cfg['sample_rate']:,}S/s | center {cfg['center_hz']:,} Hz | "
              f"channel {cfg['station_hz']:,} Hz", flush=True)
        print(f"DC removal: {'enabled' if cfg.get('remove_dc', True) else 'bypassed'} | "
              f"κ={complex(cfg.get('iq_image_real', 0), cfg.get('iq_image_imag', 0))}", flush=True)
        graph = ROOT/"grc/live"/f"{filename(args.stage, source == 'hackrf')}.grc"
        if args.edit:
            os.execv(sys.executable, [sys.executable, str(ROOT/"tools/open_grc.py"),
                                     "--work", str(work), str(graph)])
        build = work/"live-build"
        build.mkdir(exist_ok=True)
        env = dict(os.environ, FM_LAB_RUN=str(work),
                   PYTHONPATH=os.pathsep.join(x for x in (str(ROOT), os.environ.get("PYTHONPATH")) if x))
        subprocess.run(["grcc", "-o", str(build), str(graph)], cwd=ROOT, env=env, check=True)
        os.execve(sys.executable, [sys.executable, "-u", str(build/f"{graph.stem}.py")], env)
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()

"""Run profile and native source for the complete FM pipeline."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid

from gnuradio import blocks, gr

import fm_lab as lab
import fm_live as live

REPO = "https://github.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz"
RAW = "https://raw.githubusercontent.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz/main"
GRAPH = "fm_pipeline_full.grc"
SOURCE_NAMES = {"real": "hackrf", "synth": "synthetic", "database": "replay"}


def capture_basename(capture):
    return f"{capture:02d}_98MHz_20Ms_L16dB_G16dB_NoAmp"


def from_repository(capture):
    """Use the cached pair as-is or verify a download before making it available."""
    stem = capture_basename(capture)
    inputs = lab.LAB_ROOT/"runs/inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    meta, iq = [inputs/f"{stem}.sigmf-{ext}" for ext in ("meta", "data")]
    if not (meta.is_file() and iq.is_file()):
        with tempfile.TemporaryDirectory(prefix=".download-", dir=inputs) as scratch:
            staged = {}
            for target in (meta, iq):
                if not target.is_file():
                    dest = Path(scratch)/target.name
                    subprocess.run(["curl", "-fL", "-sS", "--connect-timeout", "8",
                                    "--max-time", "150", "-o", str(dest),
                                    f"{RAW}/{target.name}"], check=True)
                    staged[target] = dest
            lab.capture_metadata(staged.get(meta, meta), staged.get(iq, iq))
            for target, dest in staged.items():
                dest.replace(target)
    return meta


def nominal(mode):
    """Design-time values for inspecting the GRC without opening hardware."""
    cfg = dict(lab.DEFAULT, source=SOURCE_NAMES[mode])
    if mode == "real":
        cfg.update(sample_rate=8_000_000, usable_half_hz=2_000_000)
    elif mode == "database":
        cfg.update(sample_rate=20_000_000, usable_half_hz=9_000_000)
    return cfg


def prepare(args, work):
    """Validate and copy the source before constructing the flowgraph."""
    manifest = work/"run.json"
    wanted = nominal(args.mode)
    for attr, key in (("center", "center_hz"), ("station", "station_hz"),
                      ("lna", "lna_db"), ("vga", "vga_db")):
        item = getattr(args, attr)
        if item is not None:
            wanted[key] = item
    wanted["adjacent_hz"] = wanted["station_hz"]+200_000
    if args.no_dc:
        wanted["remove_dc"] = False
    if args.demo_iq_image:
        wanted["demo_iq_image"] = True
    if args.iq_image is not None or args.demo_iq_image:
        k = lab.iq_coeff(args.iq_image if args.iq_image is not None else lab.DEMO_IMAGE)
        wanted.update(iq_image_real=k.real, iq_image_imag=k.imag)
    if manifest.exists():
        current = dict(lab.DEFAULT, **json.loads(manifest.read_text()))
        match = ["source"]
        match += [key for attr, key in (("center", "center_hz"), ("station", "station_hz"),
                                        ("lna", "lna_db"), ("vga", "vga_db"))
                  if getattr(args, attr) is not None]
        if args.no_dc:
            match.append("remove_dc")
        if args.demo_iq_image or args.iq_image is not None:
            match.extend(("demo_iq_image", "iq_image_real", "iq_image_imag"))
        if any(current.get(key) != wanted[key] for key in match):
            raise ValueError("This --work directory has a different configuration. Use a new directory.")
        if args.mode == "database":
            if args.meta is not None and str(args.meta.resolve()) != current.get("original_sigmf_meta"):
                raise ValueError("This --work directory contains a different SigMF recording.")
            if args.meta is None and args.capture != current.get("database_capture"):
                raise ValueError("This --work directory uses a different capture number.")
        if current["source"] != "hackrf":
            # Do not substitute data if the prepared source was removed.
            lab.capture_metadata(work/"source.sigmf-meta", work/"source.sigmf-data")
            if (current.get("input_iq_sha256")
                    and lab.digest(work/"source.sigmf-data") != current["input_iq_sha256"]):
                raise ValueError("The prepared IQ does not match the SHA-256 in run.json.")
        return current
    if work.exists() and any(work.iterdir()):
        raise ValueError("Use a new or empty --work directory.")

    pair = None
    if args.mode == "database":
        try:
            meta = args.meta.resolve() if args.meta else from_repository(args.capture)
        except (OSError, subprocess.CalledProcessError) as exc:
            stem = capture_basename(args.capture)
            raise ValueError(f"Could not obtain the SigMF pair. Download both files from {REPO} "
                             f"({stem}.sigmf-meta and .sigmf-data) and pass the metadata path to --meta.") from exc
        if meta.suffix != ".sigmf-meta":
            raise ValueError("--meta needs a .sigmf-meta with its matching .sigmf-data file.")
        data = meta.with_suffix(".sigmf-data")
        fs, fc = lab.capture_metadata(meta, data)
        wanted.update(sample_rate=fs, center_hz=fc, usable_half_hz=int(0.45*fs),
                      seconds=data.stat().st_size/(2*fs), dataset_basename=data.stem,
                      original_sigmf_meta=str(meta), database_capture=None if args.meta else args.capture,
                      dataset_url=f"{REPO}/blob/main/{meta.name}" if not args.meta else None)
        pair = (meta, data)
    if args.mode != "real":
        wanted.update(lna_db=None, vga_db=None, analog_bandwidth_hz=None)
    else:
        if wanted["lna_db"] not in range(0, 41, 8) or wanted["vga_db"] not in range(0, 63, 2):
            raise ValueError("For HackRF, use LNA 0–40 dB in steps of 8 and VGA 0–62 dB in steps of 2.")
    # The continuous graph uses one channel DDC and does not tune the batch comparison channel.
    lab.validate_band(wanted if args.mode == "synth" else
                      dict(wanted, adjacent_hz=wanted["station_hz"]))
    live.with_loop(wanted, pair[1] if pair else work/"source.sigmf-data")
    if pair and wanted["seconds"] < 0.08:
        raise ValueError("Replay requires at least 80 ms of IQ.")
    work.mkdir(parents=True, exist_ok=True)
    wanted.update(schema_version=1, run_id=str(uuid.uuid4()), interface="full",
                  prepared_utc=datetime.now(timezone.utc).isoformat())
    if pair:
        shutil.copyfile(pair[0], work/"source.sigmf-meta")
        shutil.copyfile(pair[1], work/"source.sigmf-data")
    elif args.mode == "synth":
        lab.make_synthetic(work, wanted)
    if args.mode != "real":
        wanted["input_iq_sha256"] = lab.digest(work/"source.sigmf-data")
    lab.dump(manifest, wanted)
    return wanted


def graph_config():
    """Runs during GRC inspection. Does not create files or probe hardware."""
    mode = os.environ.get("FM_FULL_MODE", "synth")
    work = Path(os.environ.get("FM_LAB_RUN", str(lab.LAB_ROOT/"runs/full-synth"))).resolve()
    manifest = work/"run.json"
    cfg = (dict(lab.DEFAULT, **json.loads(manifest.read_text())) if manifest.is_file()
           else nominal(mode))
    if "FM_FULL_MODE" in os.environ and cfg["source"] != SOURCE_NAMES[mode]:
        raise ValueError("The source in the run manifest does not match the selected mode.")
    return live.with_loop(dict(cfg, work_dir=str(work)), work/"source.sigmf-data")


def check_hackrf():
    """Probe inside a subprocess. An unavailable device can abort the Soapy driver."""
    probe = """
try:
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
except ImportError:
    pass
from gnuradio import soapy
device = soapy.source("driver=hackrf", "fc32", 1, "", "", [""], [""])
del device
"""
    try:
        result = subprocess.run([sys.executable, "-c", probe], capture_output=True, timeout=8)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("SoapySDR did not respond while probing for a HackRF One.") from exc
    if result.returncode:
        raise RuntimeError("Could not open HackRF One through SoapySDR. "
                           "Connect the receiver and check SoapySDRUtil --find=driver=hackrf.")


class Source(gr.hier_block2):
    """One IQ output backed by only the source selected in the profile."""

    def __init__(self, cfg):
        super().__init__("01 · RF source or SigMF replay", gr.io_signature(0, 0, 0),
                         gr.io_signature(1, 1, gr.sizeof_gr_complex))
        work = Path(cfg["work_dir"])
        os.environ["FM_LAB_RUN"] = str(work)  # Shared by tracking, measurement, and evidence blocks.
        if not (work/"run.json").is_file():
            if cfg["source"] != "synthetic":
                raise ValueError("Prepare the profile with fm_pipeline.py --real --edit or --database --edit.")
            # F6 on a directly opened GRC runs the example without a radio or network.
            args = argparse.Namespace(mode="synth", center=None, station=None,
                                      lna=None, vga=None, no_dc=False, demo_iq_image=False,
                                      iq_image=None, meta=None, capture=1)
            prepare(args, work)

        if cfg["source"] == "hackrf":
            # Only hardware mode imports Soapy and opens the device.
            check_hackrf()
            try:
                from gnuradio import soapy
                self.radio = soapy.source("driver=hackrf", "fc32", 1, "", "", [""], [""])
            except (RuntimeError, ImportError) as exc:
                raise RuntimeError("Could not open HackRF One through SoapySDR. "
                                   "Check the connection and SoapySDRUtil --find=driver=hackrf."
                                   f"Details: {exc}") from exc
            self.radio.set_sample_rate(0, cfg["sample_rate"])
            self.radio.set_bandwidth(0, cfg["analog_bandwidth_hz"])
            self.radio.set_frequency(0, cfg["center_hz"])
            self.radio.set_gain(0, "AMP", False)
            self.radio.set_gain(0, "LNA", cfg["lna_db"])
            self.radio.set_gain(0, "VGA", cfg["vga_db"])
            self.connect(self.radio, self)
        else:
            # Each item contains a signed 8-bit I/Q pair. Throttle follows the SigMF sample rate.
            self.reader = blocks.file_source(2, str(work/"source.sigmf-data"), True,
                                             0, cfg["loop_samples"])
            self.convert = blocks.interleaved_char_to_complex(True, 128.0)
            fs = cfg["sample_rate"]
            self.clock = blocks.throttle(gr.sizeof_gr_complex, fs, True, max(1, fs//200))
            self.connect(self.reader, self.convert, self.clock, self)


def parse_args():
    parser = argparse.ArgumentParser(description="Complete continuous FM pipeline for GNU Radio.")
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--real", dest="mode", action="store_const", const="real",
                       help="Receive-only HackRF One through SoapySDR.")
    modes.add_argument("--synth", dest="mode", action="store_const", const="synth",
                       help="Generate and loop the synthetic SigMF recording.")
    modes.add_argument("--database", dest="mode", action="store_const", const="database",
                       help="Loop a SigMF recording from the database or --meta.")
    parser.add_argument("--meta", type=Path, help="Local SigMF metadata with its matching .sigmf-data file.")
    parser.add_argument("--capture", type=int, choices=range(1, 31), default=1,
                        metavar="01..30", help="Database capture number. Default: 01.")
    parser.add_argument("--work", type=Path, help="Directory for the run profile and reports.")
    parser.add_argument("--center", type=int, help="RF center in Hz. SigMF replay uses its metadata.")
    parser.add_argument("--station", type=int, help="Station frequency in Hz. Default: 98500000.")
    parser.add_argument("--lna", type=int, help="HackRF LNA gain in dB.")
    parser.add_argument("--vga", type=int, help="HackRF VGA gain in dB.")
    parser.add_argument("--no-dc", action="store_true", help="Bypass digital DC removal.")
    parser.add_argument("--iq-image", type=complex, metavar="a+bj",
                        help="Measured complex coefficient for I/Q image cancellation.")
    parser.add_argument("--demo-iq-image", action="store_true",
                        help="Inject and correct the known image in the synthetic example.")
    parser.add_argument("--edit", action="store_true", help="Open the configured GRC in Companion.")
    args = parser.parse_args()
    if (args.meta and args.mode != "database") or (args.center is not None and args.mode == "database"):
        parser.error("--meta is only for --database. The RF center is read from SigMF.")
    if (args.lna is not None or args.vga is not None) and args.mode != "real":
        parser.error("--lna and --vga only apply to --real.")
    if args.demo_iq_image and args.mode != "synth":
        parser.error("--demo-iq-image only applies to --synth.")
    return parser, args


def cli(start):
    parser, args = parse_args()
    suffix = ("-local" if args.meta else f"-{args.capture:02d}" if args.mode == "database"
              else "-iq" if args.demo_iq_image else "")
    work = (args.work or lab.LAB_ROOT/"runs"/f"full-{args.mode}{suffix}").resolve()
    try:
        cfg = prepare(args, work)
        os.environ.update(FM_LAB_RUN=str(work), FM_FULL_MODE=args.mode)
        origin = cfg.get("original_sigmf_meta", cfg["source"])
        print(f"Input: {origin} · {cfg['sample_rate']:,}samples/s · center {cfg['center_hz']:,} Hz "
              f"· channel {cfg['station_hz']:,} Hz", flush=True)
        print(f"DC removal: {cfg['remove_dc']} · κ={complex(cfg['iq_image_real'], cfg['iq_image_imag'])}",
              flush=True)
        if args.edit:
            options = (lab.LAB_ROOT/"grc"/GRAPH, lab.LAB_ROOT/GRAPH)
            graph = next((p for p in options if p.is_file()), None)
            if graph is None:
                raise ValueError(f"Could not find {GRAPH} beside the script or under grc/.")
            os.execvp("gnuradio-companion", ["gnuradio-companion", str(graph)])
        # Pass only Qt's own arguments to the application.
        sys.argv[:] = [sys.argv[0]]
        start()
    except (OSError, KeyError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Error: {exc}\n")

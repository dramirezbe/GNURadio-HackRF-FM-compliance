#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Complete GNU Radio FM pipeline in one executable Python file.

    /usr/bin/python3 fm_pipeline.py --synth
    /usr/bin/python3 fm_pipeline.py --database --capture 01
    /usr/bin/python3 fm_pipeline.py --real --center 98000000 --station 98500000

The flowgraph runs from IQ input through DC and I/Q conditioning, DDC and
tracking, FM/MPX, windowed measures, simulated alerts, and SigMF evidence.
Close the window to stop. Use --edit to open the editable graph with the
same input profile.

tools/build_full.py generates this program and fm_pipeline_full.grc.
The support sections are included as readable source. To run this file
you need GNU Radio, NumPy, and Qt, but not grcc or other project Python
files. Soapy HackRF is used only in hardware receive mode.
"""

from pathlib import Path as _Path
import sys as _sys
import types as _types

def _support_file():
    path = _Path(globals().get("__file__", _Path.cwd() / "fm_pipeline.py")).resolve()
    if path.name == "fm_pipeline_full_full_support.py" and path.parent.name == "grc":
        return path.parent.parent / "fm_pipeline.py"
    return path


def _install_module(name, source):
    """Keep the bundled code in the same namespaces as the flowgraph."""
    module = _types.ModuleType(name)
    module.__file__ = str(_support_file())
    _sys.modules[name] = module
    exec(compile(source, f"{module.__file__}::{name}", "exec"), module.__dict__)
    return module


# 1. IQ contract, synthetic generator, and measurement equations.
lab = _install_module("_fm_full_lab", r'''"""File contracts and small DSP/policy functions shared by the GRC laboratory."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

CHANNEL_RATE = 400_000
WINDOW = 8_000
GUARD = WINDOW
TRACK_MIN_POWER = 1e-4
QUALITY_MIN_POWER = 1e-4
PHASE_GUARD_HZ = 180_000
DEMO_IMAGE = 0.14 + 0.06j
RULE = dict(id="lab.dev.peak.v1", high_hz=62_000, low_hz=55_000, enter=3, clear=2)
DEFAULT = dict(
    source="synthetic", sample_rate=2_000_000, center_hz=98_000_000,
    station_hz=98_500_000, adjacent_hz=98_700_000, seconds=1.0,
    track=True, lna_db=32, vga_db=30, analog_bandwidth_hz=5_000_000,
    usable_half_hz=900_000,
    remove_dc=True, iq_image_real=0.0, iq_image_imag=0.0, demo_iq_image=False,
)
LAB_ROOT = Path(__file__).resolve().parent


def run_path(*names):
    base = Path(os.environ.get("FM_LAB_RUN", "runs/demo"))
    return (LAB_ROOT / base).resolve().joinpath(*names)


def path(name):
    """String path for GRC File Source and File Sink fields."""
    return str(run_path(name))


def config(default_source="synthetic"):
    """Keep graphs inspectable in GRC even before a run is prepared."""
    p = run_path("run.json")
    if p.exists():
        return dict(DEFAULT, **json.loads(p.read_text()))
    if default_source == "hackrf":
        return dict(DEFAULT, source="hackrf", sample_rate=8_000_000,
                    usable_half_hz=2_000_000, seconds=0.5)
    return DEFAULT.copy()


def iq_coeff(value):
    if not (np.isfinite(value) and abs(value) < 1):
        raise ValueError("The I/Q coefficient must be finite and satisfy |κ| < 1.")
    return value


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n")






def digest(path, algo="sha256"):
    with path.open("rb") as f:
        return hashlib.file_digest(f, algo).hexdigest()


def sigmf_meta(datatype, rate, center_hz, description, **extra):
    return {
        "global": {"core:version": "1.2.6", "core:datatype": datatype,
                   "core:sample_rate": rate, "core:description": description, **extra},
        "captures": [{"core:sample_start": 0, "core:frequency": center_hz}],
        "annotations": [],
    }


def make_synthetic(base, cfg):
    """Deterministic quantized FM IQ fixture. Does not require GNU Radio or RF hardware."""
    rate, center, target = (cfg[k] for k in ("sample_rate", "center_hz", "station_hz"))
    seconds = cfg["seconds"]
    t = np.arange(round(rate * seconds), dtype=np.float64) / rate
    # Times are integer sample boundaries, not detected from the received stream.
    active = (t >= 0.24) & (t < 0.64)
    muted = (t >= 0.80) & (t < 0.90)
    mp = (28_000 + 41_000 * active) * np.sin(2*np.pi*1_000*t)
    mp += 3_000*np.sin(2*np.pi*19_000*t) + 900*np.sin(2*np.pi*57_000*t)
    phase = (2*np.pi/rate)*np.cumsum((target-center) + 137 + 70*t + mp)
    adjacent_phase = (2*np.pi/rate)*np.cumsum(
        (cfg["adjacent_hz"]-center) + 23_000*np.sin(2*np.pi*2_300*t))
    rng = np.random.default_rng(1098)
    x = 0.46*np.where(muted, 0, 1)*np.exp(1j*phase)
    x += 0.20*np.exp(1j*adjacent_phase)
    x += 0.004*(rng.standard_normal(t.size) + 1j*rng.standard_normal(t.size))
    image = DEMO_IMAGE if cfg.get("demo_iq_image") else 0j
    if image:
        x += image*np.conj(x)
    x += 0.015 + 0.010j
    iq = np.column_stack((x.real, x.imag))
    np.clip(np.rint(iq*128), -128, 127).astype(np.int8).tofile(base/"source.sigmf-data")
    dump(base/"source.sigmf-meta", sigmf_meta(
        "ci8", rate, center, "Deterministic simulated FM, seed 1098, no RF hardware",
        **{"core:sha512": digest(base/"source.sigmf-data", "sha512")}))
    dump(base/"truth.json", dict(seed=1098, deviation_test_s=[0.24, 0.64],
         mute_s=[0.80, 0.90], primary_offset_start_hz=137, primary_drift_hz_per_s=70,
         pilot_amplitude_hz=3000, rds_band_test_tone_hz=57000,
         dc_real=0.015, dc_imag=0.010, iq_image_real=image.real, iq_image_imag=image.imag))


def capture_metadata(meta, data):
    """Check the single-segment signed I8 format used by the linked collection."""
    m = json.loads(meta.read_text())
    g, captures = m["global"], m["captures"]
    if (g["core:datatype"] not in {"ci8", "ci8_le", "ci8_be"}
            or g.get("core:num_channels", 1) != 1 or len(captures) != 1
            or captures[0]["core:sample_start"] != 0 or g.get("core:offset", 0)
            or g.get("core:trailing_bytes", 0) or captures[0].get("core:header_bytes", 0)):
        raise ValueError("Expected headerless single-channel ci8 IQ with one capture starting at sample zero.")
    nbytes = data.stat().st_size
    if nbytes == 0 or nbytes % 2:
        raise ValueError("The IQ file is empty or ends with an incomplete I/Q pair.")
    if g.get("hackrf:trace_length_bytes", nbytes) != nbytes or g.get(
            "hackrf:trace_length_samples", nbytes//2) != nbytes//2:
        raise ValueError("The file length does not match the HackRF metadata.")
    if g.get("core:sha512") and g["core:sha512"].lower() != digest(data, "sha512"):
        raise ValueError("The SigMF SHA-512 does not match.")
    fs, fc = g["core:sample_rate"], captures[0]["core:frequency"]
    if not 0 < fs == int(fs) or not 0 < fc == int(fc):
        raise ValueError("The RF frequency and IQ sample rate must be positive integers.")
    return int(fs), int(fc)


def validate_band(cfg):
    fs, fc, edge = (cfg[k] for k in ("sample_rate", "center_hz", "usable_half_hz"))
    if fs % CHANNEL_RATE or fs < CHANNEL_RATE:
        raise ValueError("The sample rate must be an integer multiple of 400 kS/s.")
    for name in ("station_hz", "adjacent_hz"):
        offset = abs(cfg[name] - fc)
        if offset < 150_000:
            raise ValueError(f"{name}: channel too close to DC (150 kHz laboratory guard).")
        if offset + 145_000 > min(fs / 2, edge):
            raise ValueError(f"{name}: channel outside the configured usable sub-band.")




def measure(z, p, index, channel_rate=CHANNEL_RATE):
    n = len(z)
    rec = dict(window=index, sample_start=index*n, sample_count=n,
               duration_s=n/channel_rate, peak_hz=None, p99_hz=None, mean_hz=None,
               mpx_mean_square_hz2=None, pilot_amplitude_hz=None, power_db_relative=None,
               calibration_id=None, legal_eligible=False)
    if not (np.isfinite(z).all() and np.isfinite(p).all() and np.all(p >= 0)):
        return dict(rec, quality="nonfinite_or_invalid")
    power = float(np.mean(p, dtype=np.float64))
    rec["power_db_relative"] = float(10*np.log10(max(power, 1e-15)))
    if power < QUALITY_MIN_POWER:
        return dict(rec, quality="low_iq_power")
    if np.max(np.abs(z)) >= PHASE_GUARD_HZ:
        return dict(rec, quality="phase_near_wrap")
    d = z.astype(np.float64)
    mean = float(d.mean())
    d -= mean
    ref = np.exp(-2j*np.pi*19_000*np.arange(n)/channel_rate)
    abs_d = abs(d)
    return dict(rec, quality="ok_lab", mean_hz=mean,
                peak_hz=float(abs_d.max()), p99_hz=float(np.percentile(abs_d, 99)),
                mpx_mean_square_hz2=float(np.mean(d**2)),
                pilot_amplitude_hz=float(2*abs(d@ref)/n))


class LabRule:
    def __init__(self, run_id):
        self.run_id = run_id
        self.next_window, self.high, self.low = 0, 0, 0
        self.active = False

    def evaluate(self, rec):
        i = rec["window"]
        if type(i) is not int or i < self.next_window or rec["sample_start"] != i*WINDOW:
            raise ValueError(f"Out-of-order or invalid window: {i}")
        gap = i - self.next_window
        self.next_window = i + 1
        value = rec["peak_hz"]
        valid = (rec["quality"] == "ok_lab" and isinstance(value, (int, float))
                 and np.isfinite(value) and value >= 0 and rec["sample_count"] == WINDOW)
        action, reason = None, "observed"
        if not valid or gap:
            self.high = self.low = 0
            state, reason = "indeterminate", ("missing_windows" if gap else rec["quality"])
        else:
            if self.active:
                self.low = self.low + 1 if value <= RULE["low_hz"] else 0
                if self.low >= RULE["clear"]:
                    self.active = False
                    self.low, action = 0, "clear"
            else:
                self.high = self.high + 1 if value >= RULE["high_hz"] else 0
                if self.high >= RULE["enter"]:
                    self.active = True
                    self.high, action = 0, "raise"
            state = "active" if self.active else "normal"
        return dict(rec, rule_id=RULE["id"], state=state, reason=reason,
                    action=action, missing_windows=gap, simulated=True,
                    event_id=event_key(self.run_id, i, action) if action else None)


def event_key(run_id, window, action):
    return f'{run_id}-{RULE["id"]}-{window:06d}-{action}'


''')

# 2. Tracking, windowing, rules, and continuous archiving.
live = _install_module("_fm_full_live", r'''"""Continuous FM blocks. The live stream never passes through intermediate files."""
from collections import Counter, deque
from datetime import datetime, timezone
import json
import time
import uuid

from gnuradio import gr
import numpy as np
import pmt

import _fm_full_lab as lab

TUNE_RATE = 2_000_000
CLIPS_KEPT = 24


def config(hardware=False):
    cfg = lab.config("hackrf" if hardware else "synthetic")
    if bool(cfg["source"] == "hackrf") != hardware and lab.run_path("run.json").exists():
        raise ValueError("The run profile does not match the graph source.")
    return with_loop(cfg, lab.run_path("source.sigmf-data"))


def with_loop(cfg, path):
    """Resolve playback length without changing the project's run directory."""
    rate = cfg["sample_rate"]
    if rate % TUNE_RATE:
        raise ValueError("Continuous mode requires a sample rate that is a multiple of 2 MS/s.")
    if cfg["source"] == "hackrf":
        return dict(cfg, loop_frames=0, loop_samples=0, omitted_samples=0)
    count = path.stat().st_size//2 if path.is_file() else rate
    # A complete 20 ms frame contains an integer number of input and output samples.
    frames, omitted = divmod(count, rate//50)
    if frames < 4:
        raise ValueError("Looping replay requires at least 80 ms of IQ.")
    return dict(cfg, loop_frames=frames, loop_samples=frames*(rate//50),
                omitted_samples=omitted)


def seam(index, frames):
    return index in (0, 1) if not frames else index % frames in (0, frames-1)


def pdu(row, payload=pmt.PMT_NIL):
    encoded = json.dumps(row, allow_nan=False).encode("utf-8")
    return pmt.cons(pmt.to_pmt(np.frombuffer(encoded, dtype=np.uint8)), payload)


def decode(msg):
    return json.loads(pmt.to_python(pmt.car(msg)).tobytes()), pmt.cdr(msg)


class TrackLive(gr.sync_block):
    def __init__(self):
        super().__init__("02 · NCO tracking", [(np.complex64, lab.WINDOW)],
                         [(np.complex64, lab.WINDOW)])
        self.n = np.arange(lab.WINDOW)
        self.k = 2*np.pi/lab.CHANNEL_RATE

    def start(self):
        cfg = config(lab.config()["source"] == "hackrf")
        self.frames, self.enabled = cfg["loop_frames"], cfg["track"]
        self.index, self.phase, self.offset = 0, 0.0, 0.0
        return True

    def work(self, inputs, outputs):
        destination = outputs[0]
        for x, y in zip(inputs[0], destination):
            boundary = seam(self.index, self.frames)
            np.multiply(x, np.exp(-1j*(self.phase+self.k*self.offset*self.n)), out=y)
            self.phase = (self.phase + self.k*self.offset*lab.WINDOW) % (2*np.pi)
            if (self.enabled and not boundary and np.isfinite(x).all()
                    and np.mean(np.abs(x)**2) >= lab.TRACK_MIN_POWER):
                delta = np.angle(x[1:]*np.conj(x[:-1]))
                estimate = float(np.mean(delta, dtype=np.float64)/self.k)
                if abs(estimate) <= 2500:
                    self.offset += float(np.clip(0.25*(estimate-self.offset), -100, 100))
            self.index += 1
        return len(destination)


class MeasureLive(gr.sync_block):
    def __init__(self, publish=True, include_iq=True):
        super().__init__("04 · Windowed measurands", [(np.float32, lab.WINDOW),
                         (np.float32, lab.WINDOW), (np.complex64, lab.WINDOW)], [np.float32])
        self.send = publish
        self.iq = include_iq
        self.port = pmt.intern("windows")
        self.message_port_register_out(self.port)

    def start(self):
        self.index = 0
        self.frames = config(lab.config()["source"] == "hackrf")["loop_frames"]
        return True

    def work(self, inputs, outputs):
        out = outputs[0]
        for k, (mpx, power, iq) in enumerate(zip(*inputs)):
            index = self.index
            wrapped = seam(index, self.frames)
            row = lab.measure(mpx if not wrapped else np.zeros_like(mpx), power, index)
            if wrapped:
                for field in ("peak_hz", "p99_hz", "mean_hz", "pilot_amplitude_hz",
                              "mpx_mean_square_hz2"):
                    row[field] = None
                row["quality"] = "loop_boundary" if self.frames else "startup"
            row["cycle"] = index//self.frames if self.frames else None
            out[k] = row["peak_hz"]/1000 if row["peak_hz"] is not None else np.nan
            if self.send:
                self.message_port_pub(self.port, pdu(row, pmt.to_pmt(iq) if self.iq else pmt.PMT_NIL))
            self.index += 1
        return len(out)


class RulesLive(gr.basic_block):
    def __init__(self, publish=True):
        super().__init__("05 · Rule evaluation and simulated alerts", [], [])
        self.publish_output = publish
        self.out = pmt.intern("decisions")
        ingress = pmt.intern("windows")
        self.message_port_register_in(ingress)
        self.message_port_register_out(self.out)
        self.set_msg_handler(ingress, self.handle)
        self.rule = lab.LabRule(uuid.uuid4().hex)

    def start(self):
        self.rule = lab.LabRule(uuid.uuid4().hex)
        return True

    def handle(self, message):
        row, iq = decode(message)
        decision = self.rule.evaluate(row)
        action = decision["action"]
        if action:
            print(f'FM {action}simulated · window {row["window"]} · {row["peak_hz"]:.0f} Hz',
                  flush=True)
        if self.publish_output:
            self.message_port_pub(self.out, pdu(decision, iq))


def save_clip(root, cfg, prev, current, post):
    row, iq = current
    stem = row["event_id"]
    pre = prev[1] if prev else np.empty(0, dtype="<c8")
    tail = post[1] if post else np.empty(0, dtype="<c8")
    data = root/f"{stem}.sigmf-data"
    meta = root/f"{stem}.sigmf-meta"
    np.concatenate((pre, iq, tail)).astype("<c8", copy=False).tofile(data)
    md = lab.sigmf_meta("cf32_le", lab.CHANNEL_RATE, cfg["station_hz"],
                       "Laboratory clip from the continuous tracked channel. Not calibrated.",
                       **{"core:sha512": lab.digest(data, "sha512")})
    md["annotations"] = [{"core:sample_start": len(pre), "core:sample_count": len(iq),
                          "core:label": "simulated deviation alert"}]
    lab.dump(meta, md)
    return dict(event_id=stem, trigger_window=row["window"], cycle=row["cycle"],
                pre_samples=len(pre), post_samples=len(tail), iq=data.name,
                meta=meta.name, sha256=lab.digest(data), meta_sha256=lab.digest(meta))


def adjacent(a, b):
    return (a is not None and b is not None and b[0]["window"] == a[0]["window"]+1
            and a[0]["cycle"] == b[0]["cycle"]
            and a[0]["quality"] != "loop_boundary" and b[0]["quality"] != "loop_boundary")


class ArchiveLive(gr.basic_block):
    def __init__(self):
        super().__init__("06 · Continuous report and SigMF clips", [], [])
        ingress = pmt.intern("decisions")
        self.message_port_register_in(ingress)
        self.set_msg_handler(ingress, self.handle)

    def start(self):
        self.cfg = config(lab.config()["source"] == "hackrf")
        uid = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
        self.root = lab.run_path("live", uid)
        self.root.mkdir(parents=True)
        self.states, self.quality = Counter(), Counter()
        self.transitions, self.clips = deque(maxlen=100), deque()
        self.count, self.last, self.pending, self.previous = 0, None, None, None
        self.start_time = self.next_report = time.monotonic()
        print(f"Continuous report:{self.root/'report.json'}", flush=True)
        self.report()
        return True

    def report(self):
        target = self.root/"report.json"
        pending = target.with_suffix(".tmp")
        elapsed = time.monotonic()-self.start_time
        pace = self.count/elapsed if self.count and elapsed > 0 else None
        lab.dump(pending, dict(
            input=self.cfg, windows=self.count, states=dict(self.states),
            quality=dict(self.quality), last=self.last,
            elapsed_s=elapsed, windows_per_s=pace,
            inferred_input_samples_per_s=pace*self.cfg["sample_rate"]/50 if pace else None,
            simulated=True, legal_eligible=False,
            recent_transitions=list(self.transitions), retained_clips=list(self.clips)))
        pending.replace(target)

    def finish_clip(self, next_item):
        prior, current = self.pending
        post = next_item if adjacent(current, next_item) else None
        self.clips.append(save_clip(self.root, self.cfg, prior, current, post))
        while len(self.clips) > CLIPS_KEPT:
            oldest = self.clips.popleft()
            for key in ("iq", "meta"):
                (self.root/oldest[key]).unlink(missing_ok=True)
        self.pending = None

    def handle(self, message):
        row, payload = decode(message)
        item = row, pmt.to_python(payload)
        self.count += 1
        self.states[row["state"]] += 1
        self.quality[row["quality"]] += 1
        self.last = row
        if self.pending:
            self.finish_clip(item)
        if row["action"]:
            self.transitions.append(row)
            if row["action"] == "raise":
                pre = self.previous if adjacent(self.previous, item) else None
                self.pending = pre, item
        now = time.monotonic()
        if now >= self.next_report or row["action"]:
            self.next_report = now+1
            self.report()
        self.previous = item

    def stop(self):
        if self.pending:
            self.finish_clip(None)
        self.report()
        return True
''')

# 3. Input selection, command line, and the shared GRC profile.
unified = _install_module("_fm_full_unified", r'''"""Run profile and native source for the complete FM pipeline."""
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

import _fm_full_lab as lab
import _fm_full_live as live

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
''')


if __name__ == '__main__':
    # 4. Embedded Python wrappers and the flowgraph generated by grcc.
    _sys.modules['fm_pipeline_full_full_support'] = _sys.modules[__name__]
    _install_module("fm_pipeline_full_archive_live", r'''from gnuradio import gr
import numpy as np
import pmt


class blk(gr.basic_block):
    def __new__(cls, runtime=False):
        # GRC probes only the signatures before loading embedded modules.
        if runtime:
            from fm_pipeline_full_full_support import live
            return live.ArchiveLive()
        return super().__new__(cls)

    def __init__(self, runtime=False):
        super().__init__('06 · Continuous report and SigMF clips', in_sig=[], out_sig=[])
        self.message_port_register_in(pmt.intern('decisions'))
''')
    _install_module("fm_pipeline_full_evaluate_live", r'''from gnuradio import gr
import numpy as np
import pmt


class blk(gr.basic_block):
    def __new__(cls, runtime=False):
        # GRC probes only the signatures before loading embedded modules.
        if runtime:
            from fm_pipeline_full_full_support import live
            return live.RulesLive(publish=True)
        return super().__new__(cls)

    def __init__(self, runtime=False):
        super().__init__('05 · Rule evaluation and simulated alerts', in_sig=[], out_sig=[])
        self.message_port_register_in(pmt.intern('windows'))
        self.message_port_register_out(pmt.intern('decisions'))
''')
    _install_module("fm_pipeline_full_measure_live", r'''from gnuradio import gr
import numpy as np
import pmt


class blk(gr.sync_block):
    def __new__(cls, runtime=False):
        # GRC probes only the signatures before loading embedded modules.
        if runtime:
            from fm_pipeline_full_full_support import live
            return live.MeasureLive(publish=True, include_iq=True)
        return super().__new__(cls)

    def __init__(self, runtime=False):
        super().__init__('04 · Windowed measurands', in_sig=[(np.float32, 8000), (np.float32, 8000), (np.complex64, 8000)], out_sig=[np.float32])
        self.message_port_register_out(pmt.intern('windows'))
''')
    _install_module("fm_pipeline_full_selected_source", r'''from gnuradio import gr
import numpy as np


class blk(gr.sync_block):
    """One native source, selected with --real, --synth, or --database."""

    def __new__(cls, cfg=None):
        # GRC calls blk() without arguments to inspect ports. It does not open hardware while editing.
        # At runtime, the factory returns a native hierarchical block rather than a Python IQ loop.
        if cfg is not None:
            from fm_pipeline_full_full_support import unified
            return unified.Source(cfg)
        return super().__new__(cls)

    def __init__(self, cfg=None):
        super().__init__("01 · Soapy RX or SigMF replay", in_sig=None, out_sig=[np.complex64])
''')
    _install_module("fm_pipeline_full_track_live", r'''from gnuradio import gr
import numpy as np
import pmt


class blk(gr.sync_block):
    def __new__(cls, runtime=False):
        # GRC probes only the signatures before loading embedded modules.
        if runtime:
            from fm_pipeline_full_full_support import live
            return live.TrackLive()
        return super().__new__(cls)

    def __init__(self, runtime=False):
        super().__init__('02 · NCO tracking', in_sig=[(np.complex64, 8000)], out_sig=[(np.complex64, 8000)])
''')
    #!/usr/bin/env python3
    # -*- coding: utf-8 -*-

    #
    # SPDX-License-Identifier: GPL-3.0
    #
    # GNU Radio Python Flow Graph
    # Title: FM · Complete pipeline
    # Description: Continuous pipeline from input IQ to archived evidence.
    # GNU Radio version: 3.10.12.0

    from PyQt5 import Qt
    from gnuradio import qtgui
    from gnuradio import analog
    import math
    from gnuradio import blocks
    from gnuradio import filter
    from gnuradio.filter import firdes
    import fm_pipeline_full_archive_live as archive_live  # embedded python block
    import fm_pipeline_full_evaluate_live as evaluate_live  # embedded python block
    import fm_pipeline_full_full_support as full_support  # embedded python module
    import fm_pipeline_full_measure_live as measure_live  # embedded python block
    import fm_pipeline_full_selected_source as selected_source  # embedded python block
    import fm_pipeline_full_track_live as track_live  # embedded python block
    from gnuradio.fft import window
    import sip
    import threading
    from gnuradio import gr
    from gnuradio.filter import firdes
    from gnuradio.fft import window
    import sys
    import signal
    from argparse import ArgumentParser
    from gnuradio.eng_arg import eng_float, intx
    from gnuradio import eng_notation




    class fm_pipeline_full(gr.top_block, Qt.QWidget):

        def __init__(self):
            gr.top_block.__init__(self, "FM · Complete pipeline", catch_exceptions=True)
            Qt.QWidget.__init__(self)
            self.setWindowTitle("FM · Complete pipeline")
            qtgui.util.check_set_qss()
            try:
                self.setWindowIcon(Qt.QIcon.fromTheme('gnuradio-grc'))
            except BaseException as exc:
                print(f"Qt GUI: Could not set Icon: {str(exc)}", file=sys.stderr)
            self.top_scroll_layout = Qt.QVBoxLayout()
            self.setLayout(self.top_scroll_layout)
            self.top_scroll = Qt.QScrollArea()
            self.top_scroll.setFrameStyle(Qt.QFrame.NoFrame)
            self.top_scroll_layout.addWidget(self.top_scroll)
            self.top_scroll.setWidgetResizable(True)
            self.top_widget = Qt.QWidget()
            self.top_scroll.setWidget(self.top_widget)
            self.top_layout = Qt.QVBoxLayout(self.top_widget)
            self.top_grid_layout = Qt.QGridLayout()
            self.top_layout.addLayout(self.top_grid_layout)

            self.settings = Qt.QSettings("gnuradio/flowgraphs", "fm_pipeline_full")

            try:
                geometry = self.settings.value("geometry")
                if geometry:
                    self.restoreGeometry(geometry)
            except BaseException as exc:
                print(f"Qt GUI: Could not restore geometry: {str(exc)}", file=sys.stderr)
            self.flowgraph_started = threading.Event()

            ##################################################
            # Variables
            ##################################################
            self.cfg = cfg = full_support.unified.graph_config()
            self.iq_image = iq_image = full_support.lab.iq_coeff(complex(cfg['iq_image_real'], cfg['iq_image_imag']))
            self.rate_wide = rate_wide = cfg['sample_rate']
            self.rate_channel = rate_channel = full_support.lab.CHANNEL_RATE
            self.offset_hz = offset_hz = cfg['station_hz']-cfg['center_hz']
            self.iq_scale = iq_scale = 1.0/(1.0-abs(iq_image)**2)

            ##################################################
            # Blocks
            ##################################################

            self.views = Qt.QTabWidget()
            self.views_widget_0 = Qt.QWidget()
            self.views_layout_0 = Qt.QBoxLayout(Qt.QBoxLayout.TopToBottom, self.views_widget_0)
            self.views_grid_layout_0 = Qt.QGridLayout()
            self.views_layout_0.addLayout(self.views_grid_layout_0)
            self.views.addTab(self.views_widget_0, 'Wideband')
            self.views_widget_1 = Qt.QWidget()
            self.views_layout_1 = Qt.QBoxLayout(Qt.QBoxLayout.TopToBottom, self.views_widget_1)
            self.views_grid_layout_1 = Qt.QGridLayout()
            self.views_layout_1.addLayout(self.views_grid_layout_1)
            self.views.addTab(self.views_widget_1, 'FM channel')
            self.views_widget_2 = Qt.QWidget()
            self.views_layout_2 = Qt.QBoxLayout(Qt.QBoxLayout.TopToBottom, self.views_widget_2)
            self.views_grid_layout_2 = Qt.QGridLayout()
            self.views_layout_2.addLayout(self.views_grid_layout_2)
            self.views.addTab(self.views_widget_2, 'MPX and audio')
            self.views_widget_3 = Qt.QWidget()
            self.views_layout_3 = Qt.QBoxLayout(Qt.QBoxLayout.TopToBottom, self.views_widget_3)
            self.views_grid_layout_3 = Qt.QGridLayout()
            self.views_layout_3.addLayout(self.views_grid_layout_3)
            self.views.addTab(self.views_widget_3, 'Measurands')
            self.top_layout.addWidget(self.views)
            self.wide_sum_20ms = blocks.integrate_ff((rate_wide//50000), 1)
            self.wide_sum_1000 = blocks.integrate_ff(1000, 1)
            self.wide_mean = blocks.multiply_const_ff(50/rate_wide, 1)
            self.wide_mag2 = blocks.complex_to_mag_squared(1)
            self.wide_level = qtgui.time_sink_f(
                100, #size
                50, #samp_rate
                'Raw IQ digital power', #name
                1, #number of inputs
                None # parent
            )
            self.wide_level.set_update_time(0.10)
            self.wide_level.set_y_axis(0, 2)

            self.wide_level.set_y_label('Amplitude', 'rel.')

            self.wide_level.enable_tags(True)
            self.wide_level.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
            self.wide_level.enable_autoscale(False)
            self.wide_level.enable_grid(True)
            self.wide_level.enable_axis_labels(True)
            self.wide_level.enable_control_panel(False)
            self.wide_level.enable_stem_plot(False)


            labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
                'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
            widths = [1, 1, 1, 1, 1,
                1, 1, 1, 1, 1]
            colors = ['blue', 'red', 'green', 'black', 'cyan',
                'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
            alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
                1.0, 1.0, 1.0, 1.0, 1.0]
            styles = [1, 1, 1, 1, 1,
                1, 1, 1, 1, 1]
            markers = [-1, -1, -1, -1, -1,
                -1, -1, -1, -1, -1]


            for i in range(1):
                if len(labels[i]) == 0:
                    self.wide_level.set_line_label(i, "Data {0}".format(i))
                else:
                    self.wide_level.set_line_label(i, labels[i])
                self.wide_level.set_line_width(i, widths[i])
                self.wide_level.set_line_color(i, colors[i])
                self.wide_level.set_line_style(i, styles[i])
                self.wide_level.set_line_marker(i, markers[i])
                self.wide_level.set_line_alpha(i, alphas[i])

            self._wide_level_win = sip.wrapinstance(self.wide_level.qwidget(), Qt.QWidget)
            self.views_grid_layout_0.addWidget(self._wide_level_win, 1, 0, 1, 1)
            for r in range(1, 2):
                self.views_grid_layout_0.setRowStretch(r, 1)
            for c in range(0, 1):
                self.views_grid_layout_0.setColumnStretch(c, 1)
            self.wide_fft = qtgui.freq_sink_c(
                8192, #size
                window.WIN_BLACKMAN_hARRIS, #wintype
                cfg['center_hz'], #fc
                rate_wide, #bw
                'Wideband spectrum · DC and I/Q image', #name
                2,
                None # parent
            )
            self.wide_fft.set_update_time(0.10)
            self.wide_fft.set_y_axis((-120), 0)
            self.wide_fft.set_y_label('Relative Gain', 'dB')
            self.wide_fft.set_trigger_mode(qtgui.TRIG_MODE_FREE, 0.0, 0, "")
            self.wide_fft.enable_autoscale(False)
            self.wide_fft.enable_grid(True)
            self.wide_fft.set_fft_average(0.2)
            self.wide_fft.enable_axis_labels(True)
            self.wide_fft.enable_control_panel(False)
            self.wide_fft.set_fft_window_normalized(False)



            labels = ['Raw IQ', 'After DC and I/Q correction', '', '', '',
                '', '', '', '', '']
            widths = [1, 1, 1, 1, 1,
                1, 1, 1, 1, 1]
            colors = ["blue", "red", "green", "black", "cyan",
                "magenta", "yellow", "dark red", "dark green", "dark blue"]
            alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
                1.0, 1.0, 1.0, 1.0, 1.0]

            for i in range(2):
                if len(labels[i]) == 0:
                    self.wide_fft.set_line_label(i, "Data {0}".format(i))
                else:
                    self.wide_fft.set_line_label(i, labels[i])
                self.wide_fft.set_line_width(i, widths[i])
                self.wide_fft.set_line_color(i, colors[i])
                self.wide_fft.set_line_alpha(i, alphas[i])

            self._wide_fft_win = sip.wrapinstance(self.wide_fft.qwidget(), Qt.QWidget)
            self.views_grid_layout_0.addWidget(self._wide_fft_win, 0, 0, 1, 1)
            for r in range(0, 1):
                self.views_grid_layout_0.setRowStretch(r, 1)
            for c in range(0, 1):
                self.views_grid_layout_0.setColumnStretch(c, 1)
            # Subtract the I/Q image with the conjugate branch.
            self.weight_image = blocks.multiply_const_cc(-iq_image*iq_scale, 1)
            # First DDC and decimation to the intermediate rate.
            self.tune_to_channel = filter.freq_xlating_fir_filter_ccf((rate_wide//full_support.live.TUNE_RATE), firdes.low_pass_2(1.0,rate_wide,450e3,350e3,55,window.WIN_KAISER), offset_hz, rate_wide)
            self.tracking_input = blocks.stream_to_vector(gr.sizeof_gr_complex*1, full_support.lab.WINDOW)
            self.track_live = track_live.blk(runtime=True)
            # Acquire exactly one source at its nominal sample rate.
            self.selected_source = selected_source.blk(cfg=cfg)
            # Remove DC before translating the selected station to baseband.
            self.remove_dc_spike = blocks.correctiq()
            self.peak_over_time = qtgui.time_sink_f(
                100, #size
                50, #samp_rate
                'Peak deviation per window · NaN if invalid', #name
                1, #number of inputs
                None # parent
            )
            self.peak_over_time.set_update_time(0.10)
            self.peak_over_time.set_y_axis(0, 185)

            self.peak_over_time.set_y_label('Amplitude', 'kHz')

            self.peak_over_time.enable_tags(True)
            self.peak_over_time.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
            self.peak_over_time.enable_autoscale(False)
            self.peak_over_time.enable_grid(True)
            self.peak_over_time.enable_axis_labels(True)
            self.peak_over_time.enable_control_panel(False)
            self.peak_over_time.enable_stem_plot(False)


            labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
                'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
            widths = [1, 1, 1, 1, 1,
                1, 1, 1, 1, 1]
            colors = ['blue', 'red', 'green', 'black', 'cyan',
                'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
            alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
                1.0, 1.0, 1.0, 1.0, 1.0]
            styles = [1, 1, 1, 1, 1,
                1, 1, 1, 1, 1]
            markers = [-1, -1, -1, -1, -1,
                -1, -1, -1, -1, -1]


            for i in range(1):
                if len(labels[i]) == 0:
                    self.peak_over_time.set_line_label(i, "Data {0}".format(i))
                else:
                    self.peak_over_time.set_line_label(i, labels[i])
                self.peak_over_time.set_line_width(i, widths[i])
                self.peak_over_time.set_line_color(i, colors[i])
                self.peak_over_time.set_line_style(i, styles[i])
                self.peak_over_time.set_line_marker(i, markers[i])
                self.peak_over_time.set_line_alpha(i, alphas[i])

            self._peak_over_time_win = sip.wrapinstance(self.peak_over_time.qwidget(), Qt.QWidget)
            self.views_grid_layout_3.addWidget(self._peak_over_time_win, 0, 0, 1, 1)
            for r in range(0, 1):
                self.views_grid_layout_3.setRowStretch(r, 1)
            for c in range(0, 1):
                self.views_grid_layout_3.setColumnStretch(c, 1)
            self.normalize_audio = blocks.multiply_const_ff(1.0/75000, 1)
            self.mpx_windows = blocks.stream_to_vector(gr.sizeof_float*1, full_support.lab.WINDOW)
            self.mpx_fft = qtgui.freq_sink_f(
                4096, #size
                window.WIN_BLACKMAN_hARRIS, #wintype
                0, #fc
                rate_channel, #bw
                'MPX spectrum · 19 kHz pilot and 57 kHz band', #name
                1,
                None # parent
            )
            self.mpx_fft.set_update_time(0.10)
            self.mpx_fft.set_y_axis((-140), 10)
            self.mpx_fft.set_y_label('Relative Gain', 'dB')
            self.mpx_fft.set_trigger_mode(qtgui.TRIG_MODE_FREE, 0.0, 0, "")
            self.mpx_fft.enable_autoscale(True)
            self.mpx_fft.enable_grid(True)
            self.mpx_fft.set_fft_average(0.2)
            self.mpx_fft.enable_axis_labels(True)
            self.mpx_fft.enable_control_panel(False)
            self.mpx_fft.set_fft_window_normalized(False)


            self.mpx_fft.set_plot_pos_half(not False)

            labels = ['', '', '', '', '',
                '', '', '', '', '']
            widths = [1, 1, 1, 1, 1,
                1, 1, 1, 1, 1]
            colors = ["blue", "red", "green", "black", "cyan",
                "magenta", "yellow", "dark red", "dark green", "dark blue"]
            alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
                1.0, 1.0, 1.0, 1.0, 1.0]

            for i in range(1):
                if len(labels[i]) == 0:
                    self.mpx_fft.set_line_label(i, "Data {0}".format(i))
                else:
                    self.mpx_fft.set_line_label(i, labels[i])
                self.mpx_fft.set_line_width(i, widths[i])
                self.mpx_fft.set_line_color(i, colors[i])
                self.mpx_fft.set_line_alpha(i, alphas[i])

            self._mpx_fft_win = sip.wrapinstance(self.mpx_fft.qwidget(), Qt.QWidget)
            self.views_grid_layout_2.addWidget(self._mpx_fft_win, 0, 0, 1, 1)
            for r in range(0, 1):
                self.views_grid_layout_2.setRowStretch(r, 1)
            for c in range(0, 1):
                self.views_grid_layout_2.setColumnStretch(c, 1)
            self.mono_filter = filter.fir_filter_fff(
                8,
                firdes.low_pass(
                    1,
                    rate_channel,
                    15e3,
                    3e3,
                    window.WIN_HAMMING,
                    6.76))
            self.mono_deemphasis = analog.fm_deemph(fs=50e3, tau=(75e-6))
            # Compute measurands on 8,000-sample windows aligned with channel IQ.
            self.measure_live = measure_live.blk(runtime=True)
            self.make_image = blocks.conjugate_cc()
            self.iq_power_windows = blocks.complex_to_mag_squared(full_support.lab.WINDOW)
            self.iq_image_cancelled = blocks.add_vcc(1)
            # Scale the FM discriminator to instantaneous deviation in Hz.
            self.fm_to_mpx = analog.quadrature_demod_cf((rate_channel/(2*math.pi)))
            # Persistence, hysteresis, and simulated alerts.
            self.evaluate_live = evaluate_live.blk(runtime=True)
            self.direct_iq = blocks.multiply_const_cc(iq_scale, 1)
            self.dc_bypass = blocks.selector(gr.sizeof_gr_complex*1,int(cfg['remove_dc']),0)
            self.dc_bypass.set_enabled(True)
            self.channel_stream = blocks.vector_to_stream(gr.sizeof_gr_complex*1, full_support.lab.WINDOW)
            # Channel filter and final 400 kS/s output.
            self.channel_select = filter.fir_filter_ccf(
                5,
                firdes.low_pass(
                    1,
                    full_support.live.TUNE_RATE,
                    115e3,
                    30e3,
                    window.WIN_KAISER,
                    6.76))
            self.channel_fft = qtgui.freq_sink_c(
                4096, #size
                window.WIN_BLACKMAN_hARRIS, #wintype
                cfg['station_hz'], #fc
                rate_channel, #bw
                'Main channel spectrum', #name
                1,
                None # parent
            )
            self.channel_fft.set_update_time(0.10)
            self.channel_fft.set_y_axis((-140), 10)
            self.channel_fft.set_y_label('Relative Gain', 'dB')
            self.channel_fft.set_trigger_mode(qtgui.TRIG_MODE_FREE, 0.0, 0, "")
            self.channel_fft.enable_autoscale(True)
            self.channel_fft.enable_grid(True)
            self.channel_fft.set_fft_average(0.2)
            self.channel_fft.enable_axis_labels(True)
            self.channel_fft.enable_control_panel(False)
            self.channel_fft.set_fft_window_normalized(False)



            labels = ['', '', '', '', '',
                '', '', '', '', '']
            widths = [1, 1, 1, 1, 1,
                1, 1, 1, 1, 1]
            colors = ["blue", "red", "green", "black", "cyan",
                "magenta", "yellow", "dark red", "dark green", "dark blue"]
            alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
                1.0, 1.0, 1.0, 1.0, 1.0]

            for i in range(1):
                if len(labels[i]) == 0:
                    self.channel_fft.set_line_label(i, "Data {0}".format(i))
                else:
                    self.channel_fft.set_line_label(i, labels[i])
                self.channel_fft.set_line_width(i, widths[i])
                self.channel_fft.set_line_color(i, colors[i])
                self.channel_fft.set_line_alpha(i, alphas[i])

            self._channel_fft_win = sip.wrapinstance(self.channel_fft.qwidget(), Qt.QWidget)
            self.views_grid_layout_1.addWidget(self._channel_fft_win, 0, 0, 1, 1)
            for r in range(0, 1):
                self.views_grid_layout_1.setRowStretch(r, 1)
            for c in range(0, 1):
                self.views_grid_layout_1.setColumnStretch(c, 1)
            self.audio_preview = qtgui.time_sink_f(
                1024, #size
                50000, #samp_rate
                'Mono audio · time domain', #name
                1, #number of inputs
                None # parent
            )
            self.audio_preview.set_update_time(0.10)
            self.audio_preview.set_y_axis(-1, 1)

            self.audio_preview.set_y_label('Amplitude', 'rel.')

            self.audio_preview.enable_tags(True)
            self.audio_preview.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
            self.audio_preview.enable_autoscale(False)
            self.audio_preview.enable_grid(True)
            self.audio_preview.enable_axis_labels(True)
            self.audio_preview.enable_control_panel(False)
            self.audio_preview.enable_stem_plot(False)


            labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
                'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
            widths = [1, 1, 1, 1, 1,
                1, 1, 1, 1, 1]
            colors = ['blue', 'red', 'green', 'black', 'cyan',
                'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
            alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
                1.0, 1.0, 1.0, 1.0, 1.0]
            styles = [1, 1, 1, 1, 1,
                1, 1, 1, 1, 1]
            markers = [-1, -1, -1, -1, -1,
                -1, -1, -1, -1, -1]


            for i in range(1):
                if len(labels[i]) == 0:
                    self.audio_preview.set_line_label(i, "Data {0}".format(i))
                else:
                    self.audio_preview.set_line_label(i, labels[i])
                self.audio_preview.set_line_width(i, widths[i])
                self.audio_preview.set_line_color(i, colors[i])
                self.audio_preview.set_line_style(i, styles[i])
                self.audio_preview.set_line_marker(i, markers[i])
                self.audio_preview.set_line_alpha(i, alphas[i])

            self._audio_preview_win = sip.wrapinstance(self.audio_preview.qwidget(), Qt.QWidget)
            self.views_grid_layout_2.addWidget(self._audio_preview_win, 1, 0, 1, 1)
            for r in range(1, 2):
                self.views_grid_layout_2.setRowStretch(r, 1)
            for c in range(0, 1):
                self.views_grid_layout_2.setColumnStretch(c, 1)
            # Continuous reporting with bounded SigMF evidence per session.
            self.archive_live = archive_live.blk(runtime=True)


            ##################################################
            # Connections
            ##################################################
            self.msg_connect((self.evaluate_live, 'decisions'), (self.archive_live, 'decisions'))
            self.msg_connect((self.measure_live, 'windows'), (self.evaluate_live, 'windows'))
            self.connect((self.channel_select, 0), (self.tracking_input, 0))
            self.connect((self.channel_stream, 0), (self.channel_fft, 0))
            self.connect((self.channel_stream, 0), (self.fm_to_mpx, 0))
            self.connect((self.dc_bypass, 0), (self.direct_iq, 0))
            self.connect((self.dc_bypass, 0), (self.make_image, 0))
            self.connect((self.direct_iq, 0), (self.iq_image_cancelled, 0))
            self.connect((self.fm_to_mpx, 0), (self.mono_filter, 0))
            self.connect((self.fm_to_mpx, 0), (self.mpx_fft, 0))
            self.connect((self.fm_to_mpx, 0), (self.mpx_windows, 0))
            self.connect((self.iq_image_cancelled, 0), (self.tune_to_channel, 0))
            self.connect((self.iq_image_cancelled, 0), (self.wide_fft, 1))
            self.connect((self.iq_power_windows, 0), (self.measure_live, 1))
            self.connect((self.make_image, 0), (self.weight_image, 0))
            self.connect((self.measure_live, 0), (self.peak_over_time, 0))
            self.connect((self.mono_deemphasis, 0), (self.normalize_audio, 0))
            self.connect((self.mono_filter, 0), (self.mono_deemphasis, 0))
            self.connect((self.mpx_windows, 0), (self.measure_live, 0))
            self.connect((self.normalize_audio, 0), (self.audio_preview, 0))
            self.connect((self.remove_dc_spike, 0), (self.dc_bypass, 1))
            self.connect((self.selected_source, 0), (self.dc_bypass, 0))
            self.connect((self.selected_source, 0), (self.remove_dc_spike, 0))
            self.connect((self.selected_source, 0), (self.wide_fft, 0))
            self.connect((self.selected_source, 0), (self.wide_mag2, 0))
            self.connect((self.track_live, 0), (self.channel_stream, 0))
            self.connect((self.track_live, 0), (self.iq_power_windows, 0))
            self.connect((self.track_live, 0), (self.measure_live, 2))
            self.connect((self.tracking_input, 0), (self.track_live, 0))
            self.connect((self.tune_to_channel, 0), (self.channel_select, 0))
            self.connect((self.weight_image, 0), (self.iq_image_cancelled, 1))
            self.connect((self.wide_mag2, 0), (self.wide_sum_1000, 0))
            self.connect((self.wide_mean, 0), (self.wide_level, 0))
            self.connect((self.wide_sum_1000, 0), (self.wide_sum_20ms, 0))
            self.connect((self.wide_sum_20ms, 0), (self.wide_mean, 0))


        def closeEvent(self, event):
            self.settings = Qt.QSettings("gnuradio/flowgraphs", "fm_pipeline_full")
            self.settings.setValue("geometry", self.saveGeometry())
            self.stop()
            self.wait()

            event.accept()

        def get_cfg(self):
            return self.cfg

        def set_cfg(self, cfg):
            self.cfg = cfg
            self.set_rate_wide(self.cfg['sample_rate'])
            self.set_offset_hz(self.cfg['station_hz']-self.cfg['center_hz'])
            self.set_iq_image(full_support.lab.iq_coeff(complex(self.cfg['iq_image_real'], self.cfg['iq_image_imag'])))
            self.dc_bypass.set_input_index(int(self.cfg['remove_dc']))
            self.wide_fft.set_frequency_range(self.cfg['center_hz'], self.rate_wide)
            self.channel_fft.set_frequency_range(self.cfg['station_hz'], self.rate_channel)

        def get_iq_image(self):
            return self.iq_image

        def set_iq_image(self, iq_image):
            self.iq_image = iq_image
            self.set_iq_scale(1.0/(1.0-abs(self.iq_image)**2))
            self.weight_image.set_k(-self.iq_image*self.iq_scale)

        def get_rate_wide(self):
            return self.rate_wide

        def set_rate_wide(self, rate_wide):
            self.rate_wide = rate_wide
            self.wide_fft.set_frequency_range(self.cfg['center_hz'], self.rate_wide)
            self.wide_mean.set_k(50/self.rate_wide)
            self.tune_to_channel.set_taps(firdes.low_pass_2(1.0,self.rate_wide,450e3,350e3,55,window.WIN_KAISER))

        def get_rate_channel(self):
            return self.rate_channel

        def set_rate_channel(self, rate_channel):
            self.rate_channel = rate_channel
            self.channel_fft.set_frequency_range(self.cfg['station_hz'], self.rate_channel)
            self.fm_to_mpx.set_gain((self.rate_channel/(2*math.pi)))
            self.mpx_fft.set_frequency_range(0, self.rate_channel)
            self.mono_filter.set_taps(firdes.low_pass(1, self.rate_channel, 15e3, 3e3, window.WIN_HAMMING, 6.76))

        def get_offset_hz(self):
            return self.offset_hz

        def set_offset_hz(self, offset_hz):
            self.offset_hz = offset_hz
            self.tune_to_channel.set_center_freq(self.offset_hz)

        def get_iq_scale(self):
            return self.iq_scale

        def set_iq_scale(self, iq_scale):
            self.iq_scale = iq_scale
            self.direct_iq.set_k(self.iq_scale)
            self.weight_image.set_k(-self.iq_image*self.iq_scale)




    def main(top_block_cls=fm_pipeline_full, options=None):

        qapp = Qt.QApplication(sys.argv)

        tb = top_block_cls()

        tb.start()
        tb.flowgraph_started.set()

        tb.show()

        def sig_handler(sig=None, frame=None):
            tb.stop()
            tb.wait()

            Qt.QApplication.quit()

        signal.signal(signal.SIGINT, sig_handler)
        signal.signal(signal.SIGTERM, sig_handler)

        timer = Qt.QTimer()
        timer.start(500)
        timer.timeout.connect(lambda: None)

        qapp.exec_()


    unified.cli(main)

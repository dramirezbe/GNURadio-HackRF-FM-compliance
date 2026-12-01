"""File contracts and small DSP/policy functions shared by the GRC laboratory."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil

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
    track=True, lna_db=16, vga_db=16, analog_bandwidth_hz=5_000_000,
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


def line(file, row):
    file.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def rows(path):
    with path.open() as f:
        return [json.loads(r) for r in f]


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


def acquisition_summary():
    cfg = config()
    p = run_path("wide.c64")
    a = np.memmap(p, dtype="<c8", mode="r")
    count, power, dc, nonfinite, edge_count = len(a), 0.0, 0j, 0, 0
    for start in range(0, count, 1_000_000):
        x = a[start:start+1_000_000]
        finite = np.isfinite(x)
        nonfinite += int(np.count_nonzero(~finite))
        x = x[finite]
        power += float(np.sum(np.abs(x)**2, dtype=np.float64))
        dc += complex(np.sum(x, dtype=np.complex128))
        edge_count += int(np.count_nonzero(
            (np.abs(x.real) >= 127/128) | (np.abs(x.imag) >= 127/128)))
    good = count - nonfinite
    expected = (round(cfg["seconds"]*cfg["sample_rate"]) if cfg["source"] == "hackrf"
                else run_path("source.sigmf-data").stat().st_size//2)
    if count != expected or not good or not run_path("wide_power.f32").stat().st_size:
        raise ValueError(f"Incomplete capture: {count} of {expected} samples.")
    dump(run_path("acquisition.json"), dict(
        source=cfg["source"], samples=count, sample_rate=cfg["sample_rate"],
        center_hz=cfg["center_hz"], nonfinite=nonfinite, power_digital=power/good,
        dc_i=dc.real/good, dc_q=dc.imag/good, near_full_scale_ratio=edge_count/good,
        overflows="not measured", calibration="not available",
        source_meta_sha256=(digest(run_path("source.sigmf-meta"))
                            if run_path("source.sigmf-meta").exists() else None),
        source_iq_sha256=(digest(run_path("source.sigmf-data"))
                          if run_path("source.sigmf-data").exists() else None),
        wide_sha256=digest(p)))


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


def archive(decisions):
    final = run_path("archive")
    if final.exists():
        raise FileExistsError("The evidence archive will not be overwritten. Start a new run.")
    if not decisions:
        raise ValueError("No windows to archive.")
    cfg = config()
    size = run_path("channel.c64").stat().st_size
    if size % 8 or any(r["sample_start"] < 0 or
                         r["sample_start"] + r["sample_count"] > size//8 for r in decisions):
        raise ValueError("The evidence IQ does not match the decision sample indices.")
    root = run_path("archive.partial")
    root.mkdir(exist_ok=False)
    x = np.memmap(run_path("channel.c64"), dtype="<c8", mode="r")
    events = []
    for r in decisions:
        if r["action"] != "raise":
            continue
        stem = r["event_id"]
        if stem != event_key(cfg["run_id"], r["window"], "raise"):
            raise ValueError("Invalid event ID.")
        idx, n = r["sample_start"], r["sample_count"]
        left, right = max(0, idx-WINDOW), min(len(x), idx+n+WINDOW)
        data = root/f"{stem}.sigmf-data"
        meta = root/f"{stem}.sigmf-meta"
        x[left:right].tofile(data)
        md = sigmf_meta("cf32_le", CHANNEL_RATE, cfg["station_hz"],
                        "Laboratory excerpt of tracked channel IQ. Not calibrated.",
                        **{"core:sha512": digest(data, "sha512")})
        md["annotations"] = [{"core:sample_start": idx-left, "core:sample_count": n,
                              "core:label": "simulated deviation alert"}]
        dump(meta, md)
        events.append(dict(id=stem, sample_start_in_channel=left, sample_count=right-left,
                           window=r["window"], pre_samples=idx-left,
                           post_samples=right-idx-n, iq=data.name, metadata=meta.name))
    for name in ("run.json", "acquisition.json", "preprocess.json", "source.sigmf-meta", "truth.json",
                 "tracking.ndjson", "measurands.ndjson", "decisions.ndjson"):
        source = run_path(name)
        if source.exists():
            shutil.copyfile(source, root/name)
    dump(root/"report.json", dict(
        run_id=cfg["run_id"], source=cfg["source"], window_count=len(decisions), states=dict(
            Counter(r["state"] for r in decisions)), rules=RULE, events=events,
        channel_iq_sha256=digest(run_path("channel.c64")),
        simulated=True, legal_eligible=False))
    with (root/"SHA256SUMS").open("x") as f:
        for file in sorted(root.iterdir()):
            if file.name != "SHA256SUMS":
                f.write(f"{digest(file)}  {file.name}\n")
    root.rename(final)

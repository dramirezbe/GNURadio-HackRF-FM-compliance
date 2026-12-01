"""Continuous FM blocks. The live stream never passes through intermediate files."""
from collections import Counter, deque
from datetime import datetime, timezone
import json
import time
import uuid

from gnuradio import gr
import numpy as np
import pmt

import fm_lab as lab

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

"""GNU Radio Embedded Python implementations. GRC wrappers are in grc/."""
import json

from gnuradio import gr
import numpy as np

import fm_lab as lab


class Track(gr.sync_block):
    """One-block-delayed, slew-limited correction for the channel IQ."""

    def __init__(self):
        super().__init__("Windowed FM tracking", [(np.complex64, lab.WINDOW)],
                         [(np.complex64, lab.WINDOW)])
        self.t = np.arange(lab.WINDOW)
        self.k = 2*np.pi/lab.CHANNEL_RATE

    def start(self):
        self.output = lab.run_path("tracking.ndjson").open("w")
        self.enabled = lab.config()["track"]
        self.offset, self.phase, self.index = 0.0, 0.0, 0
        return True

    def stop(self):
        self.output.close()
        return True

    def work(self, inputs, outputs):
        source, destination = inputs[0], outputs[0]
        for x, y in zip(source, destination):
            applied = self.offset
            np.multiply(x, np.exp(-1j*(self.phase+self.k*applied*self.t)), out=y)
            self.phase = (self.phase + self.k*applied*lab.WINDOW) % (2*np.pi)
            usable = np.isfinite(x).all() and np.mean(np.abs(x)**2) >= lab.TRACK_MIN_POWER
            estimate = None
            if usable:
                delta = np.angle(x[1:]*np.conj(x[:-1]))
                estimate = float(np.mean(delta, dtype=np.float64)/self.k)
            in_range = estimate is not None and abs(estimate) <= 2500
            if self.enabled and in_range:
                self.offset += float(np.clip(0.25*(estimate-self.offset), -100, 100))
            status = ("disabled" if not self.enabled else
                      "updated" if in_range else "hold_low_quality" if not usable else "hold_out_of_range")
            lab.line(self.output, dict(window=self.index, sample_start=self.index*lab.WINDOW,
                                       estimate_hz=estimate, applied_hz=applied, status=status))
            self.index += 1
        return len(destination)


class Measure(gr.sync_block):
    def __init__(self):
        super().__init__("Per-window MPX measurements",
                         [(np.float32, lab.WINDOW), (np.float32, lab.WINDOW)], [])

    def start(self):
        self.output = lab.run_path("measurands.ndjson").open("w")
        self.index = 0
        return True

    def stop(self):
        self.output.close()
        return True

    def work(self, inputs, outputs):
        for mpx, power in zip(*inputs):
            lab.line(self.output, lab.measure(mpx, power, self.index))
            self.index += 1
        return len(inputs[0])


class JsonSink(gr.sync_block):
    """Read NDJSON incrementally, even across scheduler chunk boundaries."""

    def __init__(self, name):
        super().__init__(name, [np.uint8], [])

    def start(self):
        self.pending = b""
        self.failure = None
        return True

    def fail(self, exc):
        self.failure = str(exc)
        lab.run_path(self.error_name).write_text(self.failure + "\n")

    def work(self, inputs, outputs):
        chunk = inputs[0]
        try:
            *complete, self.pending = (self.pending+chunk.tobytes()).split(b"\n")
            for encoded in complete:
                self.consume(json.loads(encoded))
            if len(self.pending) > 65536:
                raise ValueError("NDJSON record is too long or has no newline.")
        except Exception as exc:
            self.fail(exc)
            return -1
        return len(chunk)

    def stop(self):
        if not self.failure:
            try:
                if self.pending:
                    raise ValueError("Incomplete final NDJSON record.")
                self.finish()
            except Exception as exc:
                self.fail(exc)
        return True


class Rules(JsonSink):
    error_name = "rules.error"

    def __init__(self):
        super().__init__("Local rule with persistence and hysteresis")

    def start(self):
        super().start()
        self.rule = lab.LabRule(lab.config()["run_id"])
        self.output = lab.run_path("decisions.ndjson").open("w")
        return True

    def consume(self, row):
        lab.line(self.output, self.rule.evaluate(row))

    def finish(self):
        if self.rule.next_window == 0:
            raise ValueError("No measurement records.")

    def stop(self):
        result = super().stop()
        self.output.close()
        return result


class Archive(JsonSink):
    error_name = "archive.error"

    def __init__(self):
        super().__init__("Local SigMF archive, report, and SHA-256")

    def start(self):
        super().start()
        self.decisions = []
        return True

    def consume(self, row):
        self.decisions.append(row)

    def finish(self):
        lab.archive(self.decisions)

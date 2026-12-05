#!/usr/bin/env python3
"""After building: uv run python tools/verify_deviation_card.py (no GUI display or HackRF)."""

from pathlib import Path
import os
import sys
from types import SimpleNamespace

import numpy as np
import pmt


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generated"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def window_message(window, samples, session, number, startup=False):
    window.session = session
    window.startup_left = int(startup)
    assert window._window(samples, number * len(samples)) is not None
    return pmt.to_python(window.recent_windows[-1])


def verify_distribution():
    from fm_demod_lib import WINDOW, Window
    from fm_records_join import _deviation

    window = Window()
    window.freq_mhz = 95.7
    edge = np.resize(np.array([-75_001.0, -75_000.0, 75_000.0, 75_001.0]), WINDOW)
    boundary = window_message(window, edge, 1, 1)
    assert boundary["over_75khz_count"] == WINDOW // 2
    assert boundary["hist_start_hz"] == -75_000 and sum(boundary["hist_counts"]) == WINDOW
    assert _deviation([boundary], 20, 20)["dev_over_75khz_pct"] == 50

    # Two different nonuniform windows give a pooled distribution with an asymmetric central interval.
    ramp = np.linspace(0, 1, WINDOW)
    a = 100_000 * ramp**2 - 15_000
    b = 85_000 * ramp**3 - 15_000
    cleaned = np.concatenate((a - a.mean(), b - b.mean()))
    samples = [window_message(window, a, 2, 2), window_message(window, b, 2, 3)]
    startup = window_message(window, edge, 2, 4, startup=True)
    result = _deviation([*samples, startup], 20, 20)
    assert _deviation([boundary, *samples, startup], 20, 20) == result
    lo, hi = np.percentile(cleaned, (0.5, 99.5))
    assert hi > -lo
    assert abs(result["dev_range_lo_hz"] - lo) <= 125
    assert abs(result["dev_range_hi_hz"] - hi) <= 125
    assert result["dev_valid_windows"] == 2 and result["dev_total_windows"] == 3
    assert result["dev_over_75khz_pct"] == 100 * np.mean(np.abs(cleaned) > 75_000)
    for invalid, cause in ((_deviation(samples, 19, 20), "low_margin"),
                           (_deviation([startup], 20, 20), "no_valid_windows")):
        assert invalid["dev_reason"] == cause and invalid["dev_session"] == 2
        assert all(invalid[key] is None for key in ("dev_range_lo_hz", "dev_range_hi_hz", "dev_over_75khz_pct"))
    print("PASS  pooled signed 99% range, exact ±75 kHz boundaries and invalid windows")


def verify_panel():
    from PyQt5.QtWidgets import QApplication
    from fm_demod import fm_demod
    from fm_full_panel import DeviationCard

    app = QApplication.instance() or QApplication([])
    demod = fm_demod(enabled=True, freq_mhz=95.7)
    core = demod.core
    _, freq, session = core.deviation_state()
    valid = dict(freq_mhz=freq, detection_fraction=1.0, dev_session=session, dev_status="ok",
                 dev_p99_hz=52_300.0, dev_range_lo_hz=-50_800.0, dev_range_hi_hz=53_400.0, dev_over_75khz_pct=0.02)
    payload = dict(block_index=0, records=[valid])
    card = DeviationCard(core.deviation_state, SimpleNamespace(latest=lambda: payload))

    def show(index, *rows):
        payload.update(block_index=index, records=list(rows))
        card.refresh()

    def numbers():
        return (card.p99.text(), card.central_range.text(), card.exceedance.text())

    card.refresh()
    assert numbers() == ("52.3 kHz (69.7%)", "-50800 to +53400 Hz", "0.02%"), numbers()
    core.set_freq_mhz(99.7)
    card.refresh()
    assert numbers() == ("—", "—", "—")
    core.set_freq_mhz(95.7)
    card.refresh()
    assert numbers() == ("—", "—", "—")  # An old record at 95.7 is still stale.
    _, _, session = core.deviation_state()
    show(1, dict(valid, dev_session=session, dev_over_75khz_pct=0.0))
    assert card.exceedance.text() == "0.00%", card.exceedance.text()
    show(2, dict(valid, dev_session=session, dev_over_75khz_pct=0.00001))
    assert card.exceedance.text() == "<0.01%", card.exceedance.text()
    show(3, dict(valid, dev_session=session, dev_status="invalid", dev_reason="low_margin"))
    assert "low signal margin" in card.status.text().lower() and numbers() == ("—", "—", "—")
    show(4)
    assert numbers() == ("—", "—", "—")
    core.set_enabled(False)
    show(5, dict(valid, dev_session=session))
    assert numbers() == ("—", "—", "—")
    card.close()
    app.processEvents()
    print("PASS  Qt card numbers, zero vs. unavailable, retune A→B→A and demod-off")


if __name__ == "__main__":
    verify_distribution()
    verify_panel()

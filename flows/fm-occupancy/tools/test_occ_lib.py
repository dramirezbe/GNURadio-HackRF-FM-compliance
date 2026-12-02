"""Unit tests for the occ_lib library, loaded from the embedded source of the stage graphs.

Run from the repository root: /usr/bin/python3 -m unittest -v flows/fm-occupancy/tools/test_occ_lib.py
"""
import ast
import json
import math
import os
import sys
import unittest

import numpy as np

import types  # noqa: E402

import yaml  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FLOW = os.path.dirname(HERE)
GRC = os.path.join(FLOW, "grc")
LIBRARY_GRAPH = os.path.join(GRC, "fm_occ04_measurands.grc")
EMBEDDING_GRAPHS = ("fm_occ03_channel_signal.grc", "fm_occ04_measurands.grc",
                    "fm_occ05_rule.grc", "fm_occ06_report.grc")

sys.path.insert(0, HERE)
from occ_testing import bandlimited_noise, psd_from_iq, synth_iq  # noqa: E402


def embedded_library_source(grc_path):
    """Source text of the occ_lib embedded module of a stage graph (read from the .grc)."""
    with open(grc_path, encoding="utf-8") as fh:
        doc = yaml.safe_load(fh)
    for block in doc["blocks"]:
        if block.get("id") == "epy_module" and block.get("name") == "occ_lib":
            return block["parameters"]["source_code"]
    raise KeyError("no occ_lib epy_module in %s" % grc_path)


def load_library(grc_path=LIBRARY_GRAPH):
    """The library as it runs: the occ_lib epy_module of a stage graph, executed as a module."""
    source = embedded_library_source(grc_path)
    module = types.ModuleType("occ_lib")
    exec(compile(source, grc_path + ":occ_lib", "exec"), module.__dict__)
    return module


L = load_library()


def _dumps(obj):
    return json.dumps(obj, allow_nan=False)


def _plan_entry(plan, freq_hz):
    for i, ch in enumerate(plan):
        if abs(ch["freq_hz"] - freq_hz) < 1:
            return i, ch
    raise KeyError(freq_hz)


def _rule_record(window, margins, floor_unreliable=False):
    return {"window": window, "margin_db": list(margins),
            "floor_unreliable": floor_unreliable, "floor_dbfs": -60.0}


class TestChannelPlan(unittest.TestCase):

    def test_span_has_81_channels_at_20msps(self):
        plan = L.channel_plan(98.1e6, 20e6, 8192, 8e6, 30e3)
        self.assertEqual(len(plan), 81)
        self.assertAlmostEqual(plan[0]["freq_hz"], 90.1e6)
        self.assertAlmostEqual(plan[-1]["freq_hz"], 106.1e6)
        freqs = [c["freq_hz"] for c in plan]
        self.assertEqual(freqs, sorted(freqs))

    def test_bins_match_frequency_definition(self):
        n, fs, fc = 8192, 20e6, 98.1e6
        df = fs / n
        plan = L.channel_plan(fc, fs, n, 8e6, 30e3)
        for ch in plan:
            k = np.arange(ch["bin_first"], ch["bin_last"] + 1)
            f = fc + (k - n // 2) * df
            self.assertTrue(np.all(np.abs(f - ch["freq_hz"]) <= 100e3 + 1e-6))
            # the bins just outside the range are outside 100 kHz
            if ch["bin_first"] > 0:
                f_out = fc + (ch["bin_first"] - 1 - n // 2) * df
                self.assertGreater(abs(f_out - ch["freq_hz"]), 100e3)

    def test_dc_mask_only_on_channels_near_centre(self):
        plan = L.channel_plan(98.1e6, 20e6, 8192, 8e6, 30e3)
        _, c = _plan_entry(plan, 98.1e6)
        self.assertEqual(len(c["bins_masked"]), 25)  # +-12 bins of 2.44 kHz
        _, adj = _plan_entry(plan, 98.3e6)
        self.assertEqual(adj["bins_masked"], [])
        for ch in plan:
            self.assertTrue(set(ch["bins_masked"]) <= set(range(ch["bin_first"], ch["bin_last"] + 1)))

    def test_only_channels_inside_fft_are_returned(self):
        plan = L.channel_plan(98.1e6, 8e6, 8192, 8e6, 30e3)
        for ch in plan:
            self.assertGreaterEqual(ch["bin_first"], 0)
            self.assertLessEqual(ch["bin_last"], 8191)
        self.assertLess(len(plan), 81)  # 8 MS/s covers only about +-4 MHz


class TestChannelPowerScaling(unittest.TestCase):

    def test_flat_spectrum_gives_bin_count_times_level(self):
        # With a flat spectrum the rescale must return the total bin count times the level.
        plan = L.channel_plan(98.1e6, 20e6, 8192, 8e6, 30e3)
        psd = np.full(8192, 2.0)
        p = L.channel_power(psd, plan)
        for ch, val in zip(plan, p):
            total = ch["bin_last"] - ch["bin_first"] + 1
            self.assertAlmostEqual(val, 2.0 * total, places=9)

    def test_2d_input(self):
        plan = L.channel_plan(98.1e6, 20e6, 8192, 8e6, 30e3)
        psd = np.vstack([np.full(8192, 1.0), np.full(8192, 3.0)])
        p = L.channel_power(psd, plan)
        self.assertEqual(p.shape, (2, len(plan)))
        self.assertTrue(np.allclose(p[1], 3 * p[0]))


class TestToneAccuracy(unittest.TestCase):
    """Case (1): tone of known amplitude, channel power within +-2 dB."""

    def _error(self, fs, tone_offset_hz, level_dbfs, n_frames=20, fft=8192):
        fc = 98.1e6
        n = n_frames * fft
        x = synth_iq(n, fs, tones=[(tone_offset_hz, level_dbfs)], noise_power=0.0, seed=1)
        plan = L.channel_plan(fc, fs, fft, 8e6, 30e3)
        psd = psd_from_iq(x, fft)
        chan_idx, _ = _plan_entry(plan, 98.5e6)
        p_db = L.to_dbfs(L.channel_power(psd, plan)[chan_idx])
        return p_db - level_dbfs

    def test_centre_and_80khz_off_centre(self):
        rows = []
        for fs in (20e6, 8e6):
            for label, off in (("centre", 0.0), ("+80 kHz", 80e3)):
                err = self._error(fs, 0.4e6 + off, -20.0)
                rows.append((fs, label, err))
                self.assertLess(abs(err), 2.0, "fs=%g %s error %.4f dB" % (fs, label, err))
        for fs, label, err in rows:
            print("\n[case 1] fs=%g MS/s %-8s channel power error = %+.4f dB" % (fs / 1e6, label, err))

    def test_other_level(self):
        err = self._error(20e6, 0.4e6, -55.0)
        self.assertLess(abs(err), 2.0)
        print("\n[case 1] fs=20 MS/s level -55 dBFS centre error = %+.4f dB" % err)


class TestDcOffset(unittest.TestCase):
    """Case (2): DC offset not removed is wrong; after mask and DC removal it is within 3 dB."""

    def setUp(self):
        self.fs, self.fft, self.fc = 20e6, 8192, 98.1e6
        self.dc = 0.037 + 0.006j           # about -28.5 dBFS, as measured on the HackRF
        self.level = -45.0                 # tone on the centre channel, 80 kHz off centre
        n = 20 * self.fft
        self.x = synth_iq(n, self.fs, tones=[(0.08e6, self.level)], noise_power=0.0,
                          seed=2, dc=self.dc)
        self.plan = L.channel_plan(self.fc, self.fs, self.fft, 8e6, 30e3)
        self.idx, self.ch = _plan_entry(self.plan, 98.1e6)
        self.unmasked_plan = [dict(c, bins_masked=[]) for c in self.plan]

    def _err(self, x, plan):
        psd = psd_from_iq(x, self.fft)
        return L.to_dbfs(L.channel_power(psd, plan)[self.idx]) - self.level

    def test_dc_not_removed_no_mask_is_wrong(self):
        err = self._err(self.x, self.unmasked_plan)
        self.assertGreater(abs(err), 3.0)
        print("\n[case 2] DC kept, no mask: centre error = %+.2f dB" % err)

    def test_dc_kept_with_mask(self):
        err = self._err(self.x, self.plan)
        print("\n[case 2] DC kept, mask on: centre error = %+.2f dB" % err)
        self.assertLess(abs(err), 3.0)

    def test_dc_removed_with_mask_within_3db(self):
        x = self.x - L.dc_offset(self.x)
        err = self._err(x, self.plan)
        self.assertLess(abs(err), 3.0, "error %.3f dB" % err)
        print("\n[case 2] DC removed, mask on: centre error = %+.4f dB" % err)

    def test_dc_removed_no_mask(self):
        x = self.x - L.dc_offset(self.x)
        err = self._err(x, self.unmasked_plan)
        print("\n[case 2] DC removed, no mask: centre error = %+.4f dB" % err)
        self.assertLess(abs(err), 0.5)


class TestNoiseFloor(unittest.TestCase):
    """Case (3): floor and floor_unreliable."""

    def test_empty_channels_give_reliable_floor(self):
        rng = np.random.default_rng(3)
        db = -60.0 + rng.normal(0.0, 0.5, 40)
        floor, reliable = L.noise_floor(db)
        self.assertTrue(reliable)
        self.assertAlmostEqual(floor, np.percentile(db, 10))
        rec = L.measure(0, 1000, 10 ** (db / 10), None)
        self.assertFalse(rec["floor_unreliable"])
        self.assertEqual(rec["floor_dbfs"], floor)

    def test_no_empty_channel_is_unreliable(self):
        db = np.arange(-65.0, -19.0, 5.0)     # 10 channels spaced 5 dB apart
        floor, reliable = L.noise_floor(db)
        self.assertFalse(reliable)
        rec = L.measure(4, 1000, 10 ** (db / 10), None)
        self.assertTrue(rec["floor_unreliable"])

    def test_fewer_than_five_near_floor_is_unreliable(self):
        db = np.array([-60.0, -60.1, -59.9, -60.2, -10.0, -5.0])
        _, reliable = L.noise_floor(db)
        self.assertFalse(reliable)

    def test_non_finite_channel_becomes_null(self):
        p = np.full(12, 1e-6)
        p[3] = float("nan")
        rec = L.measure(7, 4096, p, None)
        self.assertIsNone(rec["power_dbfs"][3])
        self.assertIsNone(rec["margin_db"][3])
        _dumps(rec)

    def test_to_dbfs_floor_and_scalar(self):
        self.assertAlmostEqual(L.to_dbfs(1.0), 0.0)
        self.assertAlmostEqual(L.to_dbfs(0.0), -200.0)
        self.assertIsInstance(L.to_dbfs(0.5), float)


def _state_seq(rule, margins_per_window, start=0):
    out = []
    for i, m in enumerate(margins_per_window):
        out.append(rule.evaluate(_rule_record(start + i, m)))
    return out


class TestOccupancyRule(unittest.TestCase):
    """Case (4): persistence, hysteresis, marginal, gaps and ordering."""

    def setUp(self):
        self.params = dict(L.DEFAULTS)  # t_on 10, t_off 7, n_on 3, n_off 5

    def test_raise_after_n_on_at_threshold(self):
        rule = L.OccupancyRule(1, self.params)
        dec = _state_seq(rule, [[10.0], [12.0], [10.0]])
        self.assertEqual(dec[0]["state"], ["absent"])
        self.assertEqual(dec[1]["state"], ["absent"])
        self.assertEqual(dec[2]["transitions"], [{"channel": 0, "action": "raise"}])
        self.assertEqual(dec[2]["state"], ["occupied"])

    def test_streak_broken_below_t_on(self):
        rule = L.OccupancyRule(1, self.params)
        dec = _state_seq(rule, [[11.0], [11.0], [9.9], [11.0], [11.0], [11.0]])
        raises = [d["window"] for d in dec if d["transitions"]]
        self.assertEqual(raises, [5])

    def test_clear_after_n_off_at_threshold_with_break(self):
        rule = L.OccupancyRule(1, self.params)
        _state_seq(rule, [[20.0]] * 3)
        # off run: 6,6,6, then 8 (band) breaks it, then 6 x4 is not enough, the 5th clears
        dec = _state_seq(rule, [[6.0], [6.0], [6.0], [8.0], [6.0], [6.0], [6.0], [6.0], [7.0]], start=3)
        clears = [d["window"] for d in dec if d["transitions"]]
        self.assertEqual(clears, [3 + 8])
        self.assertEqual(dec[-1]["state"], ["absent"])

    def test_hysteresis_band_holds_state(self):
        rule = L.OccupancyRule(2, self.params)
        dec = _state_seq(rule, [[8.5, 8.5]] * 100)
        self.assertTrue(all(d["state"] == ["absent", "absent"] for d in dec))
        self.assertTrue(all(d["transitions"] == [] for d in dec))
        rule = L.OccupancyRule(1, self.params)
        _state_seq(rule, [[20.0]] * 3)
        dec = _state_seq(rule, [[8.5]] * 100, start=3)
        self.assertTrue(all(d["state"] == ["occupied"] for d in dec))

    def test_marginal_flag(self):
        rule = L.OccupancyRule(4, self.params)
        dec = rule.evaluate(_rule_record(0, [8.5, 10.0, 7.0, 30.0]))
        self.assertEqual(dec["marginal"], [True, False, False, False])

    def test_no_flip_far_from_thresholds_on_noisy_channels(self):
        rng = np.random.default_rng(4)
        on_mean = self.params["t_on"] + 15.0     # 25 dB
        off_mean = self.params["t_off"] - 15.0   # -8 dB
        n = 400
        rule = L.OccupancyRule(2, self.params)
        transitions = []
        for w in range(n):
            m_on = on_mean + rng.normal(0, 1.5)
            m_off = off_mean + rng.normal(0, 1.5)
            d = rule.evaluate(_rule_record(w, [m_on, m_off]))
            transitions += [(w, t["channel"], t["action"]) for t in d["transitions"]]
        self.assertEqual([t for t in transitions if t[1] == 1], [])       # off channel never raised
        self.assertEqual([t for t in transitions if t[1] == 0], [(2, 0, "raise")])  # on: one raise only

    def test_gap_resets_streaks(self):
        rule = L.OccupancyRule(1, self.params)
        _state_seq(rule, [[11.0], [11.0]])          # run = 2
        d = rule.evaluate(_rule_record(5, [11.0]))  # gap: run restarts at 1
        self.assertEqual(d["transitions"], [])
        _state_seq(rule, [[11.0], [11.0]], start=6)  # run 3 at window 7
        self.assertEqual(rule.occupied, [True])

    def test_gap_resets_clear_streak(self):
        rule = L.OccupancyRule(1, self.params)
        _state_seq(rule, [[20.0]] * 3)              # occupied
        _state_seq(rule, [[6.0]] * 4, start=3)      # off run 4
        d = rule.evaluate(_rule_record(10, [6.0]))  # gap: off run restarts
        self.assertEqual(d["transitions"], [])
        _state_seq(rule, [[6.0]] * 3, start=11)     # off run 4 at window 13
        self.assertEqual(rule.occupied, [True])
        d = rule.evaluate(_rule_record(14, [6.0]))  # run 5
        self.assertEqual(d["transitions"], [{"channel": 0, "action": "clear"}])

    def test_unreliable_window_is_not_counted(self):
        rule = L.OccupancyRule(1, self.params)
        _state_seq(rule, [[11.0], [11.0]])          # run 2
        d = rule.evaluate(_rule_record(2, [11.0], floor_unreliable=True))
        self.assertEqual(d["state"], ["absent"])
        self.assertTrue(d["floor_unreliable"])
        self.assertEqual(d["transitions"], [])
        d = rule.evaluate(_rule_record(3, [11.0]))  # run 3 now
        self.assertEqual(d["transitions"], [{"channel": 0, "action": "raise"}])

    def test_null_margin_is_not_counted(self):
        rule = L.OccupancyRule(1, self.params)
        _state_seq(rule, [[11.0], [11.0]])
        d = rule.evaluate({"window": 2, "margin_db": [None], "floor_unreliable": False})
        self.assertEqual(d["transitions"], [])
        self.assertEqual(d["state"], ["absent"])
        d = rule.evaluate(_rule_record(3, [11.0]))
        self.assertEqual(d["transitions"], [{"channel": 0, "action": "raise"}])

    def test_order_and_duplicate_rejected(self):
        rule = L.OccupancyRule(1, self.params)
        rule.evaluate(_rule_record(3, [0.0]))
        with self.assertRaises(ValueError):
            rule.evaluate(_rule_record(3, [0.0]))
        with self.assertRaises(ValueError):
            rule.evaluate(_rule_record(2, [0.0]))

    def test_channel_count_mismatch_rejected(self):
        rule = L.OccupancyRule(2, self.params)
        with self.assertRaises(ValueError):
            rule.evaluate(_rule_record(0, [0.0]))

    def test_rolling_fraction(self):
        params = dict(self.params, rolling_s=4, window_s=1)   # 4 windows
        rule = L.OccupancyRule(1, params)
        fr = []
        seq = [[11.0], [11.0], [11.0], [11.0], [11.0]]
        for i, m in enumerate(seq):
            fr.append(rule.evaluate(_rule_record(i, m))["occupancy_fraction"][0])
        # states: 0 0 1 1 1 -> fractions over the last 4 windows
        self.assertAlmostEqual(fr[0], 0.0)
        self.assertAlmostEqual(fr[1], 0.0)
        self.assertAlmostEqual(fr[2], 1 / 3)
        self.assertAlmostEqual(fr[3], 2 / 4)
        self.assertAlmostEqual(fr[4], 3 / 4)

    def test_default_rolling_is_600_windows(self):
        self.assertEqual(L.OccupancyRule(1, self.params).rolling_windows, 600)


class TestChooseGain(unittest.TestCase):
    """Case (5)."""

    LADDER = [(16, 16, 0.0), (24, 20, 0.0), (32, 30, 1e-6), (40, 40, 5e-5)]

    def test_highest_gain_within_limit(self):
        self.assertEqual(L.choose_gain(self.LADDER, 1e-5), (32, 30, 1e-6))

    def test_limit_is_inclusive(self):
        self.assertEqual(L.choose_gain(self.LADDER, 5e-5), (40, 40, 5e-5))

    def test_none_when_nothing_passes(self):
        self.assertIsNone(L.choose_gain([(40, 40, 1e-3)], 1e-5))
        self.assertIsNone(L.choose_gain([], 1e-5))

    def test_tie_prefers_lower_ratio(self):
        ladder = [(32, 30, 5e-6), (40, 22, 1e-6)]
        self.assertEqual(L.choose_gain(ladder, 1e-5), (40, 22, 1e-6))

    def test_dc_and_near_full_scale(self):
        x = np.array([0.1 + 0.2j, -0.3 - 0.1j])
        self.assertAlmostEqual(L.dc_offset(x).real, -0.1)
        self.assertAlmostEqual(L.dc_offset(x).imag, 0.05)
        y = np.array([0.995, 0.1j, 0.5 + 0.989j, -1.0j])
        # 0.989 is below the 0.99 threshold, so only 2 of 4 samples count
        self.assertAlmostEqual(L.near_full_scale_ratio(y), 2 / 4)


class TestSummarize(unittest.TestCase):
    """Case (6): summary totals match the decisions."""

    def test_totals_match_decisions(self):
        params = dict(L.DEFAULTS)
        plan = L.channel_plan(98.1e6, 20e6, 8192, 8e6, 30e3)[:4]
        rule = L.OccupancyRule(len(plan), params, channel_ids=[c["index"] for c in plan])
        rng = np.random.default_rng(5)
        decisions, measurands = [], []
        for w in range(60):
            margins = [float(rng.uniform(-5, 25)) for _ in plan]
            power = [m + (-60.0) for m in margins]
            meas = {"window": w, "power_dbfs": power, "margin_db": margins,
                    "floor_dbfs": -60.0, "floor_unreliable": False}
            measurands.append(meas)
            decisions.append(rule.evaluate(meas))
        rep = L.summarize(decisions, measurands, plan, params)
        self.assertEqual(rep["windows"], 60)
        for i, ch in enumerate(rep["channels"]):
            occ = sum(1 for d in decisions if d["state"][i] == "occupied")
            self.assertEqual(ch["occupied_windows"], occ)
            self.assertAlmostEqual(ch["occupancy_fraction"], occ / 60)
            self.assertEqual(ch["raise_count"], sum(1 for d in decisions for t in d["transitions"]
                                                    if t["channel"] == plan[i]["index"] and t["action"] == "raise"))
        n_tr = sum(len(d["transitions"]) for d in decisions)
        self.assertEqual(len(rep["transitions"]), n_tr)
        self.assertEqual(len(L.occupancy_csv(rep).strip().split("\n")), len(plan) + 1)
        self.assertEqual(rep["parameters"]["t_on"], 10)
        _dumps(rep)

    def test_mismatched_windows_rejected(self):
        params = dict(L.DEFAULTS)
        plan = L.channel_plan(98.1e6, 20e6, 8192, 8e6, 30e3)[:2]
        d = [{"window": 0, "state": ["absent", "absent"], "transitions": [],
              "floor_unreliable": False}]
        m = [{"window": 1, "power_dbfs": [0.0, 0.0]}]
        with self.assertRaises(ValueError):
            L.summarize(d, m, plan, params)


class TestFullPass(unittest.TestCase):
    """Case (7): synthetic IQ, channels switching at known windows, through the whole chain."""

    def test_switching_channels_give_expected_states(self):
        fs, fft, fc = 8e6, 1024, 98.1e6
        window_s = 2 * fft / fs                  # 2 frames per window
        params = dict(L.DEFAULTS, sample_rate=fs, fft_size=fft, window_s=window_s,
                      rolling_s=10 * window_s, source="synthetic", center_hz=fc)
        frames = round(window_s * fs / fft)
        self.assertEqual(frames, 2)
        spw = frames * fft
        n_windows = 120
        plan = L.channel_plan(fc, fs, fft, params["span_half_hz"], params["dc_mask_hz"])
        level = -41.0                              # about 25 dB over the floor
        # channel offsets from the tuned centre, and on-windows [first, end)
        scen = {
            98.5e6: (0.4e6, (20, 60)),    # raise 22, clear 64
            97.7e6: (-0.4e6, (40, 90)),   # raise 42, clear 94
            95.3e6: (-2.8e6, (10, 14)),   # raise 12, clear 18
            101.1e6: (3.0e6, (50, 52)),   # on the raster (101.0 is not); too short: no raise
        }
        tones, gates = [], []
        for f_ch, (off, (a, b)) in scen.items():
            tones.append((off, level))
            gates.append((a * spw, b * spw))
        x = synth_iq(n_windows * spw, fs, tones=tones, noise_power=1e-5, seed=6, gates=gates)

        rule = L.OccupancyRule(len(plan), params, channel_ids=[c["index"] for c in plan])
        decisions, measurands = [], []
        for w in range(n_windows):
            seg = x[w * spw:(w + 1) * spw]
            psd = psd_from_iq(seg, fft)
            cp = L.channel_power(psd, plan)
            meas = L.measure(w, spw, cp, params)
            _dumps(meas)
            measurands.append(meas)
            dec = rule.evaluate(meas)
            _dumps(dec)
            decisions.append(dec)

        self.assertFalse(any(m["floor_unreliable"] for m in measurands))
        exp_tr = []
        exp_occ = {}
        spans = {98.5e6: (22, 64), 97.7e6: (42, 94), 95.3e6: (12, 18)}
        for f_ch, (r, c) in spans.items():
            i, ch = _plan_entry(plan, f_ch)
            exp_tr += [(r, ch["index"], "raise"), (c, ch["index"], "clear")]
            exp_occ[i] = set(range(r, c))
        got_tr = []
        for d in decisions:
            for t in d["transitions"]:
                got_tr.append((d["window"], t["channel"], t["action"]))
        self.assertEqual(sorted(got_tr), sorted(exp_tr))
        for i in range(len(plan)):
            for d in decisions:
                is_occ = d["state"][i] == "occupied"
                self.assertEqual(is_occ, d["window"] in exp_occ.get(i, set()),
                                 "channel %d window %d" % (i, d["window"]))
        # margins of the switched channels are close to 25 dB and the noise channels near 0
        i_on, _ = _plan_entry(plan, 98.5e6)
        self.assertAlmostEqual(np.median([m["margin_db"][i_on] for m in measurands[30:50]]), 25.0, delta=2.0)

        rep = L.summarize(decisions, measurands, plan, params)
        _dumps(rep)
        _dumps(L.channel_plan(fc, fs, fft, 8e6, 30e3))
        self.assertEqual(rep["windows"], n_windows)
        self.assertEqual(len(rep["transitions"]), len(exp_tr))


class TestCentre98(unittest.TestCase):
    """Default tuned centre 98.0 MHz: DC falls on the boundary of channels 97.9 and 98.1."""

    def setUp(self):
        self.fs, self.fft, self.fc = 20e6, 8192, 98.0e6
        self.dc = 0.037 + 0.006j
        self.plan = L.channel_plan(self.fc, self.fs, self.fft, 8e6, 30e3)

    def test_default_centre_and_mask_split(self):
        self.assertEqual(L.DEFAULTS["center_hz"], 98000000)
        for f in (97.9e6, 98.1e6):
            _, ch = _plan_entry(self.plan, f)
            # about 12 to 13 of 81 bins (15 %) lie within 30 kHz of the centre
            self.assertGreaterEqual(len(ch["bins_masked"]), 12)
            self.assertLessEqual(len(ch["bins_masked"]), 13)

    def test_band_limited_noise_bias_with_dc_removed(self):
        # 150 kHz wide noise, power -30 dBFS, centred on 98.1 MHz and on 97.9 MHz
        power = 1e-3
        n = 20 * self.fft
        rows = []
        for f_ch in (98.1e6, 97.9e6):
            s = bandlimited_noise(n, self.fs, f_ch - self.fc, 150e3, power, seed=7)
            expected = L.to_dbfs(np.mean(np.abs(s) ** 2))
            x = s + self.dc
            x_clean = x - L.dc_offset(x)
            psd = psd_from_iq(x_clean, self.fft)
            i, _ = _plan_entry(self.plan, f_ch)
            got = L.to_dbfs(L.channel_power(psd, self.plan)[i])
            err = got - expected
            rows.append((f_ch, err))
            self.assertLess(abs(err), 3.0, "%g error %.3f dB" % (f_ch, err))
        for f_ch, err in rows:
            print("\n[centre 98.0] band-limited noise in %.1f MHz, DC removed, mask on: "
                  "bias = %+.3f dB" % (f_ch / 1e6, err))

    def test_narrow_tone_at_tuned_centre_is_unmeasurable(self):
        # Documented limit: a carrier at the tuned centre is removed with the DC offset.
        x = synth_iq(20 * self.fft, self.fs, tones=[(0.0, -20.0)], seed=8)
        x = x - L.dc_offset(x)
        psd = psd_from_iq(x, self.fft)
        p = L.channel_power(psd, self.plan)
        for f_ch in (97.9e6, 98.1e6):
            i, _ = _plan_entry(self.plan, f_ch)
            self.assertLess(L.to_dbfs(p[i]), -20.0 - 20.0)
        print("\n[centre 98.0] tone at tuned centre, DC removed: measured %.1f dBFS "
              "(documented limit)" % L.to_dbfs(p[_plan_entry(self.plan, 98.1e6)[0]]))


class TestWindowHelpers(unittest.TestCase):

    def test_frames_and_actual_window(self):
        params = dict(L.DEFAULTS)
        self.assertEqual(L.frames_per_window(params), 244)
        self.assertAlmostEqual(L.window_s_actual(params), 244 * 8192 / 20e6)
        self.assertAlmostEqual(L.window_s_actual(params), 0.09994, places=5)

    def test_frames_at_least_one(self):
        self.assertEqual(L.frames_per_window(dict(L.DEFAULTS, window_s=1e-9)), 1)


class TestClippingFlag(unittest.TestCase):

    def test_clipping_copied_into_record(self):
        rec = L.measure(3, 1000, np.full(10, 1e-6), None, clipping=True)
        self.assertTrue(rec["clipping"])
        self.assertFalse(L.measure(3, 1000, np.full(10, 1e-6))["clipping"])
        _dumps(rec)


class TestRasterTransitions(unittest.TestCase):

    def test_transitions_carry_raster_index(self):
        plan = L.channel_plan(98.0e6, 20e6, 8192, 8e6, 30e3)
        ids = [c["index"] for c in plan]
        rule = L.OccupancyRule(len(plan), dict(L.DEFAULTS), channel_ids=ids)
        pos = 5
        for w in range(3):
            d = rule.evaluate({"window": w, "margin_db": [20.0 if i == pos else 0.0
                                                          for i in range(len(plan))],
                               "floor_unreliable": False})
        self.assertEqual(d["transitions"], [{"channel": plan[pos]["index"], "action": "raise"}])
        meas = [{"window": 0, "power_dbfs": [0.0] * len(plan), "margin_db": [0.0] * len(plan),
                 "floor_dbfs": -60.0, "floor_unreliable": False}]
        dec = [{"window": 0, "state": ["absent"] * len(plan), "transitions": [],
                "floor_unreliable": False}]
        dec[0]["transitions"] = [{"channel": plan[pos]["index"], "action": "raise"}]
        dec[0]["state"][pos] = "occupied"
        rep = L.summarize(dec, meas, plan, dict(L.DEFAULTS))
        self.assertEqual(rep["transitions"][0]["freq_hz"], plan[pos]["freq_hz"])
        self.assertEqual(rep["channels"][pos]["raise_count"], 1)
        self.assertEqual(rep["transitions"][0]["channel"], plan[pos]["index"])


class TestLibraryProperties(unittest.TestCase):

    def test_imports_and_no_side_effects(self):
        tree = ast.parse(embedded_library_source(LIBRARY_GRAPH))
        allowed_modules = {"math", "numpy", "json", "hashlib"}
        for node in tree.body:
            if isinstance(node, ast.Import):
                for a in node.names:
                    self.assertIn(a.name.split(".")[0], allowed_modules)
            elif isinstance(node, ast.ImportFrom):
                self.fail("from-import found: %s" % node.module)
            elif isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Assign, ast.Expr)):
                continue
            else:
                self.fail("top-level statement with side effects: %s" % type(node).__name__)

    def test_plain_python_defaults(self):
        self.assertEqual(L.DEFAULTS["fft_size"], 8192)
        self.assertEqual(L.DEFAULTS["bandwidth_hz"], 20000000)
        _dumps(L.DEFAULTS)


class TestEmbeddedCopies(unittest.TestCase):
    """The library is embedded in four graphs; the text must be identical in each."""

    def test_identical_text_in_stages_03_to_06(self):
        texts = {name: embedded_library_source(os.path.join(GRC, name)) for name in EMBEDDING_GRAPHS}
        reference = texts[EMBEDDING_GRAPHS[0]]
        for name, text in texts.items():
            self.assertEqual(text, reference, "occ_lib differs in %s" % name)

    def test_loaded_module_is_the_embedded_text(self):
        self.assertIn("def channel_power(", embedded_library_source(LIBRARY_GRAPH))
        self.assertTrue(callable(L.OccupancyRule))


if __name__ == "__main__":
    unittest.main()

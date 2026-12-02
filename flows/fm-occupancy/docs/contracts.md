# FM occupancy: definitions and file contracts

This flow screens FM broadcast channels for **occupancy** and **received power** from HackRF
One IQ samples. It is a prototype for screening.

- All power is in **dBFS**, relative to digital full scale. There is **no calibration**: no
  reference plane, antenna factor or gain correction, and no dBm.
- It is **not regulatory compliance**. The calibration, traceability and uncertainty
  requirements of the reference document are deliberately ignored.
- Error tolerances are high. Decisions separate "clearly present" from "clearly absent",
  and the grey zone is reported as `marginal`.
- Every output record carries `units: "dBFS"`, `calibration: "none"`, the declared fixed
  gain, and the mark `screening_only: true`.

## Definitions

- **0 dBFS**: a complex tone of unit amplitude (I = 1, Q = 0) at the converter output.
- **Bin power** `P[k]`: `mean over frames of |FFT(w·x)[k]|² / (N·Σw²)` with a Blackman
  window `w`, after the DC offset is removed. The sum over all bins equals the mean power.
- **Channel**: 200 kHz wide, centres at `87.9 MHz + 0.2 MHz·k` (assumed raster, to be
  confirmed against the ANE rules).
- **Channel power**: `10·log10(Σ P[k])` over the bins with `|f_k - f_channel| ≤ 100 kHz`,
  excluding bins within `dc_mask_hz` of the tuned centre. When bins are excluded the sum is
  scaled by `bins_total / bins_used`.
- **Limit**: a carrier narrower than `dc_mask_hz` exactly at the tuned centre cannot be
  measured (it is removed with the DC offset). Wideband FM signals are not affected beyond a
  small bias in the two channels next to the centre.
- **Span**: the channels whose centre is within `span_half_hz` (8 MHz) of the tuned centre.
  Other channels are not reported.
- **Noise floor**: the 10th percentile of the channel powers (dBFS) of the span in one
  window. It is `floor_unreliable` if fewer than 5 channels lie within 3 dB of it.
- **Margin**: channel power minus the noise floor, in dB.
- **Occupied**: margin at least `t_on` for `n_on` consecutive windows; cleared when margin
  is at most `t_off` for `n_off` consecutive windows (hysteresis). A window with margin
  between `t_off` and `t_on` is `marginal`.
- **Occupancy over time**: the fraction of windows in which the channel is occupied, over a
  rolling interval `rolling_s`.

## Parameters (`run.json`)

| Key | Default | Meaning |
|---|---|---|
| `schema_version` | 1 | |
| `source` | `synthetic` | `synthetic`, `replay` or `hackrf` |
| `sample_rate` | 20 000 000 | Samples per second (8 000 000 allowed) |
| `center_hz` | 98 000 000 | Tuned centre. Use an **even tenth** of a MHz, so that the DC spike falls on the boundary between two channels and not inside one |
| `bandwidth_hz` | 20 000 000 | Analogue (baseband) filter of the HackRF. **Never 0.** 20 MHz keeps the edge channels flat (15 MHz lost up to 1.4 dB there) |
| `amp_db` | 0 | HackRF RF amplifier: 0 (off) or 14 (on, `--amp`); `null` for synthetic and replay. Recorded in `run.json`, `acquisition.json` and every `gain` block |
| `lna_db`, `vga_db` | 24, 20 | HackRF fixed gains (`null` for synthetic and replay). The value is site dependent: 24 and 20 is the highest tested pair without clipping at the current test site (see the gain selection step) |
| `remove_dc` | true | Remove the DC offset |
| `fft_size` | 8192 | FFT points |
| `window_s` | 0.1 | Averaging window; `frames_per_window = round(window_s·sample_rate/fft_size)` |
| `span_half_hz` | 8 000 000 | Span half width |
| `dc_mask_hz` | 30 000 | Bins within this distance of the centre are excluded |
| `t_on`, `t_off` | 10, 7 | Thresholds in dB over the floor |
| `n_on`, `n_off` | 3, 5 | Persistence in windows |
| `rolling_s` | 60 | Occupancy interval |
| `clip_limit` | 1e-5 | Maximum near-full-scale fraction accepted when choosing a gain |
| `run_id`, `prepared_utc` | | Filled when the run is prepared |

## Stages and files

Each stage is its own `.grc` in `grc/` and reads the files of the previous one from the run
directory.

| Graph | Reads | Writes |
|---|---|---|
| `fm_occ01_acquisition.grc` | HackRF, a SigMF recording, or the synthetic source | `iq.c64`, `acquisition.json` |
| `fm_occ02_channelization.grc` | `iq.c64` | `psd.f32` |
| `fm_occ03_channel_signal.grc` | `psd.f32` | `channels.json`, `chan_power.f32` |
| `fm_occ04_measurands.grc` | `chan_power.f32`, `channels.json` | `measurands.ndjson` |
| `fm_occ05_rule.grc` | `measurands.ndjson` | `decisions.ndjson` |
| `fm_occ06_report.grc` | `decisions.ndjson`, `measurands.ndjson` | `report/` with `report.json`, `occupancy.csv`, `SHA256SUMS` |
| `fm_occupancy_full.grc` | any source | the same results, chained in memory |

File formats:

- `iq.c64`: headerless interleaved `cf32_le`, DC offset removed when `remove_dc`.
- `acquisition.json`: `source`, `samples`, `sample_rate`, `center_hz`, `bandwidth_hz`,
  `lna_db`, `vga_db`, `amp_db`, `dc_i`, `dc_q` (offset found), `power_dbfs_raw`, `power_dbfs`
  (after DC removal), `near_full_scale_ratio` (fraction of samples with |I| or |Q| ≥ 0.99),
  `clipping` (ratio above `clip_limit`), plus the unit and screening marks.
- `psd.f32`: headerless little-endian float32, one vector of `fft_size` bin powers per
  window, in FFT-shifted order (lowest frequency first), as defined above.
- `channels.json`: `center_hz`, `sample_rate`, `fft_size`, `window_s`, `channels`: a list of
  `{index, freq_hz, bin_first, bin_last, bins_masked}` for the channels of the span, where
  `index` is the raster number `k` (`freq_hz = 87.9 MHz + 0.2 MHz·k`), so it is stable across
  runs. It also holds `window_s_actual = frames_per_window·fft_size/sample_rate` (for example
  0.09994 s at 20 MS/s), which is the real window length.
- `chan_power.f32`: float32, one vector per window, one **linear** channel power per channel
  in the order of `channels.json`.
- `measurands.ndjson`: one JSON object per window: `window`, `sample_start`, `power_dbfs`
  (list, one per channel, in the order of `channels.json`), `floor_dbfs`, `margin_db` (list),
  `floor_unreliable`, `clipping` (copied from `acquisition.json`), and the marks.
- `decisions.ndjson`: one JSON object per window: the same `window`, plus `state` (list of
  `occupied` or `absent` per channel), `marginal` (list of booleans), `transitions`
  (list of `{channel, action}` where `channel` is the raster `index` and `action` is `raise`
  or `clear`), and `occupancy_fraction` (list).
- `report/report.json`: windows, channels, per-channel occupancy fraction and mean power,
  transitions, parameters, and the marks. `occupancy.csv`: one row per channel.
  `SHA256SUMS`: digests of the other files in the folder.

## Command line

The flags come from the graph itself (an Embedded Python module plus a Python Snippet in
the section `init_before_blocks`), not from a separate launcher:

`--real | --synth | --database` (exclusive), `--meta PATH`, `--capture N`, `--work PATH`,
`--center HZ`, `--lna N`, `--vga N`, `--amp` (HackRF RF amplifier on, +14 dB), `--no-dc`, `--seconds S` (length of a finite run; a live
run without it runs until stopped), `--autogain` (HackRF only: choose the highest gain without
clipping before the run; not combinable with `--lna`/`--vga` or another source).

A finite run writes its results only once every window has been decided. If it is stopped
early (Ctrl+C or the window closed), it writes no partial results.

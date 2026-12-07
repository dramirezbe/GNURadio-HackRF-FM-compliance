# FM full screening: phase-1 contracts

Reference for every block, graph and validator of `flows/fm-full/`. The design and the task list are in
[the plan](../../../odd/full/screening/2026-12-02_15-40_fm-full-design.md). Where this file and the plan differ,
this file wins; the differences are listed in section 18.

## 1. Units and marks

- **dBFS**: `10·log10(P)` where `P` is power relative to full scale. A complex sample with `|x|² = 1` (I² + Q² = 1)
  is 0 dBFS.
- **Hz**, **kHz**, **MHz**: frequencies. **dB**: ratios. **s**: seconds. **samples**: integer sample index.
- **No calibration**: no dBm, no antenna factor, no reference plane. Licensed `power_kw` is never compared with dBFS.
- Every output file (`records.ndjson` line, `summary.json`) carries `"units": "dBFS"`,
  `"calibration": "none"`, `"screening_only": true` and `"mark": "FOR SCREENING ONLY"`. PMT messages are internal
  between blocks and do not carry these marks.
- Frequencies in records use one decimal in MHz (`97.7`), the join key of the ANE `frecuencia_mhz`.

## 2. Source (`fm_source`)

| Item | Contract |
|---|---|
| Sample rate | 20 000 000 S/s |
| Centre | `--real` and `--synth`: 97 700 000 Hz. `--database`: taken from the SigMF metadata (98 000 000 Hz for the IQ database). |
| Baseband filter | 20 000 000 Hz. A bandwidth of 0 is refused (error, no run). |
| Sample type | complex float32; HackRF int8 samples divided by 128 |
| DC removal | `blocks.correctiq`, once, before the PSD/demod split. Run-level DC estimate `dc_i`, `dc_q` is recorded. |
| Gains (live only) | `--amp` ∈ {0, 14} dB (default 14); `--lna` ∈ {0, 8, …, 40} dB (default 32); `--vga` ∈ {0, 2, …, 62} dB (default 20). Recorded as `amp_db`, `lna_db`, `vga_db`. `null` for `--database` and `--synth`. |
| Sources | `--real` (HackRF, exclusive access), `--synth` (synthetic FM stations, known truth), `--database` (replay of a SigMF capture from the IQ database, looped). Exactly one is given. |
| Other CLI | `--capture N` (database capture index, default 1), `--meta PATH` (local SigMF `.sigmf-meta` + `.sigmf-data` pair instead of the cached download; cache `flows/fm-full/runs/inputs/`, files `NN_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-meta|data` with `NN` = capture as two digits, downloaded when missing from `https://raw.githubusercontent.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz/main/`), `--work PATH` (run folder, default `runs/<run_id>/`), `--seconds S` (finite run; without it the run lasts until the window is closed), `--synth-gain DB` (synth only, default 0), `--synth-iq-gain DB` and `--synth-iq-phase DEG` (synth only, default 0, HackRF-like IQ imbalance) |
| Run id | `YYYYMMDD_HHMMSS_<source>`, for example `20261204_101500_database` |

**Source quality** (clip % on the raw samples before DC removal, because clipping is an ADC property; peak on the DC-removed samples):

| Quality item | Definition | Warning |
|---|---|---|
| Clip % | 100 · (samples with `\|I\| ≥ 0.99` or `\|Q\| ≥ 0.99`) / samples | `clipping` when clip % > 0 |
| Peak dBFS | `20·log10(max \|x\|)` over the DC-removed samples (complex magnitude) | `weak_peak` when the run-to-date peak is < −20 dBFS at the end of a block (evaluated per block, not latched: it clears once the peak rises) |
| Overflows | Count of overflow events reported by the Soapy source (console `O`). Always 0 for `--synth` and `--database`. `null` only for `--real` when the Soapy source does not expose the count. | none |
| Loop boundary | Database replay only: stream tag `loop_boundary` at the wrap. The PSD and demod windows that contain it carry `loop_boundary: true`. The flag is reported only; it does not gate anything in phase 1. | none |

Warnings are printed on the console when they first occur and listed in `summary.json` if they held at the end of the run.

**Input refusal.** `--database`/`--meta` with a datatype other than `ci8` (`ci8_le`/`ci8_be` accepted), a sample rate other than 20 000 000 S/s, or a centre that is not a
multiple of 100 000 Hz, is refused (error, no run). A demod frequency outside the usable zone is refused by the
panel (it keeps the previous frequency and prints a warning).

**Stream tags** (set by `fm_source` on its output, after DC removal; `correctiq` and the decimating channel filter
propagate them with the usual rate scaling):

| Tag key | Value | Where |
|---|---|---|
| `t_samples` | u64, source sample index | at the first sample of every PSD window (every 1 998 848 samples, from 0) |
| `loop_boundary` | bool `true` | at the first sample after a database replay wraps |

**Synthetic source** (`--synth`, centre 97 700 000 Hz, 20 MS/s). Every station is FM with a 1 kHz audio tone at the
given peak deviation (no pilot), added to a floor of complex white noise. The floor is shaped by a ripple of ±1 dB
(sinusoidal in dB, period 1.5 MHz, phase 0 at the centre) applied with a FIR filter so the floor changes with
frequency like the live one. Then a DC offset `0.01 + 0.005j` is added (removed by `correctiq`), and the samples are
quantised to int8 (÷128) as the HackRF does.

| Station (MHz) | Level (dBFS, channel power) | Peak deviation (kHz) | Tests |
|---|---|---|---|
| 91.7 | −20 | 75 | strong |
| 95.7 | −30 | 50 | medium |
| 99.7 | −40 | 75 | margin about 30 dB |
| 101.2 | −35 | 50 | even tenth; 500 kHz pair with 101.7 |
| 101.7 | −45 | 50 | second of the pair |
| 103.7 | −52 | 50 | weak: about 8 dB over the floor |
| 105.7 | −45 | 50 | next to the ±8 MHz limit |

Floor: −60 dBFS per 200 kHz channel at the ripple mean (added noise). The int8 quantisation adds about −69.9 dBFS
per 200 kHz, so the **effective floor** is about −59.6 dBFS; `synth_truth.json` records both. The ±1 dB ripple keeps
every crest below the 3 dB minimum threshold (no false detections). No signal at the other positions or in the edge
zone. **Truth for channel-power checks** = station level + effective floor in that channel (linear sum); tolerance
0.5 dB.
Clip / weak tests: `--synth-gain DB` (default 0) scales the whole synthetic signal before quantisation, so +20 dB
clips and −30 dB gives a weak peak.
The optional `--synth-strong-demod` fixture sets 95.7, 99.7 and 101.2 MHz to −26, −26 and −28 dBFS,
respectively, without changing the default PSD fixture, deviation, raster or noise. The stronger tones target
deviation checks, where discriminator noise has a larger effect on high percentiles than on the channel power.

**HackRF-like IQ imbalance** (optional, off by default, taken from `generator-hackrf/DatasetFM_Generator.ipynb`):
`--synth-iq-gain DB` (|value| ≤ 3) and `--synth-iq-phase DEG` (|value| ≤ 20) apply the widely linear mixer model
`y = α·x + β·conj(x)`, with `g = 10^(DB/20)`, `φ` in radians, `α = (1 + g·e^(−jφ))/2` and `β = (1 − g·e^(+jφ))/2`.
It acts on the summed stations and noise, before the DC offset, `--synth-gain` and the int8 quantisation, as in the
notebook. Every station and the floor are scaled by `|α|²`, and each station gets an image at `2·centre − f`
(`2·97.7 MHz − f`), `10·log10(|β|²)` dB below its nominal level. The notebook draws gain within ±0.9 dB and phase
within ±6°; at those extremes the image rejection is 22.7 dB, so the 91.7 MHz image lands on 103.7 MHz at about
−42 dBFS, over the −52 dBFS station. The other notebook settings (random stations, multi-tone audio, random SNR, DC and
drive) are not used: stations, levels, deviation, floor, ripple and DC stay as above. With both values 0 the graph has
no imbalance blocks and the output is unchanged.

`synth_truth.json` (written in the run folder): `{"centre_hz", "sample_rate_hz", "floor_dbfs_per_200khz", "floor_effective_dbfs_per_200khz",
"ripple_db", "ripple_period_hz", "dc": [i, q], "synth_gain_db", "stations": [{"freq_mhz", "level_dbfs",
"deviation_hz", "audio_hz"}], "iq_imbalance": {"gain_db", "phase_deg", "alpha": [re, im], "beta": [re, im],
"direct_gain_db", "image_rejection_db", "images": [{"freq_mhz", "of_mhz", "level_dbfs"}]}}`. With no imbalance,
`image_rejection_db` is `null` and `images` is empty. Image levels are nominal, before `synth_gain_db`.

## 3. PSD chain (`fm_psd`)

| Item | Value |
|---|---|
| FFT size `N` | 8192 |
| Window function | Blackman-Harris (4-term) |
| Shift | `fftshift`: bin `k` at `centre + (k − N/2)·fs/N` |
| Bin width | `fs/N` = 2441.40625 Hz |
| Frames per PSD window | 244, non-overlapping |
| PSD window length | `244·N/fs` = 1 998 848 / 20 000 000 s = **0.09994240 s** (99.94 ms) |
| Block | 100 PSD windows = 9.994240 s (199 884 800 samples) |

Normalisation, with `w` the window and `Σw²` its energy sum:

```text
X_f[k]  = FFT_N(w · x_f)[k]                     f = frame index in the PSD window
P[k]    = (1 / 244) · Σ_f |X_f[k]|² / (N · Σw²)   linear, per bin, per PSD window
Σ_k P[k] = mean power over the window (dBFS = 10·log10 of the sum)
```

A unit tone (`|x| = 1`) reads 0 dBFS when its bins are summed. White noise of variance `σ²` sums to `σ²`.

- All metrics (channel powers, floors, thresholds, OBW) are computed on the **linear** vector `P`. `10·log10` is
  applied only at the end for display and for the dBFS fields.
- The display vector `psd_dbfs` (8192 values, dBFS) is `10·log10(P)` of the same window; it is not used by metrics.

## 4. Raster and positions

- A **position** is an absolute frequency on the 100 kHz raster: `f_p = centre + m·100 kHz`, `m` an integer. The centre
  is always an exact tenth of a MHz, so every position is an exact tenth of a MHz (Colombia uses every tenth).
- Positions are indexed `i = 0 … 196`, ascending: `m = i − 98`, so position 98 is the centre.
- **Usable zone**: `|f_p − centre| ≤ 8.0 MHz` → `m` in −80…80 → **161 positions** at 97.7 MHz (89.7 … 105.7 MHz).
  Only usable positions can be detected.
- **Edge zone**: `8.0 MHz < |f_p − centre| ≤ 9.8 MHz`, 18 positions per side → **36 positions**. Shown in records and
  messages with `edge: true`; never detected. The limit 9.8 MHz keeps the whole ±100 kHz band of every shown position
  inside the ±10 MHz FFT (9.9 MHz would reach past +10 MHz in the bin grid).
- Total shown: **197 positions** (87.9 … 107.5 MHz at 97.7 MHz centre).
- **Channel**: the bins with `|f_bin − f_p| ≤ 100 kHz` (inclusive): 82 bins for most positions, 81 for a few,
  depending on where the position falls on the bin grid. The sums are not normalised to a fixed bin count; the
  resulting bias (≈ 0.05 dB) is accepted.
- **DC mask**: bins with `|f_bin − centre| ≤ 30 kHz` are excluded from channel sums. A channel sum with `used` of
  `total` bins is rescaled by `total / used` (as in `fm-occupancy`). Masked bins are not used by OBW either.

## 5. Channel power and global floor

```text
C[i] = (bins_total_i / bins_used_i) · Σ P[k]   over unmasked bins with |f_k − f_p| ≤ 100 kHz   (linear)
channel_power_dbfs[i] = 10·log10(C[i])
global_floor_dbfs    = 10th percentile of channel_power_dbfs over the usable positions, per PSD window
```

The global floor is **context only**: it is reported in `summary.json` (median over the run) and never gates detection.

## 6. Local floor and adaptive threshold (CFAR)

Computed per usable or edge position `i`, per PSD window, on the linear channel powers `C`:

| Step | Rule |
|---|---|
| Reference offsets | `m' − m` ∈ {−10…−3} ∪ {3…10} (300 kHz … 1 MHz on each side) |
| Guard | offsets −2, −1, 0, +1, +2 are not used |
| Usable only | a reference cell is used only if it is in the usable zone (`\|f\| ≤ 8.0 MHz`) |
| Minimum | at least **6** usable reference cells; otherwise `floor_unavailable`, no detection, no margin |
| Keep | sort the usable cells by power (dBFS) ascending and keep the lowest `⌈n/2⌉` |
| Local floor | `floor_dbfs = median(kept, dBFS)` |
| Spread | `spread_db = 1.4826 · MAD(kept, dBFS)`, `MAD = median(\|x − median(x)\|)` |
| Threshold | `threshold_db = max(4 · spread_db, 3 dB)` |
| Margin | `margin_db = channel_power_dbfs[i] − floor_dbfs` |

The local floor is needed in linear units for block aggregation: `floor_lin = 10^(floor_dbfs/10)`.

## 7. Detection (per PSD window)

Let `P_i` be the channel power of position `i` (linear or dB, the same order).

A position `i` is **detected** in a window if and only if all of the following hold:

1. `i` is in the usable zone;
2. the local floor is available and `margin_db ≥ threshold_db`;
3. local maximum with the tie rule: `P_i > P_{i−1}` **and** `P_i ≥ P_{i+1}`.

Tie rule: when two neighbours have equal power, the **lower frequency** wins (see section 18).

Neighbours `i ± 1` of every usable position always exist, because the shown positions extend beyond the usable zone.

## 8. Block (`fm_psd`, every 100 PSD windows)

Block `k` covers PSD windows `100k … 100k + 99`. The last block of a finite run may be partial: it is aggregated
over the windows it has, and `windows` gives the count.

For each position `i` in the block:

| Quantity | Definition |
|---|---|
| `windows` | number of PSD windows in the block |
| `detection_fraction` | detected windows / windows |
| `channel_power_dbfs` | `10·log10(mean of C over windows)` (mean of linear values) |
| `local_floor_dbfs` | `10·log10(mean of floor_lin over the windows where the floor is available)`; `null` if none |
| `threshold_db` | mean of `threshold_db` over the windows where the floor is available; `null` if none |
| `margin_db` | `10·log10(mean C) − local_floor_dbfs`: the block-mean linear channel power over the block-mean linear floor |
| `floor_windows` | windows where the floor was available |

## 9. OBW 99 % (`fm_psd`, per block)

- Input: the block-mean linear spectrum `P̄[k]` (mean over the block's windows), analysis window
  `|f_k − f_p| ≤ 150 kHz`, DC-masked bins excluded.
- Cumulative power in ascending frequency, inclusive (`S[k] = Σ_{j ≤ k} P̄[j]` over the analysis bins), with
  `T = S[last]`. `f_lo` = centre frequency of the first bin with `S[k] ≥ 0.005·T`; `f_hi` = centre frequency of the
  first bin with `S[k] ≥ 0.995·T`. No interpolation. `obw_khz = (f_hi − f_lo)/1000`.
- No floor subtraction.
- Status, in this order:
  1. `not_measured` if `detection_fraction < 0.5`;
  2. `invalid_low_margin` if `margin_db < measurement_min_margin_db` or `margin_db` is `null` (no floor window);
  3. `ok` otherwise (`obw_khz` is a number; otherwise `null`).

## 10. Demodulation (`fm_demod`, on demand)

| Stage | Contract |
|---|---|
| Channel | `freq_xlating_fft_filter_ccc`, FFT implementation of the same linear-phase FIR, decimation **50** → 400 000 S/s (from 20 MS/s). Taps from `firdes.low_pass_2(1, 20e6, 115e3, 30e3, 60, WIN_KAISER)`: cutoff **115 kHz**, transition **30 kHz**, 60 dB stopband |
| Discriminator | `quadrature_demod_cf`, gain `fs_mpx/(2π)` with `fs_mpx = 400 000` → output MPX in Hz |
| Window | **20 ms = 8000 samples** |
| Per window | `d = mpx − mean(mpx)`; `peak_hz = max\|d\|`; `p99_hz = 99th percentile of \|d\|`; `offset_hz = mean(mpx)` (includes the HackRF ppm error, about ±2 kHz) |
| Retune | the channel frequency is set by the entry; on a retune the next **50 ms (20 000 samples at 400 kS/s)** are discarded before windowing |
| Flags | `startup`: first 2 windows after the start or after a retune. `phase_near_wrap`: any `\|mpx\| ≥ 180 kHz` in the window. `nonfinite`: any NaN or Inf in the window. |
| Off | the branch is idle: no computation, no messages |
| Audio | MPX → low-pass FIR `firdes.low_pass_2(1, 400e3, 15e3, 4e3, 60, WIN_KAISER)` (**15 kHz**, transition 4 kHz, 60 dB), at 400 kS/s (removes pilot, stereo and RDS) → rational resampler 400 k → 48 k (interpolation 3, decimation 25) → `analog.fm_deemph` (75 µs) → `multiply_const` (volume, scaled from Hz to audio units by `1/75 000`) → `audio.sink` at 48 kHz with `ok_to_block = False`. Audio is mono (L+R). |
| Pilot | none in phase 1 |

Window validity for aggregation: a window is valid when none of `startup`, `phase_near_wrap`, `nonfinite` is set.

Demod window time: `t_samples` is the source sample index (20 MS/s) at the window end, computed from the stream tags:
`t_samples = last t_samples tag value + 50 · (400 kS/s samples since that tag)`. While the branch is off it discards
samples but still reads the tags, so the index stays right after an off period or a retune. Block `k` covers source
samples `[k·199 884 800, (k+1)·199 884 800)`. A demod window belongs to the block that contains its `t_samples`.

## 11. Deviation aggregation (`fm_records`, per block and demodulated position)

Over the **valid** demod windows of the block (section 10). If a frequency was visited more than once in the
block, only its latest tuning/enable session is aggregated, so returning to a frequency never mixes visits.

| Field | Definition |
|---|---|
| `dev_p99_hz` | 99th percentile of the window `p99_hz` values |
| `dev_range_lo_hz`, `dev_range_hi_hz` | 0.5th and 99.5th percentiles of pooled signed `d` samples, from a merged histogram with 250 Hz centers (±125 Hz sample quantization) |
| `dev_over_75khz_pct` | `100 × count(abs(d) > 75000) / valid sample count`; exact count before histogram quantization |
| `dev_session` | most recent tuning/enable session observed for this frequency in the block, or `null` if not measured |
| `dev_peak_hz` | maximum of the window `peak_hz` values (**report only**, not used for judgement: multipath clicks) |
| `dev_offset_hz` | median of the window `offset_hz` values |
| `dev_valid_windows` | number of valid windows |
| `dev_total_windows` | number of demod windows of the block (all, valid or not) |

Gate, in this order:

1. position not demodulated in the block → `dev_status: "not_measured"`, all values `null`;
2. block margin of that position (section 8) below `measurement_min_margin_db` or `null` (no floor window) → `invalid`,
   `dev_reason: "low_margin"`, values `null`;
3. no valid window → `invalid`, `dev_reason: "no_valid_windows"`, values `null`;
4. otherwise `ok`, `dev_reason: null`.

`fm_demod_test` (no PSD, no records) retains its **ungated** P99 and peak traces.
For an invalid measurement, the numeric measurements and both window counts are `null`. The session remains
available to tie the reason to the active selection.

## 12. PMT messages

Field types: `u32`, `u64`, `f64`, `bool`, `str`, and vectors `f32[n]`, `bool[n]`, `u32[n]`, `str[n]` of n values (`NaN` in
`f32[n]` where a value is not available).

**`psd_window`**, every PSD window (`fm_psd`, about 10 per second):

| Field | Type | Unit | Meaning |
|---|---|---|---|
| `window` | u32 | | PSD window index since start |
| `t_samples` | u64 | samples | source sample index at the window end |
| `loop_boundary` | bool | | the window contains a database loop wrap; may be **one window late** (tag offsets are rounded through the vector chain). Display/diagnostic only: records take the block flag from `source_status` |
| `freq_mhz` | f32[197] | MHz | position frequencies (section 4) |
| `usable` | bool[197] | | usable zone (section 4) |
| `channel_power_dbfs` | f32[197] | dBFS | section 5 |
| `floor_dbfs` | f32[197] | dBFS | section 6 (`NaN` if unavailable) |
| `threshold_db` | f32[197] | dB | section 6 |
| `margin_db` | f32[197] | dB | section 6 |
| `detected` | bool[197] | | section 7 |
| `global_floor_dbfs` | f64 | dBFS | section 5 |
| `psd_dbfs` | f32[8192] | dBFS | display vector, shifted order |

**`psd_block`**, every block (`fm_psd`, every 100 windows, and the last partial block):

| Field | Type | Unit | Meaning |
|---|---|---|---|
| `block_index` | u32 | | section 8 |
| `windows` | u32 | | windows in the block |
| `block_start_s` | f64 | s | `block_index · 9.994240` relative to run start (sample based) |
| `freq_mhz` | f32[197] | MHz | as above |
| `usable` | bool[197] | | as above |
| `detection_fraction` | f32[197] | | section 8 |
| `channel_power_dbfs` | f32[197] | dBFS | section 8 |
| `local_floor_dbfs` | f32[197] | dBFS | section 8 (`NaN` if none) |
| `threshold_db` | f32[197] | dB | section 8 |
| `margin_db` | f32[197] | dB | section 8 |
| `floor_windows` | u32[197] | | section 8 |
| `obw_khz` | f32[197] | kHz | section 9 (`NaN` if not `ok`) |
| `obw_status` | str[197] | | `ok`, `invalid_low_margin`, `not_measured` |

**`source_status`**, every PSD window length (`fm_source`, every 1 998 848 source samples, aligned with the PSD
windows; values are run-to-date unless noted):

| Field | Type | Unit | Meaning |
|---|---|---|---|
| `t_samples` | u64 | samples | source sample index at the end of the interval |
| `clip_pct` | f64 | % | run-to-date clip % (section 2) |
| `peak_dbfs` | f64 | dBFS | run-to-date peak (section 2) |
| `overflows` | u32 or null | | run-to-date overflow count (section 2) |
| `dc_i`, `dc_q` | f64 | full scale | run-to-date DC estimate removed by `correctiq` |
| `loop_boundary` | bool | | a database loop wrap fell in this interval |
| `amp_db`, `lna_db`, `vga_db` | u32 or null | dB | gains; `null` unless `--real` |
| `warnings` | str[n] | | warnings raised so far (`clipping`, `weak_peak`) |
| `centre_hz` | u64 | Hz | source centre (from metadata for `--database`) |
| `sample_rate_hz` | u64 | S/s | source rate |
| `source` | str | | `hackrf`, `synth` or `database` |
| `source_detail` | str | | JSON text: `capture`, `meta` path, or `synth_truth` file |

`fm_records` takes the run-to-date values of the last `source_status` of a block for the record fields, and sets the
block flags `overflow` (the count grew during the block) and `loop_boundary` (any interval of the block had it).

**`record_block`**, every block (`fm_records`, after writing the block's lines): `block_index` (u32) and `records`
(list of the record objects of section 13 for that block, the same content as the lines written). It feeds the
measurement table of the panel.

**`demod_window`**, every 20 ms (`fm_demod`, enabled only):

| Field | Type | Unit | Meaning |
|---|---|---|---|
| `window` | u32 | | demod window index since start |
| `t_samples` | u64 | samples | source sample index at the window end |
| `freq_mhz` | f64 | MHz | demodulated position, `round(f, 1)` (joins the position of the same frequency) |
| `peak_hz` | f64 | Hz | section 10 |
| `p99_hz` | f64 | Hz | section 10 |
| `offset_hz` | f64 | Hz | section 10 |
| `session` | u64 | | tuning/enable generation, stable within a continuous visit |
| `hist_start_hz`, `hist_step_hz`, `hist_counts` | int, int, u16 vector | Hz, Hz, samples | first occupied center, 250 Hz step and counts for the signed `d` histogram; supplied for valid windows |
| `over_75khz_count` | u32 | samples | exact count of valid window samples with `abs(d) > 75000` |
| `startup` | bool | | section 10 |
| `phase_near_wrap` | bool | | section 10 |
| `nonfinite` | bool | | section 10 |
| `loop_boundary` | bool | | a `loop_boundary` tag fell in the window |

In the full flow the same port can carry an internal progress-only PMT with `watermark_samples` (u64). It
means that no later demod metric message belongs to a sample index below that mark. It lets full blocks close
when demodulation is off without treating the progress ticks as measurements.

## 13. `records.ndjson`

One JSON object per line, **one line per block per position** that is **detected in the block**
(`detection_fraction > 0`) **or listed** in `manizales_stations.json` (`licensed: true`). Written every block
(about 10 s). Lines are written with `json.dumps(..., allow_nan=False)`: non-finite values are `null`.

Fields:

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | int | `1` |
| `run_id` | str | section 2 |
| `units` | str | `"dBFS"` |
| `calibration` | str | `"none"` |
| `mark` | str | `"FOR SCREENING ONLY"` |
| `screening_only` | bool | `true` |
| `source` | str | `"hackrf"`, `"synth"` or `"database"` |
| `block_index` | int | section 8 |
| `block_start_s` | float | s from run start |
| `block_start_utc` | str | run start (UTC, ISO 8601) + `block_start_s` |
| `windows` | int | windows in the block |
| `freq_mhz` | float | one decimal, joins `frecuencia_mhz` of the ANE database |
| `edge` | bool | edge zone (never detected) |
| `licensed` | bool | listed in `manizales_stations.json` |
| `license` | object or null | `call_sign`, `station_class`, `power_kw` (licensed power, not comparable with dBFS), `status` (`ASIGNADO` or `PROYECTADO`), `licensed_in`, `licensed_dane`, `ane_id`; `null` if not listed |
| `ane_match` | str | `local`, `pending`, `national_candidates`, `no_catalog_match`, `catalog_unavailable` or `not_evaluated` |
| `ane_candidate_count` | int or null | national candidates after persistence when there is no local match; `0` for `no_catalog_match`, `null` before confirmation or when not applicable |
| `ane_local_matches` | list | local matches with `ane_id`, `freq_mhz`, `status`, `call_sign`, `licensed_in` and `licensed_dane`; empty unless the comparison is `local` |
| `detection_fraction` | float | section 8 |
| `channel_power_dbfs` | float or null | section 8 |
| `local_floor_dbfs` | float or null | section 8 |
| `threshold_db` | float or null | section 8 |
| `margin_db` | float or null | section 8 |
| `obw_khz` | float or null | section 9 |
| `obw_status` | str | section 9 |
| `dev_status` | str | `ok`, `invalid` or `not_measured` (section 11) |
| `dev_reason` | str or null | `low_margin`, `no_valid_windows`, or `null` |
| `dev_p99_hz` | float or null | section 11 |
| `dev_range_lo_hz`, `dev_range_hi_hz`, `dev_over_75khz_pct` | float or null | section 11 |
| `dev_session` | int or null | section 11 |
| `dev_peak_hz` | float or null | section 11, report only |
| `dev_offset_hz` | float or null | section 11 |
| `dev_valid_windows` | int or null | section 11 |
| `dev_total_windows` | int or null | section 11 |
| `clip_pct` | float | run-to-date clip % (section 2) |
| `overflows` | int or null | run-to-date overflow count (section 2) |
| `dc_i`, `dc_q` | float | run-level DC estimate (section 2) |
| `amp_db`, `lna_db`, `vga_db` | int or null | gains; `null` unless `source` is `hackrf` |
| `measurement_min_margin_db` | float | effective minimum PSD margin for OBW and deviation |
| `quality_flags` | list of str | subset of `clipping`, `weak_peak`, `overflow` (block has overflows), `loop_boundary` (block contains a wrap) |

Example (one line, wrapped here for reading; in the file it is a single line):

```json
{"schema_version": 1, "run_id": "20261204_101500_hackrf", "units": "dBFS", "calibration": "none",
 "mark": "FOR SCREENING ONLY", "screening_only": true, "source": "hackrf", "block_index": 3,
 "block_start_s": 29.98272, "block_start_utc": "2026-12-04T10:15:29.982720Z", "windows": 100,
 "freq_mhz": 99.7, "edge": false, "licensed": true,
 "license": {"call_sign": "HJB65", "station_class": "C", "power_kw": 5.0, "status": "ASIGNADO",
             "licensed_in": "VILLAMARÍA", "licensed_dane": "17873", "ane_id": 840},
 "ane_match": "local", "ane_candidate_count": null,
 "ane_local_matches": [{"ane_id": 840, "freq_mhz": 99.7, "status": "ASIGNADO", "call_sign": "HJB65",
                        "licensed_in": "VILLAMARÍA", "licensed_dane": "17873"}],
 "detection_fraction": 1.0, "channel_power_dbfs": -38.41, "local_floor_dbfs": -61.02,
 "threshold_db": 3.0, "margin_db": 22.6, "obw_khz": 182.4, "obw_status": "ok",
 "dev_status": "ok", "dev_reason": null, "dev_p99_hz": 52310.5, "dev_peak_hz": 61822.0,
 "dev_session": 1, "dev_range_lo_hz": -50800.0, "dev_range_hi_hz": 53400.0, "dev_over_75khz_pct": 0.0,
 "dev_offset_hz": -842.1, "dev_valid_windows": 498, "dev_total_windows": 499,
 "clip_pct": 0.0, "overflows": 0, "dc_i": 0.0012, "dc_q": -0.0008,
 "amp_db": 14, "lna_db": 32, "vga_db": 20, "measurement_min_margin_db": 20.0, "quality_flags": []}
```

The values above are illustrative (the format, not a measurement).

## 14. `summary.json`

Written once at the end of the run (finite run or window closed). Fields:

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | int | `1` |
| `run_id`, `started_utc`, `ended_utc` | str | |
| `units`, `calibration`, `mark`, `screening_only` | | as in section 13 |
| `source` | str | `hackrf`, `synth`, `database` |
| `source_detail` | object | `capture` (database), `meta` path (database, if `--meta`), `synth_truth` file (synth) |
| `centre_hz` | int | 97 700 000 live and synth, 98 000 000 database |
| `sample_rate_hz` | int | 20 000 000 |
| `baseband_filter_hz` | int | 20 000 000 |
| `gains` | object or null | `amp_db`, `lna_db`, `vga_db` (`null` unless `hackrf`) |
| `measurement_min_margin_db` | float | effective minimum PSD margin for OBW and deviation |
| `fft_size` | int | 8192 |
| `window_s_actual` | float | 0.0999424 |
| `block_windows` | int | 100 |
| `block_s` | float | 9.99424 |
| `run` | object | `seconds_requested` (`null` if none), `seconds_actual` (sample based: samples / fs), `windows`, `blocks`, `partial_block_windows` |
| `overflows` | int or null | section 2 |
| `clip_pct` | float | section 2 |
| `peak_dbfs` | float | section 2 |
| `dc_i`, `dc_q` | float | section 2 |
| `global_floor_dbfs_median` | float | median over the run of the global floor (context) |
| `warnings` | list of str | `clipping`, `weak_peak`, others added by blocks |
| `files` | list of str | files written in the run folder, e.g. `records.ndjson`, `summary.json` |

Example:

```json
{"schema_version": 1, "run_id": "20261204_101500_hackrf", "started_utc": "2026-12-04T10:15:00Z",
 "ended_utc": "2026-12-04T10:16:00Z", "units": "dBFS", "calibration": "none",
 "mark": "FOR SCREENING ONLY", "screening_only": true, "source": "hackrf",
 "source_detail": {}, "centre_hz": 97700000, "sample_rate_hz": 20000000,
 "baseband_filter_hz": 20000000, "gains": {"amp_db": 14, "lna_db": 32, "vga_db": 20},
 "measurement_min_margin_db": 20.0,
 "fft_size": 8192, "window_s_actual": 0.0999424, "block_windows": 100, "block_s": 9.99424,
 "run": {"seconds_requested": 60, "seconds_actual": 60.02, "windows": 600, "blocks": 6,
         "partial_block_windows": 0},
 "overflows": 0, "clip_pct": 0.0, "peak_dbfs": -4.3, "dc_i": 0.0012, "dc_q": -0.0008,
 "global_floor_dbfs_median": -70.5, "warnings": [],
 "files": ["records.ndjson", "summary.json"]}
```

The values above are illustrative.

## 15. Parameter table

| Parameter | Value | Unit | Used by |
|---|---|---|---|
| Sample rate `fs` | 20 000 000 | S/s | source, PSD, demod (÷50) |
| Centre (live) | 97 700 000 | Hz | source, PSD, records |
| Centre (synth) | 97 700 000 | Hz | source |
| Centre (database) | 98 000 000 | Hz | source (from metadata) |
| `--capture` | 1 (default), 1…19 | index | source (database) |
| Baseband filter | 20 000 000 | Hz | source |
| `--amp` | 0 or 14 (default 14) | dB | source |
| `--lna` | 0…40, step 8 (default 32) | dB | source |
| `--vga` | 0…62, step 2 (default 20) | dB | source |
| Clip threshold | 0.99 | full scale | source |
| Clip warning | > 0 | % | source, summary |
| Weak peak warning | < −20 | dBFS | source, summary |
| FFT size `N` | 8192 | points | PSD |
| FFT window | Blackman-Harris (4-term) | | PSD |
| Frames per window | 244 | frames | PSD |
| PSD window | 0.0999424 | s | PSD, summary |
| Block length | 100 | windows | PSD, records |
| Block length | 9.99424 | s | PSD, records |
| Raster step | 100 000 | Hz | PSD, records |
| Usable half zone | 8 000 000 | Hz | PSD |
| Shown half zone | 9 800 000 | Hz | PSD, records |
| Channel half width | 100 000 | Hz | PSD |
| DC mask half width | 30 000 | Hz | PSD |
| Reference offsets | 3…10 | raster steps (300 kHz…1 MHz) | local floor |
| Guard offsets | 1, 2 | raster steps | local floor (excluded) |
| Minimum reference cells | 6 | cells | local floor |
| Kept cells | `⌈n/2⌉` (lowest) | cells | local floor |
| MAD scale | 1.4826 | | local floor |
| Threshold factor | 4 | × spread | detection |
| Threshold minimum | 3 | dB | detection |
| Global floor percentile | 10 | % | global floor (context) |
| Percentile / median method | numpy default (linear interpolation; even-count median = mean of the two middle values, in the units the section states) | | all |
| OBW minimum detection fraction | 0.5 | fraction of windows | OBW |
| Measurement minimum margin | 20 by default | dB | OBW and deviation gate; both launchers accept `--measurement-min-margin-db` |
| OBW analysis half width | 150 000 | Hz | OBW |
| OBW low / high points | 0.5 / 99.5 | % | OBW |
| Demod decimation | 50 | | demod |
| Demod rate | 400 000 | S/s | demod |
| Demod FIR cutoff | 115 000 | Hz | demod |
| Demod FIR transition | 30 000 | Hz | demod |
| FIR design (channel and audio) | `low_pass_2`, Kaiser, 60 dB stopband | | demod |
| Demod window | 8000 (20 ms) | samples | demod |
| Retune discard | 20 000 (50 ms) | samples | demod |
| Startup windows | 2 | windows | demod |
| Phase wrap limit | 180 000 | Hz | demod |
| Deviation percentile | 99 | % | demod, records |
| Demod enabled at start | false (off) | | demod |
| Demod frequency at start | 99.7 (range: usable positions, step 0.1) | MHz | demod |
| Volume | 0.5 (range 0…1) | | demod audio |
| Audio LPF cutoff / transition | 15 000 / 4 000 | Hz | demod audio |
| Audio scale | 1 / 75 000 | 1/Hz | demod audio |
| Audio resampler | 3 / 25 (400 k → 48 k) | interp / decim | demod audio |
| De-emphasis | 75 | µs | demod audio |
| Audio rate | 48 000 | Hz | demod audio |
| Records schema | 1 | | records, summary |
| Stations file | `manizales_stations.json` (flow folder) | path | records, panel, PSD (display line "licensed not detected") |
| Database repository | `https://raw.githubusercontent.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz/main/` | URL | source (database) |
| Database cache | `runs/inputs/` (flow folder) | path | source (database) |
| Run folder | `--work`, default `runs/<run_id>/` | path | records |
| Run id / start UTC | set by `fm_records` at start (section 2) | | records, summary |
| `--synth-gain` | 0 (default) | dB | source (synth) |
| Synth ripple | ±1, period 1 500 000 | dB, Hz | source (synth) |
| Synth floor | −60 (effective ≈ −59.6 with int8 noise) | dBFS per 200 kHz | source (synth) |
| Synth DC | 0.01 + 0.005j | full scale | source (synth) |
| `--synth-iq-gain`, `--synth-iq-phase` | 0, 0 (default; limits ±3 dB, ±20°) | dB, degrees | source (synth) |

## 16. Operator panel (Qt, display only)

No verdicts are shown; only measurements next to references.

| Element | Contract |
|---|---|
| Full-width spectrum | `qtgui.vector_sink_f`, 8192 points, x = RF MHz, y −120…0 dBFS. Lines: `psd_dbfs`; `floor_bin_dbfs` and `thr_bin_dbfs` = local floor and floor + threshold of the position that owns each bin, converted to per-bin scale by `− 10·log10(bins_total)` of that channel (step shape; `NaN`→ −200 where unavailable); `det_bin_dbfs` = `psd_dbfs` on the bins of detected channels, −200 elsewhere. Edge zone shaded, DC marked. |
| Waterfall | Below and aligned to the spectrum canvas, with the same RF span and frequency selection. Reuses `psd_dbfs` from `psd_window`; no second FFT. Fixed −110…−40 dBFS scale, 100 windows (~10 s), newest at top. Unfilled or dropped display rows are blank. Peak pooling preserves short or narrow signals when downscaling. |
| Refresh | every PSD window |
| Display outputs of `fm_psd` | four 8192-point vectors feed the spectrum. The five 197-point per-position vectors are still available to the standalone PSD diagnostic and are drained in `fm_full`. All nine are computed from the same window as `psd_window` and are never read by records. |
| Station chooser | `qtgui` chooser built from `manizales_stations.json` at start, labels `"99.7 HJB65"`, sorted by frequency, plus `"manual"`. With `"manual"`, the frequency comes from a `qtgui` entry in MHz (100 kHz step). The demod frequency must be a usable position (section 2). |
| Demod controls | on/off (default off), volume 0…1 (default 0.02 in the full panel, independent of system volume) |
| Deviation card | Latest record matching the active frequency and session. Shows `dev_p99_hz` in kHz and `100 × dev_p99_hz / 75000`, signed range in Hz, and exact exceedance percent. No graph or compliance verdict. Clears immediately on retune or disable, including retuning back to the same frequency. |
| Measurement table | Qt table in `fm_full`, refreshed by each `record_block` message from `fm_records`: `freq_mhz`, ANE comparison from the record, detection %, channel power, margin, OBW and status. Rows: the same positions as `records.ndjson`. |

### ANE catalog comparison

At initialization `fm_records` reads the national SQLite database in read-only mode, projecting only the
required columns with `88 <= frecuencia_mhz < 108`. There is no SQLite access in window or block processing.
Local service means DANE `17001` either on the station or in its service-area table. Local matches are shown
immediately, regardless of presence. Unmatched signals qualify for the national lookup in memory after two
consecutive complete 100-window blocks with `detection_fraction >= 0.5` in each. Missing, partial or
nonqualifying blocks break the streak. Excluded positions are not evaluated. No match means no record at that
frequency in this copy of the catalog. A match is by frequency, not transmitter identity or a verdict.

## 17. Out of scope in phase 1

- Alerts and compliance rules (over-modulation, over-bandwidth, inferred absence and projected channels on air):
  beyond the catalog comparison increment.
- Pilot 19 kHz, ACR ±200 / ±400 kHz, spectral centroid offset, RDS (gr-rds).
- Report, WAV evidence clips, SHA256SUMS, per-stage graphs 01–06 and their intermediate files.
- Automatic gain selection (gains are set by flag). New recordings. Per-station baselines. ppm correction.
- Live chooser of detected stations (the chooser lists licensed stations; the manual entry covers the rest).
- Compliance verdicts in the panel (traffic light): next phase, with the rules.
- AM, other services, a second span, a band sweep, several demodulated stations at once.
- Opus/TCP streaming. Absolute power (dBm) or any calibration.

## 18. Decisions where the plan is silent or inconsistent

| Point | Plan | This file | Reason |
|---|---|---|---|
| Tie rule | not in the plan; T1 orchestrator decision "the lower frequency wins" | `P_i > P_{i−1}` and `P_i ≥ P_{i+1}` (lower wins) | This formula makes the lower frequency win a tie |
| Reference offsets | "±250 kHz … ±1 MHz" | 300 kHz … 1 MHz (±3…±10 positions), guard ±100/±200 kHz | T1 orchestrator decision: the first position beyond 250 kHz on the 100 kHz raster |
| Edge zone limit | "8–10 MHz" | 8.0 < \|offset\| ≤ 9.8 MHz (197 positions) | Whole ±100 kHz band must lie in the FFT |
| Lower half | "keep the lower half" | `⌈n/2⌉` lowest cells | Defined for odd counts |
| Overflows | not defined | source-reported count, `null` if not exposed | Sibling flows do not count them |
| Phase-1 alerts | the plan's metrics table lists over-bandwidth and over-modulation alerts | not phase-1 outputs | Revision 3 scope |
| Records period | "every 10 s" | one record per block (100 windows = 9.994 s) | Blocks are the unit of aggregation |
| Clip and peak measured on | not defined | raw samples for clip; DC-removed for peak | Clip is an ADC property |
| Source quality to records | not defined | `source_status` message (section 12) | `fm_records` only joins messages |
| Null margin | not defined | treated as below the measurement minimum (`invalid_low_margin`, `low_margin`) | No floor means no evidence of a strong signal |
| Audio LPF | 15 kHz in the architecture | 15 kHz, transition 4 kHz, mono | Removes pilot, stereo and RDS before the speaker |
| Synth centre | not defined | 97 700 000 Hz, as live | Same raster and DC position as the live run |
| Window flags vs plan gate | plan: "no `startup` / `phase_near_wrap`; else `invalid`" | flagged windows are dropped; the block is `ok` if at least one valid window remains | Per-window flags, per-block result |
| Edge-position floor | not defined | computed for display; edge positions are never detected, so OBW is `not_measured` and the demod refuses them | Floor is useful in the plots |
| Stream tags for time | not defined | `t_samples` and `loop_boundary` tags from `fm_source` (section 2) | The demod branch can be off |
| Synthetic floor and ripple | not defined | −60 dBFS per 200 kHz, ±1 dB ripple; truth includes the floor | Clear of int8 quantisation noise; ±3 dB crests would pass the 3 dB threshold |
| `weak_peak` timing | "warn when the peak is below −20 dBFS" | evaluated per block on the run-to-date peak, not latched | Start-up samples must not flag the whole run |
| Late PSD loop flag | not defined | `psd_window.loop_boundary` may be one window late | GNU Radio rounds tag offsets through `stream_to_vector`/`integrate`; the flag gates nothing |
| Finite-run hand-over | not defined | After `wait()`, the launcher replays recent PSD, source and demod messages, deduplicates by block/window/sample index, and writes the final partial block and summary | Messages published near the end of a run, or from `stop()`, may not be delivered |
| Equal stations 200 kHz apart | not defined | known limitation: one detection at the middle position | Channels of ±100 kHz overlap; the ANE does not assign 200 kHz spacing in one area |

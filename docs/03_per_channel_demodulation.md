# 03 · Per-Channel Demodulation

[Previous: Channelization & Tracking](02_channelization_tracking.md) · [Pipeline overview](../README.md) · [Next: Compliance Measurand Estimation](04_compliance_measurand_estimation.md)

**Quadrature Demod** converts tracked IQ into the FM multiplex signal (MPX), scaled to instantaneous frequency deviation in hertz. The measurement branch preserves the full MPX. The audio branch does not feed the rule engine.

## Connections

```mermaid
flowchart LR
    iq["02 · Tracked IQ · 400 kS/s"]
    quad["Quadrature Demod · gain = Fs / 2π"]
    mpx["Full MPX in Hz"]
    next["04 · MPX windows for measurement"]
    fft["QT GUI Frequency Sink · MPX"]
    low["Low Pass Filter · 15 kHz · decimate by 8"]
    deemph["FM Deemphasis · 75 µs"]
    gain["Multiply Const · 1/75,000"]
    waveform["QT GUI Time Sink · mono at 50 kS/s"]

    iq --> quad
    quad --> mpx
    mpx --> next
    mpx --> fft
    mpx --> low
    low --> deemph
    deemph --> gain
    gain --> waveform

    classDef processing fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    class quad,low,deemph,gain processing
```

## Blocks and failure modes

| Problem | How the graph handles it |
|---|---|
| Losing the pilot or subcarriers before measurement | The full discriminator output branches off before low-pass filtering or deemphasis. The FFT shows the 19 kHz pilot and the 57 kHz region. |
| Large discriminator excursions during low signal level | The continuous graph supplies aligned IQ to stage 04. The batch graph saves per-sample power through **Complex to Mag²** beside `mpx.f32`. No power squelch removes samples, so evidence stays aligned with measurements. |
| Audio processing changes measurement values | The 15 kHz filter with 3 kHz transition, decimation by 8, and deemphasis are only for the mono waveform. That branch has its own delay and is not deviation evidence. |
| Mistaking a spectral feature for RDS identification | The batch graph's 54–60 kHz band-pass branch saves `rds_band.f32` for inspection. It does not decode or validate RDS groups. The synthetic 57 kHz tone is a filter test, not an RDS message. |

```text
mpx[n]   = F_channel/(2π) · arg(y[n] · conj(y[n-1]))    [Hz]
power[n] = real(y[n])² + imag(y[n])²
H_audio(s) = 1 / (1 + s · τ)
F_audio = 400,000 / 8 = 50,000 samples/s
```

The phase argument wraps at ±π. At 400 kS/s, instantaneous deviation near ±200 kHz is ambiguous. Stage 04 flags windows before that limit. True stereo recovery would require pilot synchronization and separate L+R and L−R processing. Station identification would require an RDS decoder and validation. [Quadrature Demod implementation](https://github.com/gnuradio/gnuradio/blob/v3.10.12.0/gr-analog/lib/quadrature_demod_cf_impl.cc) · [gr-rds project](https://github.com/bastibl/gr-rds)

## Open in GNU Radio Companion

```bash
./tools/live.py --source dataset --stage 3 --edit
./tools/open_grc.py grc/fm03_per_channel_demodulation.grc
```

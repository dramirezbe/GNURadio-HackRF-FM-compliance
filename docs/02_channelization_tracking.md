# 02 · Channelization & Tracking

[Previous: Wideband Acquisition](01_wideband_acquisition.md) · [Pipeline overview](../README.md) · [Next: Per-Channel Demodulation](03_per_channel_demodulation.md)

This stage translates and isolates the selected station, then tracks a small apparent residual frequency offset. It does not discover stations. The main channel leaves at **400 kS/s** in both modes.

## Connections

```mermaid
flowchart LR
    iq["01 · Conditioned wideband IQ"]
    tune_cfg["RF center, selected station, and sample rate"]
    mixer["Frequency Xlating FIR Filter"]
    select_fir["Low Pass Filter · decimate by 5"]
    window["Stream to Vector · 8,000 IQ samples"]
    track["Python NCO tracker"]
    stream["Vector to Stream"]
    fft["QT GUI Frequency Sink · selected station"]
    demod["03 · Quadrature Demod"]
    meter["04 · Aligned channel IQ for power and evidence"]

    iq --> mixer
    tune_cfg -.->|"Translation = station minus center"| mixer
    mixer -->|"2 MS/s"| select_fir
    select_fir -->|"400 kS/s"| window
    window --> track
    track --> stream
    stream --> fft
    stream --> demod
    track --> meter

    classDef processing fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    class mixer,select_fir,window,track,stream processing
```

## Blocks and failure modes

| Problem | How the graph handles it |
|---|---|
| Images and DC before tuning | The input in continuous mode is already conditioned. The batch graph applies the same **Remove DC Spike** and conjugate-image cancellation while reading raw `wide.c64`. [Preprocessing details](iq_preprocessing.md) |
| Aliasing and adjacent stations | The continuous DDC first translates to baseband and decimates to 2 MS/s. The second FIR uses a configured 115 kHz cutoff and 30 kHz transition. Decimation by 5 leaves a ±200 kHz output Nyquist range. |
| Inconsistent channel rate across inputs | Input rates of 2, 8, and 20 MS/s reach 400 kS/s in both modes. The batch implementation instead uses a single DDC per channel with decimation by 5, 20, or 50 and a 60 dB nominal stopband design target. |
| Transients or unintended tracker updates | The batch graph uses **Skip Head** to discard the first 8,000 channel samples. The continuous tracker holds its correction during loop-boundary and startup windows, or when the estimate is out of range or the IQ power is too low. |

In batch mode two DDC branches write `channel.c64` for the tracked station and `adjacent.c64` for the comparison frequency. **Only the tracked station feeds demodulation.** The batch tracker writes `tracking.ndjson`. The continuous graph computes only the main channel and sends its tracked vectors directly to stage 04.

## Translation and tracking equations

```text
u[n] = x[n] · exp(-j · 2π · (f_station - fc) · n / Fs)
v[m] = (h * u)[mD]
offset[k] ≈ F_channel/(2π) · mean(arg(v[n] · conj(v[n-1])))
c[k+1] = c[k] + clip(0.25 · (offset[k] - c[k]), -100, +100) Hz
y[n] = v[n] · exp(-j · θ[n]), where Δθ = 2π · c[k] / F_channel
```

Window `k` uses the previously computed correction. The tracker updates only with finite IQ, mean digital power at least `1e-4`, and a residual estimate within ±2,500 Hz. It keeps phase continuous across corrections. The estimate blends receiver error, transmitter error, modulation, and interference. It is not a calibrated carrier-frequency measurement. Batch preparation accepts `--no-track` to keep the diagnostic without applying correction.

A wide signal or overlapping neighbor can bias deviation estimates. A [Polyphase Channelizer](../../channelization-skills-gnu/docs/gnuradio-experiment-evidence.md) is a candidate if many channels need to run simultaneously, but its port order and channel responses need verification. [GNU Radio Frequency Xlating FIR Filter](https://wiki.gnuradio.org/index.php?title=Frequency_Xlating_FIR_Filter)

## Open in GNU Radio Companion

```bash
./tools/live.py --source dataset --stage 2 --edit
./tools/open_grc.py grc/fm02_channelization_tracking.grc
```

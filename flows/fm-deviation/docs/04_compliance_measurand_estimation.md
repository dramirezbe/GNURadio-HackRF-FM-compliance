# 04 · Compliance Measurand Estimation

[Previous: Per-Channel Demodulation](03_per_channel_demodulation.md) · [Pipeline overview](../README.md) · [Next: Rule Evaluation & Alerting](05_rule_evaluation_alerting.md)

This stage computes **exploratory measurands** from aligned 20 ms windows. Every output retains its channel sample index and quality status, including windows where modulation cannot be measured reliably.

## Connections

```mermaid
flowchart LR
    mpx["03 · MPX in Hz"]
    vectors["Stream to Vector · 8,000 MPX samples"]
    iq["02 · Tracked IQ vectors · same window"]
    power["Complex to Mag² · vector power"]
    measure["Embedded Python · alignment, quality, and measurands"]
    plot["QT GUI Time Sink · peak deviation in kHz"]
    next["05 · Rule engine"]
    archive["06 · Evidence uses the original tracked IQ window"]

    mpx --> vectors
    vectors -->|"Input 0 · MPX samples"| measure
    iq --> power
    power -->|"Input 1 · digital power samples"| measure
    iq -->|"Input 2 · complex IQ"| measure
    measure -->|"Peak deviation or NaN if invalid"| plot
    measure -->|"PMT record and IQ payload in the full graph"| next
    next -.->|"IQ payload preserved with the decision"| archive

    classDef processing fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    class vectors,power,measure processing
```

The continuous graph emits one peak-deviation value per window for the display and forwards PMT messages when the downstream stages are present. The batch graph reads `mpx.f32` and `channel_power.f32` through two **File Source** blocks, forms synchronized vectors, and writes `measurands.ndjson`. Batch evidence later uses the sample indices to locate the IQ in `channel.c64`.

## Quality filters

| Condition | Quality flag or outcome |
|---|---|
| A nonfinite MPX or power sample, or negative digital power | `nonfinite_or_invalid` |
| Mean digital IQ power below `1e-4` | `low_iq_power` |
| Any discriminator sample at or beyond ±180 kHz | `phase_near_wrap` |
| Continuous replay begins or ends a loop | `loop_boundary` for the first and last window of each loop |
| Continuous hardware acquisition is starting | `startup` for the first two windows |

Invalid windows keep their indices and have null modulation measurands. The qualification above is not an SNR estimate and does not quantify measurement uncertainty.

## Window equations

```text
P_relative = mean(power[n])
P_dB = 10 · log10(max(P_relative, 1e-15))
d[n] = mpx[n] - mean(mpx[n])
peak_hz = max(abs(d[n]))
p99_hz = percentile(abs(d[n]), 99)
mpx_mean_square_hz2 = mean(d[n]²)
pilot_amplitude_hz = (2/N) · abs(sum(d[n] · exp(-j · 2π · 19000 · n / F_channel)))
```

Mean removal keeps a steady residual frequency offset from counting as modulation, but also removes any MPX DC component. The 19 kHz correlation estimates amplitude, not stereo lock. The MPX energy in Hz² is not a standardized power measurement. IQ power is relative to `|IQ|² = 1`, not 1 mW. The output has `calibration_id=null` and `legal_eligible=false`. [GNU Radio embedded Python vectors](https://wiki.gnuradio.org/index.php?title=Python_Block_with_Vectors)

## Open in GNU Radio Companion

```bash
./tools/live.py --source dataset --stage 4 --edit
./tools/open_grc.py grc/fm04_compliance_measurands.grc
```

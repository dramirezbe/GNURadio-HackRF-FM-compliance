# 01 · Wideband Acquisition

[Pipeline overview](../README.md) · [Next: Channelization & Tracking](02_channelization_tracking.md)

Acquisition produces complex wideband IQ referenced to a known sample rate and RF center. The continuous graph chooses exactly one source. The same downstream blocks handle physical RX and replay.

## Connections

```mermaid
flowchart LR
    synth["Synthetic SigMF · 2 MS/s"]
    database["Database SigMF · 20 MS/s at 98 MHz for capture 01"]
    file["File Source · repeat signed I/Q pairs"]
    convert["IChar to Complex · scale by 1/128"]
    throttle["Throttle · use the SigMF sample rate"]
    radio["Soapy HackRF Source · RX only · 8 MS/s"]
    raw["Raw complex IQ"]
    subgraph pre["Shared DC and I/Q preprocessing"]
        dc["Remove DC Spike"]
        choose_dc["Selector · corrected or bypass"]
        direct["Multiply Const · direct gain"]
        conjugate["Conjugate"]
        image["Multiply Const · image cancellation weight"]
        sum_iq["Add · corrected IQ"]

        dc --> choose_dc
        choose_dc --> direct
        choose_dc --> conjugate
        conjugate --> image
        direct --> sum_iq
        image --> sum_iq
    end
    fft["QT GUI Frequency Sink · same FFT for both traces"]
    health["Complex to Mag² → Integrate twice → Multiply Const"]
    level["Wideband digital power · every 20 ms"]
    next["02 · Channelization & Tracking"]

    synth --> file
    database --> file
    file --> convert
    convert --> throttle
    throttle --> raw
    radio --> raw
    raw -->|"Before correction"| fft
    raw --> dc
    raw -->|"Bypass input"| choose_dc
    sum_iq -->|"After correction"| fft
    sum_iq --> next
    raw --> health
    health --> level

    classDef processing fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef output fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
    class file,convert,throttle,dc,choose_dc,direct,conjugate,image,sum_iq,health processing
    class fft,level,next output
```

The diagram is for continuous operation. In batch mode the file input is finite and uses no Throttle. Hardware batch capture uses **Head** to limit the run to `round(Fs × duration)` samples. **File Sink** saves the raw normalized IQ to `wide.c64`. In batch mode, DC and I/Q correction runs in stage 02 so the original capture remains intact. [DC and I/Q correction](iq_preprocessing.md)

## Blocks and failure modes

| Problem | How the graph handles it |
|---|---|
| Incorrect byte order or RF context | **File Source** reads bytes, not SigMF metadata. The launcher checks the single-segment format, lengths, and the SigMF hash when present. **IChar to Complex** converts signed `(I, Q)` to `(I + jQ)/128`. |
| Replay needs pacing without hardware | **Throttle** follows the recorded sample rate in continuous mode. The native conversion handles signed complex 8-bit IQ without requiring the SigMF Source block to support `ci8`. |
| Wideband level changes and possible clipping | Two **Integrate** blocks group samples without requiring one enormous scheduler window at 20 MS/s. Batch `acquisition.json` also records DC means, nonfinite counts, and the fraction near full scale. None of these certify clipping or measure dBm. |
| Receiver spurs at the tuned center | The wideband FFT displays raw and corrected IQ together. Avoid placing the desired station at DC. The preprocessor cannot recover clipped data. |
| USB drops, clock accuracy, and timestamps | The captured sample count does not prove continuity. Driver drop counters, hardware timestamps, and a traceable calibration are not implemented. |

For a window of `N = Fs/50` samples, digital power is `P = sum(I² + Q²) / N`. The FFT RF axis is `fc + fbb`, where `−Fs/2 ≤ fbb < Fs/2`. The nominal 20 MS/s recording centered at 98 MHz spans 88–108 MHz mathematically, but sensitivity is not guaranteed at the edges. The replay preparer keeps the selected channel and its guard inside the central 90% of the sample rate. [SigMF specification](https://sigmf.org/) · [Capture 01 metadata](https://github.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz/blob/main/01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-meta)

## Source profiles

- **Synthetic.** The fixture integrates instantaneous frequency, adds RF channels, noise, and DC, then rounds and clips I and Q to signed 8-bit values. It uses a 1 kHz tone with 28 or 69 kHz deviation, a 19 kHz pilot with 3 kHz amplitude, and a 57 kHz test tone with 0.9 kHz amplitude. The latter is not RDS. `truth.json` records the known drift, dropout, and deviation intervals.
- **Database.** Capture 01 is a 50 MiB IQ file with separate SigMF metadata. Choose a station seen in the wideband spectrum. A real signal at the default 98.5 MHz is not guaranteed. Keep about 300 MiB free beyond the original for a complete batch replay. [HackRF IQ database](https://github.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz)
- **HackRF One.** The laboratory starts at 8 MS/s with 5 MHz requested analog bandwidth, AMP off, and LNA and VGA at 16 dB. It uses a nominal ±2 MHz working range for selection, not the full broadcast band in a single capture. [HackRF sampling and filters](https://hackrf.readthedocs.io/en/latest/sampling_rate.html) · [Soapy HackRF source descriptor](https://github.com/gnuradio/gnuradio/blob/v3.10.12.0/gr-soapy/grc/soapy_hackrf_source.block.yml)

The synthetic generator uses the following frequency and quantization model.

```text
phase[k,n] = phase[k,n-1] + (2π/Fs) · (f[k] - fc + drift[k,n] + mpx[k,n])
x[n] = sum(A[k,n] · exp(j · phase[k,n])) + DC + noise
I8, Q8 = clip(round(128 · (I, Q)), -128, 127)
```

## Open or run

```bash
# Continuous acquisition with spectrum
./tools/live.py --source dataset --stage 1 --edit

# Bounded batch graphs
./tools/open_grc.py grc/fm01_acquire_sigmf.grc
./tools/open_grc.py grc/fm01b_acquire_hackrf.grc

# Prepare and run just stage 01 with a local recording
/usr/bin/python3 tools/run_pipeline.py --work runs/replay prepare replay   --meta /path/to/capture.sigmf-meta --station 98500000
/usr/bin/python3 tools/run_pipeline.py --work runs/replay step 1
```

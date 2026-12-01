# Continuous operation with spectrum and SigMF replay

[Pipeline overview and stage diagrams](../README.md) · [Complete Python and GRC](final_pipeline.md)

The continuous flowgraphs keep samples in memory. Each graph in `grc/live/` contains its own source and all stages up to the one named. Close the Qt window or stop the flowgraph to end processing. **Stage 06 runs all six stages in a single process.**

## Replay the HackRF database recording

Run this command from `flows/fm-deviation/`.

```bash
./tools/live.py --source dataset --capture 01 --stage 6
```

This command uses `01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-meta` and its matching `.sigmf-data`. If they are absent, it tries to download them to `runs/inputs/`. It prints the original metadata path, sample rate, RF center, and selected station. The input SHA-256 and origin are recorded in the profile and continuous report. It never substitutes a synthetic recording. [Public HackRF recordings](https://github.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz)

If the environment cannot download from GitHub, save both files in the same directory with the same base name and without a `.txt` extension. Point `--meta` to the metadata file.

```bash
./tools/live.py --source dataset --stage 6 --meta /path/to/01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-meta
```

[Metadata download page](https://github.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz/blob/main/01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-meta) · [50 MiB IQ download page](https://github.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz/blob/main/01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-data)

Capture 01 was recorded at 20 MS/s centered on 98 MHz. Use the **Wideband** tab to choose a visible station. The 98.5 MHz default guarantees a signal only in the synthetic fixture. For example, the following command selects 99.1 MHz in a new profile.

```bash
./tools/live.py --source dataset --capture 01 --stage 6 --station 99100000 --work runs/live-991
```

## Use synthetic IQ or the physical receiver

```bash
# No hardware or Internet
./tools/live.py --source synthetic --stage 6

# Only when HackRF One is connected and visible to SoapySDR
SoapySDRUtil --find=driver=hackrf
./tools/live.py --source hackrf --center 98000000 --station 98500000
```

The hardware graph uses **Soapy HackRF Source** at 8 MS/s in continuous receive mode. It does not use `Head`, Throttle, or TX. File replay uses **Throttle** at the SigMF sample rate.

## Open a stage in Companion

Add `--edit` and press **F6** in Companion. The command without `--edit` starts the Qt display directly. Replace `dataset` with `synthetic` to run without the recording.

| Last stage | Editable graph | Display or output added at this stage |
|---|---|---|
| 01 | [Wideband Acquisition](../grc/live/fm_live_01_acquisition.grc) | Raw and corrected wideband spectra, plus digital power every 20 ms. |
| 02 | [Channelization & Tracking](../grc/live/fm_live_02_channelization.grc) | Tracked 400 kS/s channel spectrum. |
| 03 | [Per-Channel Demodulation](../grc/live/fm_live_03_demodulation.grc) | MPX spectrum and mono waveform. |
| 04 | [Compliance Measurand Estimation](../grc/live/fm_live_04_measurands.grc) | Peak deviation plot at 50 windows/s. Invalid windows appear as NaN. |
| 05 | [Rule Evaluation & Alerting](../grc/live/fm_live_05_alerting.grc) | Local simulated raises and clears. |
| 06 | [Reporting & Evidence Archiving](../grc/live/fm_live_06_archive.grc) | Live report and SigMF channel IQ clips. |
| 01–06 | [Soapy HackRF graph](../grc/live/fm_live_hackrf.grc) | Complete graph with a physical source. |

## Differences from batch mode

- Playback truncates to an integer number of 20 ms windows. Capture 01 has 26,214,400 pairs, of which 26,000,000 are replayed per loop (65 windows, or 1.300 s). The 214,400 remaining pairs are omitted per loop. The first and last windows are flagged as boundaries and do not advance the rule. Hardware has no loop and flags the initial 40 ms as startup.
- The continuous DDC uses a 2 MS/s intermediate rate before decimating by 5. It processes the main channel only. The extra comparison DDC is batch-only. Raw and conditioned IQ use the same wideband FFT for visual comparison.
- Aligned IQ and measurements travel in PMT messages rather than intermediate files. Reports update about once a second and on transitions. A session retains at most 24 clips and 100 recent transitions. Earlier sessions are not automatically deleted.
- Replay targets the recorded sample rate. Reports show processed windows per second and an **inferred** input rate. They do not demonstrate bounded latency, USB continuity, or 20 MS/s on every computer.

These tests run without an interactive display.

```bash
/usr/bin/python3 tools/verify_live.py
/usr/bin/python3 tools/verify_full.py
```

The independent continuous suite used a manufactured 50 MiB fixture at 20 MS/s. The later unified suite also ran cached public capture 01 at about 50 windows/s. [Verification results](verification.md)

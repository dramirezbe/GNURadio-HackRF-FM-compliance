# FM monitoring pipeline in GNU Radio

This laboratory follows **one selected FM station** from raw IQ to a local report and evidence clips. Run the full pipeline with a HackRF One, a synthetic signal, or a recording from the HackRF SigMF database. Measurements and alerts are for laboratory use, not demonstrations of regulatory compliance.

## Pipeline overview

```mermaid
flowchart TD
    acq["01 · Wideband Acquisition"]
    chan["02 · Channelization & Tracking"]
    demod["03 · Per-Channel Demodulation"]
    measure["04 · Compliance Measurand Estimation"]
    rules["05 · Rule Evaluation & Alerting"]
    report["06 · Reporting & Evidence Archiving"]

    acq -->|"Conditioned wideband IQ and RF context"| chan
    chan -->|"Tracked channel IQ · 400 kS/s"| demod
    demod -->|"FM multiplex (MPX) in Hz"| measure
    chan -.->|"Aligned IQ vectors for power and evidence"| measure
    measure -->|"20 ms measurands, quality, and channel IQ"| rules
    rules -->|"Window decisions, transitions, and channel IQ"| report

    classDef stage fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    class acq,chan,demod,measure,rules,report stage
```

Solid arrows show the main continuous flow. The dashed arrow shows the IQ side path that bypasses demodulation so the measurement and archive blocks can use the same samples.

| Stage | Connections, formulas, and block choices | Editable batch graph |
|---|---|---|
| 01 · Wideband Acquisition | [Input paths and RF preprocessing](docs/01_wideband_acquisition.md) | [SigMF](grc/fm01_acquire_sigmf.grc) · [Soapy HackRF](grc/fm01b_acquire_hackrf.grc) |
| 02 · Channelization & Tracking | [Channel isolation and the tracking loop](docs/02_channelization_tracking.md) | [Channelization GRC](grc/fm02_channelization_tracking.grc) |
| 03 · Per-Channel Demodulation | [FM discriminator, MPX, and audio branch](docs/03_per_channel_demodulation.md) | [Demodulation GRC](grc/fm03_per_channel_demodulation.grc) |
| 04 · Compliance Measurand Estimation | [Time alignment, quality checks, and formulas](docs/04_compliance_measurand_estimation.md) | [Measurand GRC](grc/fm04_compliance_measurands.grc) |
| 05 · Rule Evaluation & Alerting | [Thresholds, persistence, and hysteresis](docs/05_rule_evaluation_alerting.md) | [Alerting GRC](grc/fm05_rule_evaluation_alerting.grc) |
| 06 · Reporting & Evidence Archiving | [Reports, sample-indexed clips, and integrity checks](docs/06_reporting_evidence_archiving.md) | [Reporting GRC](grc/fm06_reporting_evidence.grc) |

## Run the complete pipeline

From `pipeline-fm/`, run the command for your input.

```bash
/usr/bin/python3 fm_pipeline.py --synth
/usr/bin/python3 fm_pipeline.py --database --capture 01
/usr/bin/python3 fm_pipeline.py --real
```

Add `--edit` to open the selected profile in GNU Radio Companion. To open the complete diagram directly, use `gnuradio-companion grc/fm_pipeline_full.grc`. **F6** uses the synthetic profile if none was prepared.

[Standalone Python](fm_pipeline.py) · [Complete GRC](grc/fm_pipeline_full.grc) · [15 compiled flowgraphs](dist/compiled-python.zip) · [Three-mode guide](docs/final_pipeline.md)

The Qt panel shows a before/after wideband spectrum, the selected channel spectrum, the MPX spectrum and mono waveform, and peak deviation over time. For individual continuous stages, use `./tools/live.py --source dataset --stage 1 --edit` and change the stage number as needed. For a local SigMF pair use `--meta /path/to/capture.sigmf-meta`. The database mode never falls back to synthetic data. [Continuous-mode guide](docs/continuous_operation.md) · [DC and I/Q compensation](docs/iq_preprocessing.md)

## Reproduce a batch run

The batch graphs save intermediate files so you can inspect each stage independently. Run the following commands from `pipeline-fm/`.

```bash
/usr/bin/python3 tools/run_pipeline.py --work runs/demo prepare synthetic
/usr/bin/python3 tools/run_pipeline.py --work runs/demo run
cat runs/demo/archive/report.json
(cd runs/demo/archive && sha256sum -c SHA256SUMS)
```

Use `step 1` through `step 6` to run the stages individually. Use a new or empty `--work` directory to start a new run. For batch replay, prepare with `prepare replay --meta /path/to/capture.sigmf-meta`. For bounded hardware capture, prepare with `prepare hackrf --center 98000000 --station 98500000 --seconds 0.5`. Preparation does not open the device. [Acquisition guide](docs/01_wideband_acquisition.md)

The batch path keeps `wide.c64` raw and applies DC and I/Q preprocessing in stage 02. Files ending in `.c64` contain headerless, interleaved `cf32_le`. Files ending in `.f32` contain headerless, little-endian IEEE float32. Stages 04–06 use NDJSON for measurements and decisions. Their timing is based on samples in the **tracked channel**, not on an RF timestamp in UTC.

Open a batch graph with `./tools/open_grc.py grc/<graph>.grc`. The launcher sends F6 output to the Companion console without xterm and does not change global settings. F6 on the first SigMF graph prepares a synthetic example if `runs/grc-demo` is empty. Later stages require the preceding stage to finish.

## Verification and maintenance

- Tested with GNU Radio Companion and runtime **3.10.12.0** on Linux x86-64. The batch tools need `grcc` and NumPy. The standalone continuous script additionally needs PyQt5 and a graphical session. Only hardware mode needs Soapy HackRF. [Verification results and reproduction commands](docs/verification.md)
- Run `/usr/bin/python3 tools/build_grc.py` for the batch graphs, `/usr/bin/python3 tools/build_live_grc.py` for the independent continuous graphs, or `/usr/bin/python3 tools/build_full.py --all` for the unified GRC, standalone Python, and ZIP. The graph builders require PyYAML. Make lasting graph edits in the builders before regenerating.
- The older research notes remain available as design references. They describe alternatives and requirements beyond the implemented laboratory pipeline. [General demodulation notes](../per_channel_demodulation_gnuradio.md) · [HackRF design notes](../per_channel_demodulation_hackrf_one_v2.md) · [Rule design notes](../rule_evaluation_alerting_issues.md) · [Earlier FM0 investigations](../channelization-skills-gnu/README.md)

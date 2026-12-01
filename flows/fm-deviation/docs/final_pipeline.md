# Complete FM pipeline in Python and GNU Radio Companion

[Pipeline overview and stage diagrams](../README.md) · [Continuous operation](continuous_operation.md)

[fm_pipeline.py](../fm_pipeline.py) is the single-file executable. [fm_pipeline_full.grc](../grc/fm_pipeline_full.grc) is the complete editable flowgraph. Both come from the same graph and run all six stages, from the IQ source to the report and evidence clips.

## Run one source mode

Run one of these commands from `flows/fm-deviation/`.

```bash
/usr/bin/python3 fm_pipeline.py --synth
/usr/bin/python3 fm_pipeline.py --database --capture 01
/usr/bin/python3 fm_pipeline.py --real --center 98000000 --station 98500000
```

| Option | Source | Requirements |
|---|---|---|
| `--synth` | Generated SigMF replay at 2 MS/s | No Internet or radio. Add `--demo-iq-image` to inject a known image and compare the before/after traces. |
| `--database` | Recorded IQ in a loop at the SigMF sample rate and RF center | Uses the pair cached under `runs/inputs/`, downloads it if missing, or reads a local one with `--meta /path/to/capture.sigmf-meta`. No silent synthetic fallback. |
| `--real` | Soapy HackRF One at 8 MS/s | A connected device and a working Soapy HackRF driver. It receives without Throttle and does not transmit. |

The executable includes the custom blocks. It does not need `grcc` or other project Python files at runtime. It needs the GNU Radio runtime with Qt support, PyQt5, and NumPy in the chosen interpreter. Close the Qt window or press Ctrl+C to stop.

## Open the matching graph

Add `--edit` to prepare the chosen profile and open the graph in Companion, then press **F6**. `--real --edit` does not attempt to open the receiver before F6.

```bash
/usr/bin/python3 fm_pipeline.py --synth --edit
/usr/bin/python3 fm_pipeline.py --database --capture 01 --edit
```

The GRC embeds its Python block support. Open it directly without setting `PYTHONPATH` or loading `fm_pipeline.py`.

```bash
gnuradio-companion grc/fm_pipeline_full.grc
```

Without a prepared profile, F6 generates and replays the synthetic fixture. The hierarchical source builds exactly one source and exposes a single complex IQ output. To use `--edit` from a relocated Python script, place the GRC beside `fm_pipeline.py` or under its `grc/` directory.

## Inspect the results

- **Wideband** shows raw and corrected FFT traces. DC removal is on by default. Use `--no-dc` to bypass it and `--iq-image` to supply a measured coefficient. [DC and I/Q theory and calibration](iq_preprocessing.md)
- **FM channel** shows the selected 400 kS/s channel. **MPX and audio** shows the full multiplex spectrum and mono waveform. The graph does not decode RDS or play audio.
- **Measurands** shows peak deviation in 20 ms windows. Invalid and loop-boundary windows do not advance alert counters. The rule uses peak deviation only.
- The console prints the path to `report.json` under `runs/full-*/live/`. The reports and clips are local. Use `--station` to tune a different station and `--work` to create a fresh profile.

## Build and verify

The build command below writes `dist/compiled-python.zip`, a local ZIP of the 15 flowgraphs compiled to Python. It contains seven batch graphs, seven independent continuous graphs, and the direct `grcc` output for the unified graph, plus the standalone program and editable final GRC. It does not contain recordings.

```bash
/usr/bin/python3 tools/build_full.py --all
/usr/bin/python3 tools/verify_full.py
```

GNU Radio **3.10.12.0** compiled and ran the standalone Python and, separately, the isolated GRC without `PYTHONPATH`. Cached database capture 01 ran at about 50 windows/s. With no HackRF connected, the physical path was checked for a clean diagnostic only. The driver probe runs in a separate process because a failed initialization can abort. [Verification details](verification.md)

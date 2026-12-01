# Verification and test evidence

[Pipeline overview](../README.md) · [Complete flowgraph](final_pipeline.md)

The laboratory was tested with GNU Radio Companion and runtime **3.10.12.0**, system Python, and NumPy on Linux x86-64. A missing-Throttle warning in a finite batch graph does not imply that the run needs pacing. GNU Radio may also round vector buffers to a page-sized boundary.

| Test | Observed result |
|---|---|
| Batch and continuous compilation | All seven batch graphs and seven independent continuous graphs compiled, as did the unified GRC. |
| GRC without project Python or `PYTHONPATH` | The unified graph loaded with all 35 connections and ran the synthetic profile from an isolated compiled copy. |
| Batch F6 without xterm | The Companion execution command prepared synthetic IQ and ran stages 01 and 02. The execution command was tested directly, not by pressing a key in a displayed window. |
| One-second synthetic batch run | All six stages ran. I/Q conversion matched sample by sample and digital power matched NumPy. |
| Tracking and measurement | 49 windows remained after the 20 ms guard. The first offset estimate was within 4 Hz of the fixture value. The estimated pilot was near 3,000 Hz and the filtered 57 kHz test tone was near 900 Hz. |
| Rule handling and batch evidence | The fixture raised at window 13 and later cleared. The 24,000-sample clip matched the channel segment and all SHA-256 checks passed. |
| Continuous synthetic replay | The Qt-offscreen pipeline held approximately 50 windows/s and repeated the expected events. |
| 20 MS/s fabricated fixture | The batch suite got 64 windows from a 50 MiB `ci8_le` pair and verified `--no-track`. The independent continuous suite ran beyond two repeats at about 50 windows/s. |
| Public database capture 01 | The standalone unified executable replayed the cached original at approximately 50 windows/s. Input SHA-256 was preserved in the report. |
| DC and I/Q preprocessing | With a controlled tone, DC decreased by 88.9 dB, image rejection improved by 52.2 dB, and the reference tone changed by less than 0.05 dB. |
| Physical HackRF | No device was connected. The final launcher returned a clear driver/device diagnostic. Physical RF reception and USB throughput remain untested. |

An early batch replay could not accumulate all 400,000 power samples per window in one decimation block. Splitting the accumulation across two **Integrate** blocks resolved the issue at 20 MS/s.

## Reproduce the checks

```bash
/usr/bin/python3 tools/verify_pipeline.py
/usr/bin/python3 tools/verify_live.py
/usr/bin/python3 tools/verify_preprocess.py
/usr/bin/python3 tools/verify_full.py
```

The tests keep outputs in temporary directories. The standalone database test skips the original-capture check if the pair is not cached. Use the README's run commands with a dedicated `--work` directory to retain your own reports and evidence.

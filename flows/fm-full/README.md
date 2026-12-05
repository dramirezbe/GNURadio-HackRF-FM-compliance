# FM full screening flow

[Repository guide](../../README.md) · [Design plan](../../odd/full/screening/2026-12-02_15-40_fm-full-design.md)

One HackRF One feeds both branches for FM screening in Manizales, Caldas. The PSD watches a 20 MHz span.
The on-demand demodulator measures deviation and carrier offset for one selected station and plays mono audio.
Power is in uncalibrated dBFS. The flow reports measurements, not compliance verdicts.

> **Validation status.** The synthetic end-to-end checks pass. Two 12 s headless live runs on 105.7 MHz kept up
> without visible overflows after the source and DSP throughput fixes. The station's margin was below 20 dB,
> so its deviation was not reported as valid. A 60 s headless PSD-only run also kept up without visible overflows.
> The 60 s Qt run with demodulation on revealed receiver overflows, an audio underrun and a detection plot that
> stayed at zero despite correct PSD records. Qt acceptance is still pending.

## Run from this folder

With the [repository environment](../../README.md#python-environment) already set up, compile the editable
`.grc` sources before using either launcher. Generated Python stays in `generated/`.

```bash
uv run python tools/build.py
uv run python tools/run_full.py --synth --seconds 12 --freq 91.7
uv run python generated/fm_full.py --synth
```

The headless launcher requires `--seconds` and does not open Qt or the audio device. The Qt panel runs until
closed unless `--seconds` is supplied. Demod starts off unless you pass `--freq MHZ` or `--demod`. In the panel
choose a licensed station or use Manual with a 100 kHz step. The plots update every PSD window, and the
measurement table updates when a measurement block is written.

Choose exactly one of `--synth`, `--database` or `--real`. Database mode loops a cached SigMF capture
(`--capture N`) or a local pair (`--meta PATH`). Real mode requires exclusive access to the HackRF and accepts
`--amp`, `--lna` and `--vga`. The planned live checks use `--amp 14 --lna 16 --vga 14` temporarily.

Runs write `records.ndjson` every 100 PSD windows (about 10 s) and `summary.json` on shutdown under
`runs/<run_id>/` or `--work PATH`. The last partial block is included if it contains a complete PSD window.
Both files say `FOR SCREENING ONLY`.

## Contents

| Path | Purpose |
|---|---|
| [`grc/fm_full.grc`](grc/fm_full.grc), [`grc/blocks/`](grc/blocks/) | Qt graph and reusable source, PSD, demod and records blocks. |
| [`docs/contracts.md`](docs/contracts.md) | Measurement formulas, validity gates, message types and output schema. |
| [`tools/verify_full.py`](tools/verify_full.py) | Pending synthetic end-to-end verification, with no interface or audio device. |
| `Full_DSP_Pipeline_legacy.md` | Earlier whiteboard design, kept as reference. The plan supersedes it. |
| `manizales_stations.json` | The 13 FM stations expected in Manizales (DANE 17001). Supplies the chooser and licence metadata. |
| `db_ANE/stations.db`, `db_ANE/stations.csv` | FM technical plan of the ANE (Appendix A, 2026): 2801 stations in Colombia. The database keeps its original Spanish table and column names. |
| `db_ANE/search_stations.py` | Read-only search by municipality, department or DANE code (standard library only). |

```bash
# from flows/fm-full/db_ANE/
uv run python search_stations.py --dane 17001
```

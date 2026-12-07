# FM full screening flow

[Repository guide](../../README.md) · [Design plan](../../odd/full/screening/2026-12-02_15-40_fm-full-design.md)

One HackRF One feeds both branches for FM screening in Manizales, Caldas. The PSD watches a 20 MHz span.
The on-demand demodulator measures deviation and carrier offset for one selected station and plays mono audio.
Power is in uncalibrated dBFS. The flow reports measurements, not compliance verdicts.

> **Live baseline.** Before the single-spectrum change, the 30 s integrated Qt run on 95.7 MHz processed all
> 300 PSD windows without visible receiver overflows. One audio underrun was reported. The deviation card was
> exercised with the diagnostic 10 dB gate because the margin was below the default 20 dB.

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
choose a licensed station or use Manual with a 100 kHz step. Audio starts at 2% in this panel without changing
system volume. The full-width spectrum updates every PSD window and overlays the detected channels, local
noise floor and adaptive threshold. Just below it, the waterfall shows about 10 s of the same PSD, newest
at the top. Its dBFS color scale stays fixed, and its frequency marker follows the selected channel on both
plots. The measurement table updates when a block is written. The deviation card shows
the block P99 and its percentage of the ±75 kHz reference, the signed central 99% range, and the percentage
of valid MPX samples outside that reference. It clears on retune or demod-off and shows the reason when a
measurement is unavailable. The diagnostic peak and carrier offset remain in the records, not the main table.

The table checks the national ANE catalog by broadcast frequency. SQLite is opened read-only at startup and
only rows in `88 <= frecuencia_mhz < 108` MHz are read into memory. A local match uses Manizales (DANE `17001`)
or its listed service area. For a signal with no local match, the national candidate count appears after two
consecutive complete blocks with at least 50% presence each. A frequency match does not identify a transmitter.
If the catalog cannot be read, measurement continues and the comparison is marked unavailable.

Choose exactly one of `--synth`, `--database` or `--real`. Database mode loops a cached SigMF capture
(`--capture N`) or a local pair (`--meta PATH`). Real mode requires exclusive access to the HackRF and accepts
`--amp`, `--lna` and `--vga`. The planned live checks use `--amp 14 --lna 16 --vga 14` temporarily.
Synth mode accepts `--synth-gain DB` and a HackRF-like IQ imbalance, `--synth-iq-gain DB` and
`--synth-iq-phase DEG` (default 0; see [contracts section 2](docs/contracts.md)). The imbalance mirrors each
station to `2·97.7 MHz − f`.

Both launchers accept `--measurement-min-margin-db DB` for the OBW and deviation validity gates. The default
is 20 dB. Use `--measurement-min-margin-db 10` for the margin trial. This does not change detection or the
minimum 50% presence for OBW. The effective threshold is written to the records and summary.

Runs write `records.ndjson` every 100 PSD windows (about 10 s) and `summary.json` on shutdown under
`runs/<run_id>/` or `--work PATH`. The last partial block is included if it contains a complete PSD window.
Both files say `FOR SCREENING ONLY`.

## Contents

| Path | Purpose |
|---|---|
| [`grc/fm_full.grc`](grc/fm_full.grc), [`grc/blocks/`](grc/blocks/) | Qt graph and reusable source, PSD, demod and records blocks. |
| [`docs/contracts.md`](docs/contracts.md) | Measurement formulas, validity gates, message types and output schema. |
| [`tools/verify_full.py`](tools/verify_full.py) | Synthetic end-to-end verification, with no interface or audio device. |
| [`tools/verify_ane.py`](tools/verify_ane.py) | Headless verification of FM-only catalog loading, persistence, and matching in the records. |
| [`tools/verify_single_spectrum.py`](tools/verify_single_spectrum.py) | Synthetic offscreen verification of the spectrum, waterfall, table, deviation card and 2% startup volume, with no audio playback. |
| `Full_DSP_Pipeline_legacy.md` | Earlier whiteboard design, kept as reference. The plan supersedes it. |
| `manizales_stations.json` | The 13 FM stations expected in Manizales (DANE 17001). Supplies the chooser and licence metadata. |
| `db_ANE/stations.db`, `db_ANE/stations.csv` | FM technical plan of the ANE (Appendix A, 2026): 2801 stations in Colombia. The database keeps its original Spanish table and column names. |
| `db_ANE/search_stations.py` | Read-only search by municipality, department or DANE code (standard library only). |

```bash
# from flows/fm-full/db_ANE/
uv run python search_stations.py --dane 17001
```

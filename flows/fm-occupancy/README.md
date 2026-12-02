# FM occupancy and power screening

[Repository guide](../../README.md) · [Definitions and file contracts](docs/contracts.md)

This flow screens FM broadcast channels for **occupancy** and **received power** from HackRF One
samples, a SigMF recording, or a synthetic signal.

- All power is in **dBFS** (relative to digital full scale). There is **no calibration**.
- It is a **screening prototype**, not regulatory compliance. Error tolerances are high, and
  every result carries `FOR SCREENING ONLY`.
- The `.grc` graphs are the source of truth. All flow code lives inside them. The Python that
  runs is only what `grcc` generates from them; it is not committed.

## Pipeline

```mermaid
flowchart LR
    s1["01 · Acquisition"]
    s2["02 · Channelization"]
    s3["03 · Per-channel signal"]
    s4["04 · Measurands"]
    s5["05 · Rule"]
    s6["06 · Report"]
    s1 -->|"iq.c64"| s2 -->|"psd.f32"| s3 -->|"chan_power.f32"| s4 -->|"measurands.ndjson"| s5 -->|"decisions.ndjson"| s6
```

Each stage is its own graph in `grc/` and can be run alone from the files of the stage before.
`fm_occupancy_full.grc` chains all six in memory, with a live display.

| Graph | Stage |
|---|---|
| `fm_occ01_acquisition.grc` | HackRF, replay or synthetic source, DC removal, clipping and level summary, optional gain selection |
| `fm_occ02_channelization.grc` | Blackman-windowed FFT, linear power averaged over 100 ms windows |
| `fm_occ03_channel_signal.grc` | Power of each 200 kHz channel of the span, DC bins masked |
| `fm_occ04_measurands.grc` | dBFS power, noise floor, margin, quality flags |
| `fm_occ05_rule.grc` | Occupancy with persistence and hysteresis |
| `fm_occ06_report.grc` | Report, occupancy table and checksums |
| `fm_occupancy_full.grc` | The whole chain in one process |

## Run

Create the Python environment once from the repository root with `./setup_env.sh` (see the
[repository guide](../../README.md#python-environment)). Compile a graph, then run the generated Python. The command-line flags are defined inside the
graph.

```bash
# from this folder
grcc -o generated grc/fm_occupancy_full.grc
uv run python generated/fm_occupancy_full.py --synth --work runs/demo --seconds 2
uv run python generated/fm_occupancy_full.py --database --meta /path/to/capture.sigmf-meta --work runs/db
uv run python generated/fm_occupancy_full.py --real --work runs/live
```

Flags: `--real | --synth | --database` (exclusive), `--meta`, `--capture`, `--work`, `--center`,
`--lna`, `--vga`, `--amp`, `--no-dc`, `--seconds`, `--autogain` (HackRF only). Stage graphs take `--work`
(stage 01 takes the same flags as above). For a run without a display, set
`QT_QPA_PLATFORM=offscreen`.

Use an even tenth of a MHz for `--center` (the default is 98.0 MHz), so the DC spike falls between
two channels. Set the analogue bandwidth to 20 MHz (the graphs do this and refuse 0); 15 MHz lowered the edge channels by up to 1.4 dB.
The usable gain depends on the site: choose the highest fixed gain without clipping.

HackRF gain names: gqrx shows them as RF, IF and BB; SoapySDR and this flow call them `AMP`, `LNA` and
`VGA`. RF 14 in gqrx is `--amp` (the amplifier is on/off, 0 or 14 dB), IF is `--lna` (0 to 40 dB in
steps of 8) and BB is `--vga` (0 to 62 dB in steps of 2). With `--autogain`, `--amp` stays as given
and the ladder chooses LNA and VGA. Close gqrx or any other program that holds the HackRF first: the
device can be opened by one program only.

```bash
# gqrx RF 14, IF 24, BB 8
uv run python generated/fm_occupancy_full.py --real --amp --lna 24 --vga 8 --seconds 60 --work runs/live-amp
```

## Check

```bash
uv run python tools/test_occ_lib.py            # unit tests of the embedded library, loaded from the .grc
uv run python tools/verify_stage01_02.py       # stages 01 and 02 against the synthetic truth
uv run python tools/verify_stage03_06.py       # stages 03 to 06, each alone and in order
uv run python tools/verify_full.py             # complete graph against the six stages
uv run python tools/verify_replay_welch.py     # replay of recording 01 against an independent Welch estimate (--meta for another recording)
```

They compile the graphs with `grcc`, run them on the synthetic source or the cached recording,
and compare with the known truth. They need a few GB free in the temporary folder. Run them in
the order above. The cached recording 01 lives in `../fm-deviation/runs/inputs/` (not in git);
in a fresh clone the checks that need it are skipped. `verify_full.py` takes about a minute.
The live HackRF checks are manual; the plan under `odd/occupancy/` records them.

## Known limits

- With no empty channel (a dense band) the noise floor is not reliable. The result is flagged
  `floor_unreliable`; power per channel stays valid and occupancy states are not.
- A narrow carrier exactly at the tuned centre is removed with the DC offset.
- One span per run (about ±8 MHz of the centre at 20 MS/s). A sweep of the whole band is not
  implemented.
- The live HackRF path was verified on 2026-12-02 at one site (20 MS/s for 30 s with no
  overflow, repeatability and retuning within 1 dB). The gain selection (`--autogain`) has not
  been run on hardware. On 2026-12-02 a run with `--amp --lna 24 --vga 8` ran 60 s
  in real time (62 s wall time, no overflow, no clipping, floor about -66.7 dBFS) and found eight
  stations stable within 0.8 dB. See the plan under `odd/occupancy/` for the state of each task.
- The synthetic source is for tests only and is not real time.

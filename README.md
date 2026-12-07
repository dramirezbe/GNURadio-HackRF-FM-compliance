# GNURadio HackRF FM compliance

Laboratory repository for screening FM broadcast stations with GNU Radio, using a HackRF One, SigMF recordings or synthetic signals. Each GNU Radio flow lives in its own folder under `flows/`: [FM deviation](flows/fm-deviation/README.md), [FM occupancy](flows/fm-occupancy/README.md) and [FM full](flows/fm-full/README.md).

## Current state

Version in [`VERSION`](VERSION).

- **FM occupancy** (`flows/fm-occupancy/`): complete chain (stages 01 to 06) verified with the synthetic
  source, the cached database recording and a live HackRF One. A 60 s live run at 20 MS/s with
  `--amp --lna 24 --vga 8` kept up in real time (no overflow, no clipping) and found eight stations
  stable within 0.8 dB. Powers are dBFS and uncalibrated: screening only. `--autogain` has not been run
  on hardware.
- **FM deviation** (`flows/fm-deviation/`): batch, continuous and unified pipelines; runs on recordings
  and on a live HackRF. On weak real captures the peak deviation can come out invalid (envelope fades).
- **FM full** (`flows/fm-full/`): 20 MHz PSD detection, on-demand demodulation, Qt operator panel and screening
  records for Manizales. The integrated flow compiles, but **live validation is incomplete**.
- HackRF gains: gqrx RF/IF/BB are SoapySDR `AMP`/`LNA`/`VGA` (AMP 0 or 14 dB, LNA 0 to 40 dB in steps
  of 8, VGA 0 to 62 dB in steps of 2). Only one program can hold the HackRF at a time.

## Python environment

GNU Radio, PyQt5, numpy, scipy and PyYAML come from the **system packages**, because GNU Radio is built against the
system Python. The repository uses a virtual environment on that interpreter with access to the system packages:

```bash
./setup_env.sh        # creates or repairs .venv and checks every module and tool the flows need
uv run python ...     # run anything with the .venv interpreter (or .venv/bin/python)
```

- Create `.venv` only with `./setup_env.sh`. A plain `uv run` or `uv sync` without it creates a `.venv` **without**
  the system packages, where `import gnuradio` fails; running `./setup_env.sh` again repairs it.
- Do not add numpy, scipy or GNU Radio to `pyproject.toml`: a second numpy inside `.venv` would shadow the one GNU
  Radio was built against. Add there only what the system does not provide (`uv.lock` is committed).
- System packages (Arch): `gnuradio`, `gnuradio-companion`, `python-pyqt5`, `python-scipy`, `python-yaml`,
  `soapysdr`, `soapyhackrf`, `hackrf`. Debian/Ubuntu: `gnuradio`, `python3-scipy`, `python3-yaml`,
  `soapysdr-tools`, `soapysdr-module-hackrf`, `hackrf`. Tested with Python 3.14.8, GNU Radio 3.10.12, numpy 2.5.4.
- With [mise](https://mise.jdx.dev), `mise.toml` makes `python3` inside the repository the one of `.venv`
  (run `mise trust` once). Without it, a global Python (for example one managed by mise) has no GNU Radio.
- On Wayland without `qt5-wayland`, Qt prints `Could not find the Qt platform plugin "wayland"` and falls back to
  XWayland; set `QT_QPA_PLATFORM=xcb` to silence it, or `QT_QPA_PLATFORM=offscreen` to run without a window.

## Folder tree

```text
.
├── .agents/skills/              agent skills (git flow, ODD methodology)
├── .claude/skills/              identical copy of the same skills
├── .atl/                        local agent cache (ignored)
├── .git/                        git metadata
├── articles/                    reference literature and project specifications
│   ├── base_article/            two papers (.md and .pdf) and z0_SpectrumSensingFM0_assets/
│   ├── papers/                  reference papers on SDR monitoring, each as <topic>_<first author>.md and .pdf
│   ├── DesignSDR-2021-27nov2026/ SDR design report (LaTeX, PDF and BibTeX)
│   └── verification_article/    calibrated-SDR spectrum sensing paper, GNU Radio Companion test slides and links
├── generator-hackrf/            synthetic FM dataset generator with HackRF-like impairments (notebook, PDF)
├── flows/
│   ├── fm-deviation/            FM deviation monitoring flow
│   │   ├── docs/                stage guides
│   │   ├── grc/                 flowgraphs
│   │   │   └── live/            continuous-mode flowgraphs
│   │   ├── paper/               description paper (LaTeX)
│   │   ├── tools/               launchers, builders and checks
│   │   ├── runs/                run outputs and cached inputs (ignored)
│   │   └── dist/                compiled ZIP (ignored)
│   ├── fm-full/                 FM full screening flow (validation pending)
│   │   ├── grc/                 editable full graph and hier blocks
│   │   ├── docs/                measurement and file contracts
│   │   ├── tools/               builder, headless runner and verifiers
│   │   └── db_ANE/              ANE FM station database and search script
│   └── fm-occupancy/            FM occupancy and power screening flow (dBFS, uncalibrated)
│       ├── docs/                definitions and file contracts
│       ├── grc/                 stage graphs and the complete graph (source of truth)
│       ├── tools/               checks
│       ├── generated/           grcc output (ignored)
│       └── runs/                run outputs and own captures (ignored)
├── .venv/                       Python virtual environment (ignored)
├── lancedb/                     local vector store, empty (ignored)
├── odd/
│   ├── full/screening/          plan of the fm-full flow
│   ├── occupancy/screening/     plan of the occupancy flow
│   └── repo/
│       ├── environment/         plan of the uv environment
│       └── layout/              plan of the folder move
├── .gitignore
├── pyproject.toml               Python environment (no packages; system GNU Radio)
├── uv.lock                      uv lock file of that environment
├── mise.toml                    activates .venv for mise users
├── setup_env.sh                 creates and checks .venv
├── AGENTS.md                    folder purpose, placement rules, skills
├── CLAUDE.md                    imports AGENTS.md
├── README.md                    this guide
└── VERSION                      repository version
```

## Top-level folders and files

| Path | Purpose and contents |
|---|---|
| `.agents/skills/` | Agent skills: `dramirezbe-git-flow` (branches, commits, pull requests, versions) and `dramirezbe-ODD-methodology` (plan, implement and verify changes). |
| `.claude/skills/` | Identical copy of the same two skills. |
| `.atl/` | Local agent cache (a skill registry). Ignored by git. |
| `.git/` | Git metadata. Not part of the working tree. |
| `articles/` | Shared reference material, independent of any flow. Contains the three project specifications (PDFs); `papers/` (reference papers on SDR system design for monitoring, each as `.md` and `.pdf` named `<topic>_<first author>`); `base_article/` (two papers, each as `.md` and `.pdf`, plus `z0_SpectrumSensingFM0_assets/` with a third document in `.md` and `.pdf` and two images); `DesignSDR-2021-27nov2026/` (SDR design report as `.tex`, `.pdf` and `references.bib`); and `verification_article/` (a calibrated-SDR spectrum sensing paper, the `AutomatedTestsInGNURadioCompanion` slide deck and `LINKS.md`). See [Where to find things](#where-to-find-things). |
| `flows/` | One folder per GNU Radio flow: `fm-deviation/`, `fm-occupancy/` and `fm-full/`. |
| `lancedb/` | Empty local LanceDB folder. Ignored by git. |
| `odd/` | Change plans written with the ODD methodology, grouped as `odd/<subsystem>/<module>/`. Currently `odd/full/screening/`, `odd/occupancy/screening/`, `odd/repo/environment/` and `odd/repo/layout/`. |
| `.gitignore` | Ignore rules for caches, generated flow outputs and local agent state. |
| `AGENTS.md` | Repository instructions for agents: folder purpose, placement rules and optional skills. |
| `CLAUDE.md` | Imports `AGENTS.md` so Claude Code reads the same instructions. |
| `VERSION` | Current repository version (`pyproject.toml` repeats it and must match). |
| `pyproject.toml`, `uv.lock` | Python environment: requires Python ≥ 3.10, declares no packages (GNU Radio and its stack come from the system). |
| `setup_env.sh` | Creates or repairs `.venv` with `--system-site-packages` on the system Python and checks modules and tools. |
| `mise.toml` | For mise users: activates `.venv` inside the repository. |
| `.venv/` | Virtual environment created by `setup_env.sh`. Ignored by git. |

## Flow folders

### `flows/fm-occupancy/`

The flow's own guide is [flows/fm-occupancy/README.md](flows/fm-occupancy/README.md). Its graphs are
the source of truth; the Python is only what `grcc` generates.

| Path | Purpose and contents |
|---|---|
| `README.md`, `docs/contracts.md` | Guide, definitions and file contracts of the flow. |
| `grc/` | One graph per stage (`fm_occ01_acquisition.grc` to `fm_occ06_report.grc`) and `fm_occupancy_full.grc` for the whole chain. All flow code is embedded in them. |
| `tools/` | Verification scripts and test helpers (`test_occ_lib.py`, `verify_stage01_02.py`, `verify_stage03_06.py`, `verify_full.py`, `verify_replay_welch.py`, `occ_testing.py`). They contain no flow logic. |
| `generated/`, `runs/` | Python from `grcc` and run outputs, created when used. Ignored by git. |

### `flows/fm-deviation/`

The flow's own guide is [flows/fm-deviation/README.md](flows/fm-deviation/README.md). Its contents:

| Path | Purpose and contents |
|---|---|
| `README.md` | Pipeline guide: stages, run commands, batch reproduction and verification notes. |
| `fm_blocks.py`, `fm_lab.py`, `fm_live.py`, `fm_unified.py` | Runtime modules: embedded Python blocks used by the GRC graphs, shared file contracts and DSP functions, continuous-mode blocks, and the run profile and source for the unified pipeline. |
| `fm_pipeline.py` | Single-file executable of the complete pipeline. Generated together with `grc/fm_pipeline_full.grc`. |
| `docs/` | Ten Markdown guides: one per stage (`01` to `06`), plus continuous operation, DC and I/Q preprocessing, final pipeline and verification. |
| `grc/` | Editable GNU Radio Companion flowgraphs: `fm01` to `fm06` for the batch stages, `fm01b` for the HackRF source, and `fm_pipeline_full.grc` for the complete chain. The `grc/*.py` files next to them are generated and ignored. The folder also holds `__pycache__/`, which is ignored. |
| `grc/live/` | Six cumulative continuous-mode flowgraphs (`fm_live_01` to `fm_live_06`) and `fm_live_hackrf.grc`, the continuous graph with a HackRF source. |
| `paper/` | Description of the implementation as a LaTeX source (`fm_screening_pipeline.tex`) and its compiled PDF. |
| `tools/` | Command-line launchers, graph builders and verification scripts, described below. |
| `tools/build_grc.py`, `tools/build_live_grc.py`, `tools/build_full.py` | Regenerate the batch graphs, the continuous graphs, and the unified GRC, Python and ZIP outputs. Lasting graph edits go in these builders. |
| `tools/run_pipeline.py`, `tools/live.py`, `tools/open_grc.py`, `tools/estimate_iq.py` | Prepare and run stages, open or run continuous graphs, open batch graphs in GRC, and estimate the I/Q image coefficient. |
| `tools/verify_pipeline.py`, `tools/verify_live.py`, `tools/verify_preprocess.py`, `tools/verify_full.py` | Verification scripts for the batch pipeline, the continuous graphs, the preprocessing and the unified distribution. |
| `runs/` | Run outputs and cached inputs, such as the database recording under `runs/inputs/`. Generated, ignored by git, and not committed. |
| `dist/` | `compiled-python.zip`, produced by `tools/build_full.py --all`. Generated and ignored by git. |
| `__pycache__/` | Python bytecode caches. Ignored by git. They can appear at the flow root, in `tools/` and in `grc/`. |

## Where to find things

| What | Where |
|---|---|
| Run the complete pipeline | [`flows/fm-deviation/fm_pipeline.py`](flows/fm-deviation/fm_pipeline.py) |
| Complete editable flowgraph | [`flows/fm-deviation/grc/fm_pipeline_full.grc`](flows/fm-deviation/grc/fm_pipeline_full.grc) |
| Continuous-mode launcher | [`flows/fm-deviation/tools/live.py`](flows/fm-deviation/tools/live.py) |
| Open a batch graph in GRC | [`flows/fm-deviation/tools/open_grc.py`](flows/fm-deviation/tools/open_grc.py) |
| Batch run preparation and stages | [`flows/fm-deviation/tools/run_pipeline.py`](flows/fm-deviation/tools/run_pipeline.py) |
| Stage guides | [01](flows/fm-deviation/docs/01_wideband_acquisition.md) · [02](flows/fm-deviation/docs/02_channelization_tracking.md) · [03](flows/fm-deviation/docs/03_per_channel_demodulation.md) · [04](flows/fm-deviation/docs/04_compliance_measurand_estimation.md) · [05](flows/fm-deviation/docs/05_rule_evaluation_alerting.md) · [06](flows/fm-deviation/docs/06_reporting_evidence_archiving.md) |
| Continuous operation and final pipeline guides | [Continuous operation](flows/fm-deviation/docs/continuous_operation.md) · [Final pipeline](flows/fm-deviation/docs/final_pipeline.md) |
| DC and I/Q preprocessing guide | [flows/fm-deviation/docs/iq_preprocessing.md](flows/fm-deviation/docs/iq_preprocessing.md) |
| Verification results | [flows/fm-deviation/docs/verification.md](flows/fm-deviation/docs/verification.md) |
| Description paper | [`flows/fm-deviation/paper/fm_screening_pipeline.pdf`](flows/fm-deviation/paper/fm_screening_pipeline.pdf) (source: [`.tex`](flows/fm-deviation/paper/fm_screening_pipeline.tex)) |
| Project specifications | [SDR-based spectrum monitoring specification](articles/01_SpectrumSensingFM_v01.pdf) · [AI production pipeline](articles/02_FMProductionPipeline_v01.pdf) · [HackRF development roadmap](articles/03_HackRFDevelopRoadmap_v02.pdf) |
| Reference literature | [`articles/papers/`](articles/papers/), [`articles/base_article/`](articles/base_article/) and [`articles/verification_article/`](articles/verification_article/) (PDFs and Markdown conversions) |
| Change plans | [`odd/`](odd/), for example [repository layout plan](odd/repo/layout/2026-12-01_14-04_separate-fm-deviation-flow.md) |
| Agent skills | [git flow](.agents/skills/dramirezbe-git-flow/SKILL.md) · [ODD methodology](.agents/skills/dramirezbe-ODD-methodology/SKILL.md) (also under [`.claude/skills/`](.claude/skills/)) |
| Agent instructions | [AGENTS.md](AGENTS.md) |

## Flows

| Flow | Folder | Guide |
|---|---|---|
| FM deviation: monitoring of one FM station, from wideband IQ to measurands, alerts and evidence | [`flows/fm-deviation/`](flows/fm-deviation/) | [README](flows/fm-deviation/README.md) |
| FM occupancy: power and occupancy of the channels of a span, in dBFS and uncalibrated | [`flows/fm-occupancy/`](flows/fm-occupancy/) | [README](flows/fm-occupancy/README.md) |
| FM full: 20 MHz PSD, on-demand demodulation and screening records for Manizales (validation pending) | [`flows/fm-full/`](flows/fm-full/) | [README](flows/fm-full/README.md) |

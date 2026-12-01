# GNURadio HackRF FM compliance

Laboratory repository for screening FM broadcast stations with GNU Radio, using a HackRF One, SigMF recordings or synthetic signals. Each GNU Radio flow lives in its own folder under `flows/`; the current flow is [FM deviation](flows/fm-deviation/README.md).

## Folder tree

```text
.
├── .agents/skills/              agent skills (git flow, ODD methodology)
├── .claude/skills/              identical copy of the same skills
├── .atl/                        local agent cache (ignored)
├── .git/                        git metadata
├── articles/                    reference literature and project specifications
│   ├── base_article/            two papers (.md and .pdf) and z0_SpectrumSensingFM0_assets/
│   └── verification_article/    slide deck on automated GNU Radio Companion tests
├── flows/
│   ├── fm-deviation/            FM deviation monitoring flow
│   └── fm-occupancy/            FM occupancy and power screening flow (dBFS, uncalibrated)
│       ├── docs/                stage guides
│       ├── grc/                 flowgraphs
│       │   └── live/            continuous-mode flowgraphs
│       ├── paper/               description paper (LaTeX)
│       ├── tools/               launchers, builders and checks
│       ├── runs/                run outputs and cached inputs (ignored)
│       └── dist/                compiled ZIP (ignored)
├── lancedb/                     local vector store, empty (ignored)
├── odd/
│   └── repo/layout/             change plans
├── .gitignore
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
| `articles/` | Shared reference material, independent of any flow. Contains the three project specifications (PDFs), reference papers as PDFs and Markdown conversions, `base_article/` (two papers, each as `.md` and `.pdf`, plus `z0_SpectrumSensingFM0_assets/` with a third document in `.md` and `.pdf` and two images), and `verification_article/` (a single `.pptx` slide deck whose file name is `AutomatedTestsInGNURadioCompanion`). See [Where to find things](#where-to-find-things). |
| `flows/` | One folder per GNU Radio flow: `fm-deviation/` and `fm-occupancy/`. |
| `lancedb/` | Empty local LanceDB folder. Ignored by git. |
| `odd/` | Change plans written with the ODD methodology, grouped as `odd/<subsystem>/<module>/`. Currently `odd/repo/layout/` and `odd/occupancy/screening/`. |
| `.gitignore` | Ignore rules for caches, generated flow outputs and local agent state. |
| `AGENTS.md` | Repository instructions for agents: folder purpose, placement rules and optional skills. |
| `CLAUDE.md` | Imports `AGENTS.md` so Claude Code reads the same instructions. |
| `VERSION` | Current repository version. |

## Flow folders

### `flows/fm-occupancy/`

The flow's own guide is [flows/fm-occupancy/README.md](flows/fm-occupancy/README.md). Its graphs are
the source of truth; the Python is only what `grcc` generates.

| Path | Purpose and contents |
|---|---|
| `README.md`, `docs/contracts.md` | Guide, definitions and file contracts of the flow. |
| `grc/` | One graph per stage (`fm_occ01_acquisition.grc` to `fm_occ06_report.grc`) and `fm_occupancy_full.grc` for the whole chain. All flow code is embedded in them. |
| `tools/` | Verification scripts and test helpers (`test_occ_lib.py`, `verify_stage01_02.py`, `verify_stage03_06.py`, `verify_full.py`, `occ_testing.py`). They contain no flow logic. |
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
| Reference literature | [`articles/`](articles/) (PDFs and Markdown conversions) |
| Change plans | [`odd/`](odd/), for example [repository layout plan](odd/repo/layout/2026-12-01_14-04_separate-fm-deviation-flow.md) |
| Agent skills | [git flow](.agents/skills/dramirezbe-git-flow/SKILL.md) · [ODD methodology](.agents/skills/dramirezbe-ODD-methodology/SKILL.md) (also under [`.claude/skills/`](.claude/skills/)) |
| Agent instructions | [AGENTS.md](AGENTS.md) |

## Flows

| Flow | Folder | Guide |
|---|---|---|
| FM deviation: monitoring of one FM station, from wideband IQ to measurands, alerts and evidence | [`flows/fm-deviation/`](flows/fm-deviation/) | [README](flows/fm-deviation/README.md) |
| FM occupancy: power and occupancy of the channels of a span, in dBFS and uncalibrated | [`flows/fm-occupancy/`](flows/fm-occupancy/) | [README](flows/fm-occupancy/README.md) |

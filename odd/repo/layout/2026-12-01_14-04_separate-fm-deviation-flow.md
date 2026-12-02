# Repository layout

## Module architecture

One GNU Radio laboratory flow at the repository root: runtime modules (`fm_*.py`),
flowgraphs (`grc/`), launchers, builders and checks (`tools/`), stage guides (`docs/`),
its description document (`paper/`) and generated outputs (`runs/`, `dist/`).
Reference material (`articles/`) and agent skills are independent of the flow.

Every Python path is resolved relative to the flow files themselves (`LAB_ROOT` in
`fm_lab.py`, `ROOT = parents[1]` in `tools/`), so the flow can move as one unit.

## 2026-12-01_14:04 — Separate the FM deviation flow

Branch: `refactor/separate-fm-deviation-flow`
Plan revision: 2
Implementation authorization: approved for revision 2

### Goal and scope

Isolate everything related to the FM deviation flow so a second flow can be started
next to it, and document every folder in `README.md` and `AGENTS.md`.

Out of scope: designing or creating the new flow, extracting shared stages, changing
DSP behaviour or thresholds, reorganising `articles/`, fixing the outdated 16 dB gain
statement, repository visibility, commits, pushes and pull requests.

### Architectural impact

The flow moves, with its internal structure unchanged, to `flows/fm-deviation/`.

```text
README.md            repository map and flow index
AGENTS.md            folder purpose, placement rules, skills
CLAUDE.md  VERSION  .gitignore
flows/
  fm-deviation/
    README.md        former root README (pipeline guide)
    fm_blocks.py  fm_lab.py  fm_live.py  fm_pipeline.py  fm_unified.py
    grc/  tools/  docs/  paper/
    runs/  dist/     generated, ignored
articles/            literature and project specifications, shared
odd/                 change plans, shared
.agents/  .claude/   agent skills
```

Decisions:

- The current root `README.md` becomes `flows/fm-deviation/README.md`, moved with
  `git mv`, so none of its explanations are lost. All of its content is kept (pipeline
  diagram, stage table, run commands, batch reproduction, verification notes); only
  paths and the working directory wording change.
- The new root `README.md` is a repository guide: folder structure, where everything
  is located, and a link to each flow. It does not repeat flow explanations.
- The whole pipeline moves, including acquisition, preprocessing and channelisation.
  What the new flow can reuse is unknown, so nothing is extracted into a shared
  package yet. The new flow gets its own `flows/<name>/` folder when it is defined.
- `paper/` describes this flow, so it moves with it.
- Existing local `runs/` and `dist/` move too, which keeps the cached recording usable.
- `.atl/`, `lancedb/` and `__pycache__/` are local artifacts and stay out of the layout.
- `VERSION` goes from `0.0.1` to `0.1.0`: launch paths change, and before `1.0.0` a
  breaking change increments MINOR.

Risks:

- Commands run from the repository root stop working until prefixed with the new path.
- Old run profiles may hold stale paths; they are regenerable and are not migrated.
- Root-anchored ignore rules (`grc/*.py`) would stop matching after the move.

### Plan

1. Record a baseline of the checks before moving anything.
2. Create the branch and move the files with `git mv`.
3. Update ignore rules and path wording in documentation.
4. Write the new root `README.md` and `AGENTS.md`.
5. Re-run the checks and compare with the baseline.

### Task checklist

- [x] T1 — Baseline: run `verify_pipeline`, `verify_live`, `verify_preprocess` and
  `verify_full`; record pass, fail and skip counts.
- [x] T2 — Flow moved to `flows/fm-deviation/`; `git status` shows renames, and no
  flow file remains at the root.
- [x] T3 — `.gitignore` covers generated files at the new depth: after building and
  testing, no generated file appears as untracked.
- [x] T4 — Flow documentation says to run commands from `flows/fm-deviation/`; all
  relative Markdown links resolve.
- [x] T5 — `flows/fm-deviation/README.md` is the former root README: a diff against
  the original shows only path and working-directory changes, with no removed
  sections.
- [x] T10 — New root `README.md` shows the folder tree, states the purpose and
  contents of every top-level folder and flow subfolder (including ignored generated
  ones), says where to find the main entry points, documents and references, and
  links to each flow README. Every link resolves.
- [x] T6 — `AGENTS.md` states each folder's purpose and where new files belong (one
  folder per flow, no flow code at the root), keeping the skills section.
- [x] T7 — `VERSION` is `0.1.0`.
- [x] T8 — Checks give the same results as T1, and `tools/build_full.py --all` leaves
  `fm_pipeline.py` and `fm_pipeline_full.grc` unchanged apart from the move. Accepted on
  2026-12-02 with a documented deviation (see the evidence).
- [x] T9 — The paper still compiles with `latexmk` from its new folder, then is cleaned
  with `latexmk -c`.

### Evidence and outstanding work

Implementation by Haiku subagents, reviewed by the main session, then validated by a
Sonnet subagent (high effort, no prior context) in copies of the pre-change and changed
trees. Its verdict was 8 PASS, 2 PARTIAL (T1, T10), 0 FAIL; the documentation fixes
below were applied afterwards.

Checks (pass/fail/skip), identical before and after the move:

| Script | Result |
|---|---|
| `verify_pipeline` | 6/1/0 (`test_grc_f6_without_xterm`: no module `gnuradio.grc.workflows`) |
| `verify_live` | 3/0/0 |
| `verify_preprocess` | 2/0/0 |
| `verify_full` | 5/0/0 once `dist/` exists |

- T1: counts recorded above.
- T2: renames shown by git. The former README appears as a copy once the new root README
  is added; its history is reachable with `git log --follow`, not plain `git blame`.
- T3, T7, T9: passed in validation (paper: 8 pages, cleaned with `latexmk -c`).
- T4, T5: the extra back link was removed; the flow README differs from the original
  only in two working-directory sentences.
- T6, T10: `articles/` subfolders, `__pycache__/`, the preprocessing guide, `.atl/` and
  `lancedb/` descriptions fixed; root README links re-checked on disk. Links into
  `odd/` work for a clone only once this plan is committed.
- T8 (accepted 2026-12-02): results match and rebuilt outputs are byte-identical before
  and after the move. Deviation from the literal criterion: `build_full.py --all` already
  rewrote the committed `fm_pipeline.py` before this change (imports reordered, mode 644
  to 755, no functional change). The committed file was left unchanged.

Existing issues found, outside this scope: `tools/*.py` are not executable although the
docs call `./tools/...`; `verify_full` needs a prior build on a fresh clone; LaTeX
auxiliary files are not ignored; some links inside `articles/` are broken; the
acquisition guide still states 16 dB gains.

### Final check (2026-12-02)

From a clean clone of the branch (no `dist/`, no cached recording):

| Script | Result |
|---|---|
| `verify_pipeline` | 6/1/0 (same `gnuradio.grc.workflows` failure as the baseline) |
| `verify_live` | 3/0/0 |
| `verify_preprocess` | 2/0/0 |
| `verify_full` | fails without `dist/` (known); after `build_full.py --all`, 4/0/1 (the recording-01 test is skipped: the recording is not in a clean clone) |

`build_full.py --all` modified only `fm_pipeline.py` (imports reordered, mode 755), as in T8.

Live HackRF run from the clean clone (receive only, `fm_pipeline.py --real`, centre
105.2 MHz, station 105.7 MHz, LNA 24 dB, VGA 20 dB, about 24 s): ran without errors at
7.99 MS/s inferred input and 49.9 windows/s (real time). All 1186 windows were
`indeterminate` with reason `low_iq_power` (channel power -46.9 dB relative), the known
power-gate limitation of this flow at these gains; it is not caused by the move.

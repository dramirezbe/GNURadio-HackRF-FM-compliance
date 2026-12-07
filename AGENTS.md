## Repository layout

- `flows/<name>/`: one GNU Radio flow per folder: `flows/fm-deviation/`
  ([README](flows/fm-deviation/README.md)), `flows/fm-occupancy/`
  ([README](flows/fm-occupancy/README.md)) and `flows/fm-full/` ([README](flows/fm-full/README.md),
  design stage). Inside a flow folder:
  - flow root: runtime Python modules and the single-file executable.
  - `grc/` and `grc/live/`: batch, unified and continuous-mode flowgraphs.
  - `tools/`: launchers, graph builders and verification scripts.
  - `docs/`: stage and operation guides.
  - `paper/`: description document (LaTeX and PDF).
  - `runs/` and `dist/`: generated run outputs, cached inputs and compiled ZIP.
- `generator-hackrf/`: reference synthetic FM dataset generator (notebook and PDF) with HackRF-like impairments;
  `flows/fm-full` `--synth` reuses its IQ imbalance model. Its dataset output is ignored.
- `articles/`: shared reference material (literature, project specifications) that no single flow owns.
- `odd/<subsystem>/<module>/`: change plans written with the ODD methodology.
- `.agents/skills/` and `.claude/skills/`: agent skills (identical copies).
- Root `README.md`: repository guide, folder tree and index of flows.
- Root `AGENTS.md`, `CLAUDE.md`, `VERSION`, `.gitignore`: repository instructions, version and ignore rules.
- Root `pyproject.toml`, `uv.lock`, `setup_env.sh`, `mise.toml`: the shared Python environment (`.venv/`, ignored).
- `.atl/` and `lancedb/`: local, ignored agent folders. Flows should not use or depend on them.

## Placement rules

- Each flow lives in its own `flows/<name>/` folder, with its own `README.md`, code, `grc/`,
  `tools/`, `docs/`, `paper/` and generated outputs. Do not add flow code at the repository root.
- Run flow commands from the flow folder (for example `flows/fm-deviation/`), because their
  paths are relative to it.
- Run Python with the repository environment: `./setup_env.sh` once, then `uv run python ...`. GNU Radio and its
  stack come from the system packages; do not add them (or numpy, scipy) to `pyproject.toml`. Keep the version in
  `pyproject.toml` equal to `VERSION`.
- Put shared reference material in `articles/`, and change plans in `odd/<subsystem>/<module>/`.
- Generated outputs (`runs/`, `dist/`, generated `grc/*.py`, `__pycache__/`, `.venv/`, `.atl/`, `lancedb/`)
  are never committed.
- In `flows/fm-occupancy/` the `.grc` graphs are the source of truth: all flow code is embedded in them and
  the Python is only what `grcc` generates (never committed). In `flows/fm-deviation/`, make lasting graph
  edits in the builders under `tools/` (for example `build_grc.py`,
  `build_live_grc.py`, `build_full.py`), then regenerate. The flow README states this.

## Hardware runs

- A live HackRF run needs exclusive access to the device: close gqrx or any other SDR program first
  (SoapySDR then reports `no hackrf device matches`).
- HackRF gain names: gqrx RF/IF/BB = SoapySDR `AMP`/`LNA`/`VGA`. In `flows/fm-occupancy/` they are
  `--amp` (0 or 14 dB), `--lna` and `--vga`, recorded as `amp_db`, `lna_db` and `vga_db`.
- Judge real time by live overflows (`O` on the console) and the wall time of a finite run, not by
  total CPU.

<!-- BEGIN dramirezbe-template -->
## Optional skills

You may use these skills when relevant. Existing repository instructions still apply.

- **[dramirezbe-ODD-methodology](.agents/skills/dramirezbe-ODD-methodology/SKILL.md)** — plan,
  implement, and verify a change, or resume an existing ODD plan.
- **[dramirezbe-git-flow](.agents/skills/dramirezbe-git-flow/SKILL.md)** — prepare branches,
  commits, pushes, and pull requests against `main`, and manage `VERSION`, tags, and releases.
<!-- END dramirezbe-template -->

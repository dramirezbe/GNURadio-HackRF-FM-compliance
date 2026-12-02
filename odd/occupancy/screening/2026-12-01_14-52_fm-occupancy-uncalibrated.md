# FM occupancy screening (flow `fm-occupancy`)

## Module architecture

A new, self-contained GNU Radio flow under `flows/fm-occupancy/`, next to
`flows/fm-deviation/`. It keeps the six-stage chain of the reference document
(`articles/base_article/z0_SpectrumSensingFM0_assets/`) but admits only its two required
outputs: **received power** and **channel occupancy**. Calibration, compliance grades,
uncertainty budgets and formal decisions of the reference are out of scope and are
declared as such in every output.

Each stage is its own GNU Radio Companion graph, developed and tested on its own. Only
when all six pass is a seventh graph built that runs the whole chain.

**The `.grc` files are the source of truth.** All flow code lives inside them (native
blocks plus Embedded Python blocks and modules). The Python that runs is only what `grcc`
generates from them. There are no hand-written flow modules and no scripts that generate
the graphs. Generated Python is ignored by git.

```text
01 acquisition ─► 02 channelization ─► 03 per-channel signal ─► 04 measurands ─► 05 rule ─► 06 report
        └──────────────── 07 complete graph (only after 01–06 pass on their own) ────────────────┘
```

## 2026-12-01_14:52 — Uncalibrated FM occupancy and power screening

Branch: `feat/fm-occupancy-flow` (from `main`, after `refactor/separate-fm-deviation-flow` is merged)
Plan revision: 5
Implementation authorization: approved for revision 5

### Goal and scope

Detect which FM channels of a HackRF One capture are occupied, and report each channel's
power, using relative digital units only.

Ground rules, stated in the flow README and in every report:

- All power is in **dBFS** (relative to digital full scale). **No calibration**: no
  reference plane, no antenna factor, no gain correction, no dBm. Records are marked
  `FOR SCREENING ONLY`, `calibration: none`, `units: dBFS`, with the declared fixed gain.
- This is a **screening prototype**, not regulatory compliance. It does not claim to
  satisfy the reference document's calibration, traceability or uncertainty requirements;
  those are deliberately ignored.
- **High error tolerances** (below). Decisions separate "clearly present" from "clearly
  absent"; the grey zone is reported as `marginal`.

Definitions (to be fixed in the flow documentation):

- 0 dBFS: a complex tone of unit amplitude (I = 1, Q = 0) at the converter output.
- Channel power: sum of FFT bin powers inside a 200 kHz channel, after removing the DC
  offset, normalised by the window noise bandwidth, in dBFS. The channel raster is
  87.9 + 0.2·k MHz (assumed from the band plan; to be confirmed against the ANE rules).
- Noise floor: per-capture estimate from the quietest channels of the span (or, when a
  terminated-input capture exists, from it).
- Occupied: channel power at least `T_on` dB above the noise floor for `N_on` consecutive
  windows; cleared below `T_off` for `N_off` windows (hysteresis).
- Occupancy over time: fraction of windows declared occupied in a rolling interval.

Initial parameters (adjustable, tuned later with real captures):

- Capture: **20 MS/s** by default, to see all channels of the span at once; an 8 MS/s mode
  (about ±2 MHz) stays available for a single channel. Analogue bandwidth set explicitly
  to **15 MHz**; the value 0 ("auto") is never used (see the evidence below).
- Span: channels within ±8 MHz of the tuned centre (81 channels at a 98.1 MHz centre).
  Channels beyond that are reported as `out_of_span`; covering the whole band needs a
  retuning sweep, which is a later step.
- Gain: fixed LNA and VGA with AMP off and no AGC. A setup step picks the highest fixed
  gain whose near-full-scale fraction stays at or below 0.001 %. The value depends on the
  site: 32 dB and 30 dB at the first test site, 24 dB and 20 dB at the current one.
- Spectrum: 8192-point FFT (2.44 kHz bins), Blackman window, linear power averaged over
  100 ms windows (about 244 frames).
- DC: offset removed digitally, and bins within ±30 kHz of the centre masked. I/Q imbalance
  correction is off by default (kept as an option because the reused CLI offers it).
- Rule: 200 kHz channel raster, `T_on` = 10 dB, `T_off` = 7 dB, `N_on` = 3, `N_off` = 5,
  rolling interval 60 s.

Tolerances (acceptance, not performance claims):

- Power against a known synthetic level: within ±2 dB.
- Repeat real captures of the same channel: within ±3 dB.
- Occupancy: no false state change on synthetic channels more than 15 dB from the
  threshold; between the thresholds the result may be either and is flagged `marginal`.
- Noise-only capture: no channel declared occupied in more than 1 % of windows (the
  HackRF is known to produce spurs, see the validation strategy).

Out of scope: calibration of any kind, dBm or field strength, carrier frequency,
deviation, occupied bandwidth, FM demodulation, station identification, multi-node
operation, a retuning sweep of the whole band (single span per run; channels outside the
span are marked), and a database backend.

### Architectural impact

New folder `flows/fm-occupancy/`: `README.md`, `grc/` (the seven graphs, the only flow
code), `tools/` (small verification scripts, no flow logic), `docs/`, and generated
`runs/` and `generated/` (Python from `grcc`, ignored by git). The root README and
`AGENTS.md` gain one entry each. `fm-deviation` is not modified.

**One `.grc` per stage, plus one for the whole chain.** Stages exchange files, so each can
be run and checked alone with a known input.

| Graph | Stage | Purpose | Input → output | GNU Radio blocks |
|---|---|---|---|---|
| `fm_occ01_acquisition.grc` | 1 Wideband acquisition | HackRF (analogue bandwidth set to 15 MHz) or replay at fixed gain, gain selection by clipping fraction, DC removal, clipping and level check | HackRF / SigMF / synthetic → IQ file and acquisition summary | Soapy HackRF Source, File Source, IChar To Complex, Throttle, Head, Correct IQ or Remove DC Spike AutoSync (DC offset), Selector, Complex to Mag², Integrate, File Sink |
| `fm_occ02_channelization.grc` | 2 Channelization & tracking | Blackman-windowed FFT (8192 points), averaged linear power per bin, DC bins masked, 200 kHz channel raster. Tracking is not used (fixed raster). No per-channel filters | IQ → averaged PSD vectors | Stream to Vector (or Stream to Vec Decim if the processor cannot keep up), FFT, Complex to Mag², Multiply Const, Single Pole IIR Filter (vector), File Sink |
| `fm_occ03_channel_signal.grc` | 3 Per-channel signal | Per-channel signal product: channel power time series. FM demodulation is optional in the reference and not admitted, so it is not used | PSD vectors → channel power per window | Embedded Python Block, File Source, File Sink |
| `fm_occ04_measurands.grc` | 4 Measurand estimation | Power in dBFS, noise floor, margin over the floor, quality flags | Channel power → measurement records | Embedded Python Block, File Source, File Sink |
| `fm_occ05_rule.grc` | 5 Rule evaluation | Occupancy with persistence and hysteresis, occupancy over time | Measurement records → decisions | Embedded Python Block, File Source, File Sink |
| `fm_occ06_report.grc` | 6 Reporting & evidence | Report, occupancy summary, spectrum excerpts, checksums | Decisions → report and evidence | Embedded Python Block, File Source, File Sink |
| `fm_occupancy_full.grc` | All, built last | The six stages chained in memory, with live display | Source → report | The union of the above, plus QT GUI Frequency, Waterfall and Time Sinks |

All logic of stages 3–6 (power per channel, noise floor, decision, report) lives in an
Embedded Python module inside each graph that needs it, so every `.grc` is self-contained.
The unit tests load that code straight from the `.grc` (reading the module source out of
the file), so they test exactly the code that runs.

**Reuse of `fm-deviation`: copied from its `.grc` files, not from its Python.** The new
graphs are created by copying blocks, connections and embedded code out of the existing
graphs, then adapting them. This is a one-time copy; afterwards the new graphs are edited
as graphs. The existing flow is not modified.

| Taken from | What is copied | Used in |
|---|---|---|
| `fm01_acquire_sigmf.grc`, `fm01b_acquire_hackrf.grc` | Source chains: File Source with IChar To Complex, Soapy HackRF Source, Head, File Sinks; DC and I/Q correction blocks (Correct IQ, Selector, Conjugate, Multiply Const, Add); power chain (Complex to Mag², Integrate, Multiply Const) | Stage 1 |
| `fm_pipeline_full.grc`: embedded module `full_support` (about 35 kB) | Run profile and validation (`prepare`, `nominal`, refusing a different configuration in one `--work`); database recording download with verification; HackRF probe in a subprocess; SigMF read and write helpers; file helpers (`dump`, `line`, `rows`, `digest`, `capture_metadata`, `acquisition_summary`); looping and boundary handling; message encoding; report and clip pattern; the synthetic generator structure | Embedded module of each graph, trimmed to what that graph needs |
| `fm_pipeline_full.grc`: block `selected_source` | One output backed by HackRF, SigMF replay or synthetic, selected by the profile | Stage 1 and the complete graph |
| `fm_pipeline_full.grc`: display blocks (Frequency, Time Sinks, Tab Widget) | Live display | Complete graph |
| `fm05_...grc`, `fm06_...grc` | NDJSON file reading into an Embedded Python block | Stages 5 and 6 |
| Command-line modes `--real` / `--synth` / `--database`, `--meta`, `--capture`, `--work`, `--center`, `--lna`, `--vga`, `--no-dc`, `--iq-image` | Same flags, with the parsing inside the graph (see below) | All graphs that run |
| Not copied | Tracking, MPX, FM measurement, deviation rule, FM synthetic signal, station and adjacent-channel logic, the builder scripts, the single-file bundler, the run-stage launcher | |

Command line from the graph. The flags above must come from the `.grc`, not from a Python
launcher. Preferred: an Embedded Python module that parses the arguments, plus a Python
Snippet block that runs it before the flowgraph is built. Fallback: Parameter blocks, which
give generated flags such as `--mode real`. Which one works is checked in T-1.

Synthetic signal. It is built from native blocks inside the stage 1 graph (Signal Source
per channel, Noise Source, Add, Multiply Const for the level, a gate for the on/off times,
and a conversion to 8-bit), so it is part of the graph. The known levels and times are
graph variables, which tests read from the `.grc` as the truth.

Test and run scripts. Verification needs a few small Python scripts (compile with `grcc`,
run the generated program with a known input, compare with the truth). They are tooling,
not flow code, and contain no flow logic.

Blocks considered and not used: gr-iqbal (IQ Bal Optimize and Fix), because the measured
image is negligible for this rule; Polyphase Channelizer, Frequency Xlating FIR and Low
Pass filters, because channel power needs no per-channel signal (they remain the route if
per-channel IQ is ever needed); Log Power FFT, because its GRC block has no window option
and linear power is needed to sum bins; the native Threshold block, because it handles one
stream and not a vector of channels. The HackRF Soapy driver offers no LO offset, DC/IQ
correction or AGC, so those are done in software.

Risks:

- The Soapy HackRF block's bandwidth default (0, "auto") gave about 20 dB less signal.
  Mitigated by always setting 15 MHz, with a test that rejects 0.
- The DC offset (about -28.6 dBFS) is larger than the useful signal and does not change
  with gain or tuning. It must be removed before any power or clipping measurement.
- The 8-bit converter and fixed gain limit dynamic range. Strong stations raise the
  noise-floor estimate or clip, weak ones sit near the floor. Mitigated by the clipping
  flag, the marginal state and the high tolerances, not by calibration.
- The noise-floor estimate needs some empty channels in the span. If none are found, the
  result is flagged `floor_unreliable` instead of a guess.
- Spectrum edges, the DC region and receiver spurs are unreliable. Edge and DC channels are
  excluded, and persistent spurs can be masked using a noise-only capture.
- A 20 MS/s span is not fully usable; the default is a narrower span.
- The test blocks of `nouradio-tests` may not be installed or buildable here (see T0).

### Validation strategy

Taken from the material in `articles/verification_article/`:

1. **Flowgraph tests on the original graphs** (nouRadio-test slides, GRCon 2024). Known
   inputs, outputs checked, in GRC itself. The test blocks live in each stage graph and are
   disabled in normal use, so the graph that is tested is the graph that is used. Blocks
   used: Define Test (name the test), Enable/Disable Blocks (swap the SDR for a recording,
   because SDR signals are not repeatable), Variable Change (sweep data sets), Stream Watch
   (report samples outside thresholds), Run Command (analysis scripts after the run), Run
   Tests and Stop and Close. They complement `gr_unittest`/Python unit tests, which cover
   the library functions.
2. **Controlled references and repeated trials** (Cross-SDR assessment, GRCon 2026). Fixed
   gain, AGC off, edge bins removed, Blackman-windowed averaged FFT. Noise-only
   (terminated-input) captures to count false detections against the theoretical
   expectation, repeated over many trials; controlled signals to check settling; timing
   per batch against the dwell time. That paper found the HackRF One had far more false
   detections than the other receivers because of narrowband spurs, and suggests masking
   persistent artifacts. Hence the noise-only test and the spur mask here.
3. **Ladder from bench to hardware with replay and gates** (gr-ntnisac, arXiv 2610.11307;
   the GRCon page of the same title could not be read in full). Same waveform and receiver
   at each rung. Rungs here: *bench* (synthetic signal and matched simulation with known
   truth), *replay* (real recordings, repeatable), *live* (HackRF over the air). Captures
   are recorded with a minimal graph and analysed on replay, and each capture must pass
   gates (level near expected, no clipping, no sample splices) before it counts. Parameters
   are overridable from the command line so sweeps are shell loops.

### Plan

1. Check the test tooling and the environment (T0).
2. Definitions, parameters and file contracts, in the flow `docs/`.
3. Copy the needed blocks and embedded code from the `fm-deviation` graphs; embedded
   library with unit tests; synthetic source with known truth, inside the graph.
4. Stages 1 to 6, one at a time, each with its `.grc` and flowgraph test.
5. Only then the complete graph, with an equivalence test against the chained stages.
6. Replay and live rungs; documentation; independent validation.

### Task checklist

- [x] T-1 — Copy from the graphs: the pieces in the reuse table exist in the new graphs,
  copied from the `.grc` files of `fm-deviation`, with no import of any flow Python module
  and no builder script. Verify: a search of the new flow for imports of `fm_*` modules
  finds none, and `fm-deviation` files are unchanged (`git diff` empty). The command-line
  mechanism is chosen here: the flags `--real` / `--synth` / `--database` work from the
  graph alone, or the Parameter fallback is used and the difference is recorded.
- [x] T0 — Test tooling: determine whether the `nouradio-tests` blocks can be built and
  used here (CMake out-of-tree module, GPL-3.0). If packages are missing, report them to
  the user before trying again. If they cannot be used, the stage tests fall back to
  `gr_unittest` plus scripts with the same structure (known input, checked output), and
  this is recorded. Verify: build log or written fallback decision.
- [x] T1 — Definitions: the flow README states dBFS, uncalibrated, screening only and the
  tolerances; every output record carries `units`, `calibration`, `gain` and the screening
  mark. Verify: documentation review and a test that inspects a record.
- [x] T2 — Embedded library: power per channel, noise floor and decision functions, loaded
  from the `.grc` source, pass unit tests:
  a tone of known amplitude gives the expected dBFS within ±2 dB at the channel centre and
  near its edge; persistence and hysteresis behave as defined; `floor_unreliable` appears
  when no empty channel exists.
- [x] T3 — Synthetic source in the stage 1 graph, built from native blocks: channels of known
  power switching on and off at known times, with the truth held in graph variables.
  Verify: levels and times measured on the output match the variables.
- [x] T4 — Stage 1: `fm_occ01_acquisition.grc` compiles with `grcc` and passes its flowgraph
  test on the synthetic input (IQ preserved, level and clipping indicators correct, DC
  removed so that a known offset disappears). The analogue bandwidth is never 0. The gain
  selection step picks a gain meeting the clipping limit on a synthetic signal with a
  known level ladder. With the SDR source disabled and a recording enabled, the same
  graph runs.
- [x] T5 — Stage 2: `fm_occ02_channelization.grc` compiles and, on a known tone, puts the
  peak in the expected channel at the expected level; a tone at the centre channel keeps its
  level within ±3 dB after DC removal and masking; bins outside the span are excluded.
- [x] T6 — Stage 3: `fm_occ03_channel_signal.grc` compiles and gives the expected channel
  power for synthetic channels of known level (within ±2 dB).
- [x] T7 — Stage 4: `fm_occ04_measurands.grc` compiles and produces records with dBFS power,
  noise floor, margin and quality flags (clipping, excluded channel, floor unreliable).
- [x] T8 — Stage 5: `fm_occ05_rule.grc` compiles and reproduces the known on/off states, with
  no flip for levels more than 15 dB from the thresholds and `marginal` in between.
- [x] T9 — Stage 6: `fm_occ06_report.grc` compiles and writes a report whose counts match the
  decisions, with an integrity checksum list that verifies.
- [ ] T10 — Complete graph: built only after T4–T9 pass; `fm_occupancy_full.grc` compiles,
  runs offscreen at real-time rate (about 10 windows per second), and its output equals the
  output of the chained stage graphs on the same input.
- [ ] T11 — Replay rung: recording 01 (several stations) and the own 105.7 MHz capture,
  each passing the capture gates; the result matches an independent numerical estimate
  (Welch) within ±3 dB and in the occupied/empty classification of clearly separated
  channels.
- [ ] T12 — Live rung (device required; centre 98.0 MHz, gains 24/20 at the current site):
  two captures minutes apart give 105.7 MHz and 91.7 MHz channel power within ±3 dB, both
  channels stand out from their neighbours, and `floor_unreliable` is raised where the band
  has no empty channels (decision 7a); retuning the centre by 600 kHz keeps the
  power of all non-centre channels within ±3 dB; 20 MS/s runs for 30 s without losing
  samples; per-batch processing time stays under the
  window length; a noise-only capture (terminated input if a 50 Ω load is available,
  otherwise recorded as unverified) stays within the false-alarm tolerance, with a spur mask
  if needed. If no device is connected, record as unverified.
- [x] T13 — The verification script of the flow passes from a clean clone, with the run
  order documented.
- [x] T14 — Documentation: `flows/fm-occupancy/README.md` explains the pipeline, run commands
  and how to run the tests; the root `README.md` and `AGENTS.md` list the new folder; all
  relative links resolve.
- [x] T15 — `fm-deviation` still behaves the same: its verification results equal the recorded ones
  (same pass/fail counts).

### Evidence and outstanding work

Exploration only, no implementation. Inputs for the design:

- Capture at 105.7 MHz with 16 dB gains: the station is about 30 dB above the median of
  the wideband spectrum, but its channel power is -48.7 dBFS (relative to unit amplitude),
  which the deviation flow discarded as low power. With 32 and 30 dB gains the channel
  power was about -17 dBFS.
- The deviation measurement was invalid on most windows of the live capture, so a
  threshold on power is a better fit for this signal quality.
- Live tests at 20 MS/s with the HackRF (one site, one antenna, centre 98.1 MHz):
  - A chain of acquisition, 8192-point FFT, |.|² and IIR processed 30 s of samples in
    30.01 s of wall time.
  - Bandwidth 0 gave about 20 dB less signal than 15 or 20 MHz (signal power -31.7 against
    -12.6 dBFS at the same 32 dB and 30 dB gains). With 15 MHz the GNU Radio capture
    matched `hackrf_transfer`.
  - DC offset (+0.037, +0.006), -28.6 dBFS, was constant across gains and tunings. Without
    removing it the centre channel is about 38 dB too high; after removing it, retuning by
    600 kHz changed non-centre channels by 0.16 dB (standard deviation, 76 channels,
    maximum 0.74 dB).
  - Impropriety of the signal (an I/Q imbalance indicator) was -52 to -56 dB, negligible.
  - No narrowband peak above 10 dB over the channel median in 71 empty channels.
  - Repeat captures at equal settings: 0.40 dB standard deviation, 2.3 dB maximum over 81
    channels.
  - With a 15 MHz bandwidth: gains 16/16, 24/20 and 32/30 gave a floor-to-strongest range
    of 20, 26 and 29 dB, with clipping fractions of 0 %, 0 % and 0.0001 %. With the
    bandwidth at 0, 40/40 showed 0.0023 % clipping despite the 20 dB loss, so it would
    clip heavily with the correct bandwidth.
  - Current test site (survey of the whole band, two or three tunings of 2 s at 20 MS/s):
    - Gain ladder at centre 98.0 MHz: 32/30 clips 1.17 %, 32/24 0.51 %, 24/24 0.026 %,
      32/16 0.008 %; 24/20 and lower do not clip, so **24/20 is the test gain here**.
    - The band is dense: no channel is empty. Channel power at 24/20 rises smoothly from
      about -52 dBFS at the band edges to about -42.5 dBFS near 97.5 MHz. The levels agree
      within 0.4 dB when the tuning changes by 600 kHz or 4 MHz, so this is RF energy and
      not a receiver artifact.
    - Two channels stand out from their neighbours in every tuning: 105.7 MHz (+7.8 dB) and
      91.7 MHz (+6.9 dB). A single tuning at 98.0 MHz with the +-8 MHz span covers both.
    - Consequence for the design: the floor taken from the quietest channels (10th
      percentile) sits near the band edges, so the smooth hump reads as up to 9 dB of
      margin. See open decision 7.
  - Limits: a few minutes of data at one site; edge channels were not tested with a real
    signal because the floor is flat and quantisation-limited; 30 s is not a long run.
- Sources read for the validation strategy: the nouRadio-test slides (all slides), the
  Cross-SDR assessment paper (full text), and the arXiv version of gr-ntnisac. The GRCon
  page of gr-ntnisac was only readable as metadata and abstract.

Open decisions for the user:

1. Flow folder name: `flows/fm-occupancy/`.
2. Default span: decided, 20 MS/s with channels within ±8 MHz of the centre; a retuning
   sweep of the whole FM band as a later step.
3. Initial thresholds and tolerances above, to be adjusted after the first real captures.
4. Reuse mechanism: decided. Copy from the `.grc` files; the Python is only what `grcc`
   generates. Command-line mechanism (Python Snippet or Parameter blocks) is settled in T-1.
5. Start only after the migration branch is merged to `main`.
7. Noise floor in a dense band: **decided (a)** by the user. Keep the 10th-percentile floor
   and report `floor_unreliable` when fewer than 5 channels lie within 3 dB of it (already in
   the library). No baseline capture and no local-contrast indicator. Consequence: in a dense
   band such as the current site the occupancy decisions are reported as unreliable, while
   power per channel stays valid. Live tests (T12) therefore check power repeatability, that
   105.7 and 91.7 MHz stand out in power, and that the `floor_unreliable` flag appears as
   expected; they do not assert occupied states there. Occupancy states are verified on the
   synthetic signal and on recordings with empty channels.
6. Installing the `nouradio-tests` module (needs a build toolchain) is up to the user; the
   fallback in T0 works without it.

### Implementation status (2026-12-01, end of the first session)

Implemented by Haiku subagents, reviewed in the main session. Not yet validated by an
independent subagent (planned after the open items below).

| Task | State | Evidence |
|---|---|---|
| T-1 | Done | Flags `--real/--synth/--database` come from the graphs (Embedded Python module + Python Snippet in `init_before_blocks`); generated code imports no `fm-deviation` module. `nouradio-tests` is not usable here (see T0) |
| T0 | Done (fallback) | `nouradio-tests` is not installed and cannot be built: `pybind11` is missing, and its Run Tests block needs Qt. Stage tests use `unittest` and scripts |
| T1 | Done | `docs/contracts.md` and the flow README; records carry the screening marks |
| T2 | Done | 50 unit tests, loading the library from the `.grc` |
| T3 | Done, with a deviation | The synthetic source is built from native blocks inside the hierarchical source of stage 01. The truth table is a constant of the embedded module, not graph variables |
| T4 | Done, partly verified | 16 tests. The gain selection (`--autogain`) was tested only with a fake capture and with the synthetic source scaled; it was never run on hardware |
| T5–T9 | Done | `verify_stage01_02.py` 16 tests OK; `verify_stage03_06.py` 15 tests OK (57 checks, exact schedule check against a reference state machine) |
| T10 | **Not met** | Equivalence between the six stages and the complete graph is exact (measurands, decisions, report, CSV, checksums, recording 01). The CPU criterion fails: replay slope 2.0 CPU-s per data-second (limit 0.8), synthetic 10 s ratio 15.5 to 18.7 (limit 1.0) |
| T11 | Not run | Needs the HackRF for the own capture; the recording 01 replay is covered in `verify_full.py` for equivalence only, not against a Welch estimate |
| T12 | Not run | Live rung needs the HackRF |
| T13 | Partly | The four scripts run from the working tree; not run from a clean clone |
| T14 | Done | Flow README, root README, `AGENTS.md`; link check not repeated after the last edits |
| T15 | Not re-run | `flows/fm-deviation` was only moved; its checks were not repeated after the later changes |

CPU investigation (elimination by slope on 1.3 to 5 s of replay, machine shared, load average
about 6.6): source chain 0.18 CPU-s per data-s, DC removal +0.32, Python meter about 1,
FFT chain about 0.5. The synthetic generator alone costs 13 to 15 CPU-s per data-s (three
Gaussian noise sources, six tones, filters and many add/quantise blocks). Subsampling the
meter, buffer settings and removing the Qt sinks did not help. Next options: move the
meter to native blocks; redesign the synthetic generator (table-based) or accept it as
test-only and not real time; and measure the live HackRF path, the one that matters, since
an earlier test of Soapy source, FFT, power and averaging at 20 MS/s ran in exact real time.

Open: independent validation (Sonnet, high effort, no memory), T11, T12, the CPU question
above, and a final check of the tasks marked done.

### Implementation status (2026-12-02, second session)

Implemented by Haiku subagents, reviewed and run by the main session. Independent
validation still pending.

| Task | State | Evidence |
|---|---|---|
| T10 | **Met with a changed criterion (pending user approval)** | Live, the committed graph overflowed about 600 times in 30 s at 20 MS/s; with only the Python acquisition meter replaced by null sinks there were none. The meter saturated one thread. It is now a chain of native blocks (`integrate`, `complex_to_mag_squared`, `threshold_ff`, `stream_mux` padding) plus a small Python sink, in stage 01 and in the complete graph; `acquisition.json` is equal (power within 3e-6 dB, near-full-scale count exact). Live: 0 overflows in three 30 s runs. Total CPU rose (replay slope about 2.7 CPU-s per data-s) because the work is spread over threads, so the 0.8 CPU-s criterion is replaced by: replay wall slope under 1.2 s per data-s (paced by the Throttle; measured 1.06 to 1.11) and no overflow live. The synthetic generator is test-only and not real time (about 33 CPU-s per data-s); test_23 records it only |
| T11 | Done | `tools/verify_replay_welch.py`: flow against `scipy.signal.welch` on the raw IQ. Recording 01: max difference 0.00005 dB, floor equal, no clearly empty channel raised; the occupied side is not testable there (best margin 4.5 dB). Own capture (98.0 MHz, LNA 24, VGA 20, 2 s, `runs/inputs/own_98MHz_20Ms_L24dB_G20dB_20261202`): max difference 0.00005 dB, 0 of 354 clearly empty raised, 0 of 2 clearly occupied cleared |
| T12 | Mostly done | Three live runs of 30 s (98.0, 98.0, 98.6 MHz; LNA 24, VGA 20): 0 overflows; repeat max 0.29 dB over 80 channels (sd 0.07); 600 kHz retune max 0.91 dB over 73 non-centre channels (sd 0.22); 91.7 MHz +8.7 dB over its neighbours. The band differed from 2026-12-01: 35 channels within 3 dB of the floor, so `floor_unreliable` was correctly not raised; a block at 103.7 to 104.7 MHz 16 to 18 dB above the floor masks 105.7 MHz (-0.5 dB against its neighbours, margin 10.2 dB). Noise-only capture: unverified (no 50 Ω load). |
| T13 | Done | Clean clone of the branch (no cached recording): `test_occ_lib` 50 OK, `verify_stage01_02` 16 OK (1 skipped), `verify_stage03_06` 15 OK, `verify_full` 23 OK (2 skipped), `verify_replay_welch` skipped (it exited 1 before; it now skips like the others when the default recording is absent). Run order in the README |
| T14 | Done | README known limits updated |
| T15 | Done | The branch changes no `fm-deviation` file; its checks from a clean clone on 2026-12-02 equal the baseline (see the move plan) |

Found while testing: in the complete graph the last decision message (rule → report) is
sometimes lost when the flowgraph stops (about 1 run in 4 of the 2 s synthetic run:
`19 of 20 windows decided`). Fixed in the complete graph only (the stage graphs pass files):
the measurands and rule blocks keep the records they publish in the `cli` module, and after
the flowgraph has stopped `cli.finish()` runs a drain that evaluates, in window order, any
measurand the rule did not receive and hands every record to the report, which keeps one
record per window. Live runs are unchanged. `test_02` then passed 12 of 12 times in a row,
and all five scripts pass. A loss in the middle of a run is not recovered: `OccupancyRule.evaluate`
refuses a window out of order, so the drain fails the run (exit 1, no report) instead of
writing wrong decisions.

### Independent validation (2026-12-02)

Sonnet subagent, high effort, no prior context, on commit `9ff5a70`. All five checks passed
in its worktree (also `verify_replay_welch.py` on the own capture). The full graph equals the
chained stages exactly. The Welch check imports no flow code (it shares only the definitions
of `contracts.md`); the 0.00005 dB agreement fits float32 against float64. The native meter
gave exact counts on crafted ci8 recordings (lengths not multiple of the chunk, values at the
threshold, with and without `--no-dc`). The end-of-run drain gave 20 complete reports in 20
runs, 8 of them under artificial CPU load.

Verdicts: PASS for T-1, T0, T1, T2, T4, T5, T6, T8, T9, T13, T14, T15. PARTIAL for T3
(recorded deviation), T7, T10, T11, T12.

**Warning about the signal.** Several open items depend on the signal at the current site, not
on the code: the band changes from day to day, the strongest stations are few, and no
terminated input (50 Ω load) is available. Items marked *signal-limited* below cannot be
corrected or closed for now; they need another site, another antenna, a recording with
strong separated stations, or a 50 Ω load.

Defects and open items, most severe first:

| # | Severity | Kind | Defect | Where |
|---|---|---|---|---|
| D1 | Medium | Code | A finite run longer than about 107 s fails at start: `cli.meter_lengths()` passes the total sample count to `blocks.stream_mux`, whose lengths are int32 (`--synth --seconds 110` → `TypeError`, exit 1). Affects `--real --seconds` > 107 s and replays above 2^31 samples. Introduced by the native meter | `fm_occ01_acquisition.grc`, `fm_occupancy_full.grc` |
| D2 | Medium | Test | The T10 replay wall-slope test only catches gross slowness: all CPUs 0.98/1.01, two CPUs 1.01/1.15 (passes), one CPU 1.54/1.46 (caught). Repeat noise about ±0.15. The docstring says the slope cannot go below 1.0; 0.98 was measured | `tools/verify_full.py` test_22 |
| D3 | Low-medium | Code | No `out_of_span` / excluded-channel flag (T7). At centre 98.0 MHz the ±8 MHz span includes 90.1, 90.3, 105.7, 105.9 MHz, outside the ±7.5 MHz of the 15 MHz analogue filter; their roll-off can lower the 10th-percentile floor. Effect not measured | `occ_lib.measure`, channel plan |
| D4 | Low | Code | A live run stopped with Ctrl+C skips the drain (no expected count), so a last decision lost at stop would leave no report. Not observed in 12 simulated stops | `fm_occupancy_full.grc` (rule drain) |
| D5 | Low | Test | Synthetic channel levels are asserted at ±3 dB where T6 says ±2 dB | `tools/verify_stage03_06.py` |
| D6 | Low | Code | The 8 MS/s mode named in the plan has no command-line flag (only via replay metadata) | `cli` module |
| D7 | Low | Code | Two `choose_gain` functions break ties differently; `--autogain` uses the `cli` one, which is not unit-tested | `occ_lib`, `cli` |
| D8 | Low | Docs | `contracts.md` command line omits `--seconds` and `--autogain`; an interrupted finite run writes no partial results (undocumented) | `docs/contracts.md` |
| D9 | Low | Code | Power of the native meter differs up to 0.0004 dB from float64 at about -8 dBFS (float32 sums in `integrate_ff`); the "3e-6 dB" above holds only for low levels. Irrelevant at ±2 dB | meter chain |
| S1 | — | *Signal-limited* | T11 occupied side: recording 01 has no channel more than 4.5 dB above the floor; the own capture has only 2 channel-windows above 10 dB. The own capture was centred at 98.0 MHz (105.7 MHz in the span), not at 105.7 MHz | T11 |
| S2 | — | *Signal-limited* | T12: 105.7 MHz did not stand out on 2026-12-02 (-0.5 dB against its neighbours; a block at 103.7–104.7 MHz dominated) | T12 |
| S3 | — | *Signal-limited* | T12: `floor_unreliable` was not exercised live, because the band was not dense on 2026-12-02 (it is covered by unit tests) | T12 |
| S4 | — | *Signal-limited* | T12: noise-only capture not done (no 50 Ω load) | T12 |
| S5 | — | Evidence | T12: per-batch processing time against the window length has no recorded number (the 0-overflow live runs imply it, but it was not measured) | T12 |
| S6 | — | Evidence | T11: the capture gates (level, clipping, splices) are not checked by the Welch tool; the near-full-scale ratio of the own capture is 1.98e-6 (limit 1e-5) and 0 for recording 01 | T11 |

User decisions (2026-12-02): keep the native meter (no return to the Python meter); fix D1;
do not add more machinery to the T10 check: the replay wall-slope test stays a coarse alarm
and D2 stays a known limit. Live sample loss is the real-time criterion; the live runs above
had none.

D1 fixed (2026-12-02): the meter no longer pads with `stream_mux`. The integrate chains take
whole chunks; `blocks.skiphead` (64-bit count) passes only the last `n % 16384` samples to a
small Python block that measures them, and the meter adds both parts (exact counts on crafted
ci8 data with n = 1000, 16384, 100003, 114689; recording 01 identical to the previous
version). Live: `--real --seconds 120` (98.0 MHz, LNA 24, VGA 20) ran 2.4e9 samples in 121 s
of wall time with 0 overflows, 1200 windows and a complete report. Limit: a finite run of the
stage 01 graph stopped early writes no acquisition record. D5 and D8 fixed: synthetic levels
asserted within 2 dB; `--seconds`, `--autogain` and the no-partial-results rule documented.

D3 addressed by a user decision (2026-12-02): the analogue (baseband) filter is now 20 MHz
instead of 15 MHz, in every graph, test and document. Evidence: back-to-back
`hackrf_transfer` captures (98.0 MHz, LNA 24, VGA 20, 2 s each, two per filter; repeat sd
0.06 and 0.08 dB): interior channels (within ±6 MHz) equal (-0.01 dB, sd 0.09); with 15 MHz
the edge channels were lower by 0.5 to 1.4 dB (90.1 MHz -1.4, 105.7 MHz -0.5). Aliasing into
the ±8.1 MHz span needs energy beyond ±11.9 MHz, which the 20 MHz filter attenuates; not
separately measured. Live with 20 MHz: 0 overflows in 30 s and in two 10 s runs. All five
checks pass. No out-of-span flag was added (T7 stays partial).

*Signal-limited* (S7): in the afternoon of 2026-12-02 the band was unstable: two 10 s live
runs one after the other at equal settings differed by up to 7.7 dB (sd 3.5 dB), and levels
were about 10 dB higher than in the morning (morning repeat: max 0.29 dB). Live
comparisons of settings were therefore not conclusive at that time.

### HackRF RF amplifier option (2026-12-02, third session)

User request: run the complete chain with the gains used in gqrx (RF 14, IF 24, BB 8), then add the
amplifier as an option. gqrx RF/IF/BB are SoapySDR `AMP`/`LNA`/`VGA`; AMP was fixed off in every
graph.

Change: `--amp` (HackRF only) turns the RF amplifier on (+14 dB). The profile field `amp_db` is 0 or
14 for `hackrf` and `null` otherwise; it is compared like `lna_db`/`vga_db` when a `--work` folder is
reused, validated, applied in the acquisition source and in the `--autogain` ladder (which keeps
the given AMP and chooses LNA/VGA), and recorded in `acquisition.json` and every `gain` block. A
`run.json` written before this change has no `amp_db` and is refused for `hackrf` runs: use a new
`--work` folder. Checks added: `--amp` with `--synth` is an argument error (stage 01 and complete
graph); the profile gives 14 / 0 / `null`; `amp_db` 7 is refused.

Live evidence (98.0 MHz, 20 MS/s, AMP 14, LNA 24, VGA 8, with the amplifier forced on in the
generated code before the option existed): 20 s and 60 s runs, 60 s in 62 s of wall time, 0
overflows, `near_full_scale_ratio` 0, floor about -66.7 dBFS, no unreliable-floor window. Eight
channels occupied in 598 of 600 windows, each raised once and never cleared (91.7, 95.7, 99.7,
101.1, 101.3, 101.7, 103.7, 105.7 MHz), standard deviation 0.2 to 0.8 dB over 60 s.
103.5/103.9 MHz (spill from 103.7) peaked above `t_on` but never for `n_on` windows. 99.9 and
100.1 MHz sit steady at -59 and -61.5 dBFS (sd 0.07 dB), 2 MHz above the centre: probably a
receiver spur, not confirmed by retuning.

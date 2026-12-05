# FM full operator panel — one spectrum

Plan revision: 2
Implementation authorization: approved for revision 2 (2026-12-04)
Status: Closed. The final panel uses one spectrum, a 10 s waterfall and 2% startup volume.

Revision 2 adds a waterfall under the spectrum. Revision 1 is complete and its authorization and evidence
below are historical. Phase-2 ANE rules remain a separate change.

## 2026-12-04 22:52 — Remove the separate detection chart

Historical authorization: approved for revision 1 (2026-12-04)

The operator needs a single full-width RF spectrum over the station table, with FM tuning/audio controls
and the station's numeric deviation card still in the panel. The standalone per-channel detection chart is
redundant. This replaces the previously planned repair of that chart in the integrated `fm_full` operator
panel, not work on the standalone PSD diagnostic or the separate phase-2 ANE rules. The user also requested
a 10% initial audio level for the full Qt panel and its validation.

### Architecture and verification

- [x] Remove only the second Qt sink and its styling in `fm_full.grc`. Expand the spectrum over both grid
  columns. Retain its PSD, local noise floor, floor plus adaptive threshold, detected bins, edge/shading and
  DC marker. Drain the five existing per-channel display ports with a vector null sink so the hierarchy and
  standalone graph remain compatible. Keep all PSD and record messages, detection/OBW calculations, launch
  options, tuning, audio processing and the station table/card unchanged. Start the panel's audio slider
  and DSP volume at 10%, without changing the system volume or the standalone demod graph.
- [x] Compile all graphs. In a finite synthetic Qt run verify there is one spectrum with actual data and all
  four trace labels, while the table receives recorded presence/OBW and the card and tuning controls remain.
  Verify the initial slider and DSP gain agree at 10%.
  Run the existing headless synthetic checks for detection and measurements. Update the operator README and
  contracts. No HackRF run is necessary for this display-only check unless requested separately.

### Evidence before changes

The previous live run's capture (`flows/fm-full/runs/phase1-qt-deviation-card-A3PLrE/panel.png`) shows the
main spectrum, table and card updating while the second Qt plot stays at zero. The spectrum already has four
independent inputs from `fm_psd`; the second plot does not feed the detection or records.

Rollback boundary: the `fm_full.grc` spectrum layout, second-display wiring and startup audio level, plus the
matching operator docs and focused GUI verification. No phase-2, RF or demod changes.

### Verified on 2026-12-04

- `uv run python tools/build.py` compiled all four hier blocks and four top graphs.
- `uv run python tools/verify_full.py --skip-build` passed all five headless synthetic scenarios.
  `uv run python tools/verify_deviation_card.py` also passed its quantile, exact-exceedance, invalid and retune checks.
- `uv run python tools/verify_single_spectrum.py --screenshot runs/single-spectrum-h8n1iabn/verified-panel.png`
  finished a silent 12 s Qt synthetic run. It confirmed one full-width spectrum and 120 vectors consumed by
  each of its four labelled inputs, with numeric checks on their levels/masks. The table showed 100% presence
  and valid OBW for the selected 91.7 MHz fixture, the deviation card populated, and receiver/slider both
  started at 10%. Audio frames went to a null sink and the HackRF was not used.

### Live follow-up requested by the user

- `uv run --no-sync python -u generated/fm_full.py --real --seconds 30 --freq 95.7 --amp 14 --lna 16 --vga 14
  --measurement-min-margin-db 10 --work runs/phase1-qt-single-spectrum-real-aJreCD` used the 10% startup audio
  level and finished 30.00 s in 31.08 s wall, with 300 windows, three complete blocks, no visible `O`, one `aU`
  and 0% clipping. The single spectrum, overlays, table and deviation card are visible in `panel.png` from
  that run. Presence was 100% at 95.7 MHz, OBW 195.31–209.96 kHz and margin 17.14–18.25 dB. Deviation data
  are from the diagnostic gate and not a compliance determination.

## 2026-12-04 23:06 — Add a waterfall to the operator panel

### Layout and architecture

- Keep the compact station, frequency, demod and volume controls at the top, with volume initially at 10%.
  Stack the full-width spectrum, a shallower waterfall, the station table and the numerical deviation card
  in that order. Keep the table taller than the waterfall where space permits. Do not reintroduce the separate
  detection chart, move the detection overlays out of the spectrum, or change the table's measurements.
- Feed the Qt waterfall from the existing `psd_window` messages, which already carry the 8192-bin dBFS
  vector and sample-end timestamp. Keep a bounded history of 300 PSD windows (about 30 s). The newest data
  appear at the top. Use a labelled, fixed dBFS color scale with the same limits across windows so changes in
  color reflect signal changes. Startup has an unfilled history until data arrive.
- Align waterfall columns with the actual spectrum canvas, not the full widget including its legend. Keep
  the same RF span and a shared selected-frequency marker. Draw through Qt at a bounded cadence, preserving
  peaks when shrinking bins horizontally. Reuse the PSD rather than adding a new FFT or coupling the waterfall
  to detection, records, or audio. Do not add a dependency or a new output file for history.

### Acceptance checklist

- [x] Verify 300-row rollover, newest-at-top ordering, startup behavior, fixed color mapping and bin-to-RF
  correspondence with known synthetic peaks. Verify alignment and marker after resize and retune.
- [x] Compile all graphs and exercise a finite synthetic Qt run with the audio sink muted in the verifier.
  Verify the spectrum still shows all four traces, the table and deviation card update, and audio starts at 10%.
  Run the existing synthetic pipeline verifier to confirm presence/OBW and deviation behavior are unchanged.
- [x] Update the operator README and contracts. Record whether the history/GUI update is bounded and include a
  screenshot, the exact verification commands and results. No live hardware run is required for this GUI change.

Rollback boundary: the Qt layout and waterfall display/receiver, its focused verifier and documentation.
Do not alter the PSD hierarchy, detection/OBW rules, demodulation or the prior single-spectrum/volume changes.

### Revision 2 verification

- `uv run python tools/build.py` compiled four hierarchical blocks and four top graphs.
- `uv run python tools/verify_full.py --skip-build` passed all five headless synthetic scenarios.
- `uv run python tools/verify_single_spectrum.py --screenshot runs/verify-waterfall-v5RMah/panel.png` passed
  300-row rollover, startup, intentionally skipped display rows, fixed scale, narrow/brief peak preservation and
  the bounded 32-window handoff. The finite 12 s synthetic Qt run consumed 120 vectors on each of the four
  spectrum traces, aligned the 91.7 MHz peak and selection before and after resizing/retuning, populated the
  table and deviation card, and confirmed 10% starting volume. The capture shows the visible pane and legend.
- The ring stores 300 rows of 8192 indexed pixels. The renderer updates at a 100 ms cadence and caches the
  painted image until a row arrives or the plot dimensions change. No history is persisted. Audio was muted
  by the test harness and no HackRF was opened.

### Startup volume follow-up requested by the user

- [x] Set the integrated demodulator and slider to 2% at startup. Leave system volume and the standalone
  diagnostic unchanged. Update the GUI verifier and docs, then exercise a 30 s live run with the waterfall.
- `uv run python tools/build.py --only fm_full` succeeded. An offscreen startup check with the audio sink
  replaced verified the slider, core volume and the actual multiplier (`2.6666666e-07`, or `0.02 / 75000`).
- `uv run --no-sync python -u generated/fm_full.py --real --seconds 30 --freq 95.7 --amp 14 --lna 16 --vga 14
  --measurement-min-margin-db 10 --work runs/phase1-qt-waterfall-real-REFpIl` processed 30.00 s in 31.07 s
  wall, 300 windows and three blocks, with no visible `O` or `aU` and 0% clipping. Presence at 95.7 MHz was
  100% and OBW was 197.75–200.20 kHz. The real panel capture shows the waterfall aligned with the spectrum
  and the table and card populated.

### 10 s waterfall follow-up requested by the user

- [x] Shorten the visible history to 100 PSD windows (~10 s), label 0/5/10 s, and keep the 100 ms refresh,
  fixed color scale and frequency alignment unchanged.
- `uv run python tools/verify_single_spectrum.py --screenshot runs/verify-waterfall-10s-DPIw6s/panel.png` passed:
  the last row was empty at 99 windows and filled at 100; all 100 rows were filled during the 12 s synthetic
  scenario. Rolling history, frequency alignment, station table, deviation card and 2% startup volume also
  passed. No HackRF or audio playback. The updated Python display module loads at the next start.

# FM full measurement margin trial

## Module architecture

`fm_psd` detects channels with CFAR and separately gates OBW by both presence and margin. `fm_records` gates
deviation using the joined PSD margin and the validity of the demod windows. Both minimum margins are currently
hard-coded to 20 dB. This trial is independent of the pending phase-2 and panel redesign.

## 2026-12-04 22:37 — Compare measurement margins of 20 and 10 dB

Plan revision: 1
Implementation authorization: approved for revision 1 (2026-12-04)
Status: Closed. The optional 10 dB diagnostic override is verified, with 20 dB kept as the default.

### Goal and scope

Check whether 10 dB delivers useful extra OBW and deviation measurements rather than just fewer nulls. Keep
20 dB as the default for the trial and select 10 dB explicitly. Keep CFAR, presence, the OBW minimum 50% presence,
the demod validity flags, gains and audio processing unchanged. Do not interpret this trial as regulatory validation.

### Architectural impact

Add a shared `--measurement-min-margin-db` setting to the Qt and headless launchers and pass it to the two
measurement gates. Persist the effective margin in the run output so a 10 dB result is distinguishable from a
20 dB result. Consolidate the parameter semantics without changing the detector or the measurement estimators.

### Plan and checklist

- [x] Check both launchers and the default against the existing synthetic verifiers. Add fixtures below 10,
  at 10, between 10 and 20, and at 20 dB with known OBW/deviation references. Compare the available estimates
  and their error against truth. The same input must produce identical detection, presence and margin at both
  settings, and invalid demod windows must still be rejected.
- [x] Run the 60 s full Qt pipeline with `--real --amp 14 --lna 16 --vga 14 --freq 95.7` and the 10 dB flag.
  Keep the selected frequency fixed to compare its blocks. Report presence, margins, newly available OBW and
  deviation, variation across blocks and console `O`/`aU` markers. Compare with the previous 20 dB run, noting that
  sequential live runs are not identical RF input. Keep both thresholds identifiable in the results.
- [x] Report whether the lower gate improved coverage and whether synthetic error or live variation argue
  against changing the default. Include exact commands/results. Rollback is limited to the margin parameter,
  its output metadata, and its tests/docs. No changes to phase-2 rules or the panel redesign.

### Evidence and outstanding work

The 20 dB baseline `flows/fm-full/runs/phase1-real-qt-957-d94nNR/records.ndjson` has 89 rows and 0 valid OBW
results. In a read-only what-if, 30 channel-blocks already meet the 50% presence condition and would pass the
10 dB OBW gate: six each at 95.7, 99.7, 101.2, 103.7 and 105.7 MHz. All seven demodulated channel-blocks
that reported `low_margin` would clear that gate, but the logs cannot prove how many valid demod windows
remain or recover discarded measurements from the baseline logs.

### Trial results (2026-12-04)

- `uv run python tools/build.py` built all four hier blocks and four top graphs. `uv run python tools/verify_full.py
  --skip-build` passed all five default-margin scenarios in `runs/verify_full/run-ww0z3s80/`.
- `uv run python tools/verify_measurement_margin.py` passed both gate boundaries, a known two-line OBW reference,
  deviation aggregation and invalid windows. The two 1.25 s synthetic runs had identical detection, power, margin
  and threshold. At 101.7 MHz (14.60 dB margin), the 10 dB gate returned 229.49 kHz OBW and a 67.25 kHz
  deviation P99 for a 50 kHz fixture. This shows greater coverage, not accuracy for that weak fixture.
- `uv run --no-sync python -u generated/fm_full.py --real --seconds 60 --freq 95.7 --amp 14 --lna 16 --vga 14
  --measurement-min-margin-db 10 --work runs/phase1-real-qt-957-margin10-dO7e4i` processed 60.00 s in 60.96 s
  wall time with 600 PSD windows, six complete blocks, no visible `O`, one `aU` and 0% clipping. The run had
  30 OBW values across five frequencies and six deviation values at 95.7 MHz, up from none in the prior 20 dB run.
  At 95.7 MHz, presence was 100%, margin 17.81–18.25 dB, OBW 183.11–190.43 kHz and deviation P99 79.50–82.87 kHz.
  Sequential live runs do not establish accuracy or the transmitter's true deviation.
- Keep 20 dB as the default and 10 dB as an explicit diagnostic option. Do not use the newly surfaced low-margin
  deviation readings alone to raise a threshold or compliance alert.

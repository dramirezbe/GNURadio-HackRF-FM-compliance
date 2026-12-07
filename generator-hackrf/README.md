# generator-hackrf

Reference synthetic FM dataset generator with HackRF-like impairments. It is shared material, not a flow: no
flow imports it.

| File | Content |
|---|---|
| [`DatasetFM_Generator.ipynb`](DatasetFM_Generator.ipynb) | Notebook that writes N random captures (8 MS/s, 524 288 samples, centre 98 MHz) as `.npy` IQ plus JSON metadata. |
| [`DatasetFM_Generator.pdf`](DatasetFM_Generator.pdf) | Conceptual description of the notebook's processing chain. |

Processing chain: 2 to 4 FM stations on a 200 kHz raster (multi-tone audio plus filtered noise, deviation
55 to 75 kHz) → AWGN at a random SNR (8 to 30 dB) → widely linear IQ imbalance (gain ±0.9 dB, phase ±6°) →
DC offset (0.02 to 0.12) → ADC drive (0.35 to 1.35) → ADC utilisation measurement → 8-bit quantisation with
clipping. The metadata records every parameter and the SNR and SINDR at each stage.

Run it with the repository environment from this folder; it needs numpy, scipy and matplotlib (system
packages). Its output `dataset_fm_hackrf_<N>/` is ignored by git.

## Use in fm-full

`flows/fm-full` `--synth` takes only the IQ imbalance from this notebook, as the optional
`--synth-iq-gain DB` and `--synth-iq-phase DEG` (default 0), with the same model and the same position in
the chain. Its stations, levels, deviation, floor, ripple and DC stay fixed, because they are the known truth
for the checks. See [contracts section 2](../flows/fm-full/docs/contracts.md).

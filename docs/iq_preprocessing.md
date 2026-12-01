# DC and I/Q image preprocessing

[Pipeline overview](../README.md) · [Acquisition connections](01_wideband_acquisition.md#connections) · [Continuous operation](continuous_operation.md)

Both Soapy HackRF IQ and SigMF replay pass through the same preprocessor **before the channel is translated to baseband**. The **Wideband** tab compares raw and corrected IQ using the same FFT. Batch mode preserves `wide.c64` and applies correction at the start of stage 02. The original SigMF files are unchanged.

## Blocks and decisions

| Problem | GNU Radio blocks | Behavior |
|---|---|---|
| DC spike at the tuned RF center, 98 MHz in database capture 01 | **Remove DC Spike** (`blocks.correctiq`) and **Selector** | Estimates and subtracts complex DC. Enabled by default. Use `--no-dc` for bypass. |
| Unequal I and Q gain or phase creates a conjugate image | **Conjugate**, two **Multiply Const** paths, and **Add** | Subtracts the estimated conjugate component using a supplied complex coefficient. A zero coefficient leaves I/Q balance unchanged. A DC filter alone cannot remove the image. |
| A receiver artifact looks like an RF signal | **QT GUI Frequency Sink** with two traces | Compares the DC spike and image before and after correction. Symmetric signals alone do not prove an image is present. |
| A real signal overlaps the DC region | Offset tuning followed by **Frequency Xlating FIR Filter** | For hardware, choose an RF center away from the desired station. Replay cannot change the recorded LO or recover clipped samples. |

Other GNU Radio options include **DC Blocker** for a configurable notch and delay, **Remove DC Spike AutoSync** for a learned offset that can be reset, and **IQ Correction Manual Offset** for DC offsets (not I/Q balance). The external **IQ Bal Optimize → IQ Bal Fix** path can estimate balance. It is not enabled on the database because a real transmission at the mirror frequency can bias that estimate. The implemented correction uses only core blocks. [HackRF DC spike guidance](https://hackrf.readthedocs.io/en/stable/troubleshooting.html#there-is-a-big-spike-in-the-center-of-the-received-spectrum) · [DC Blocker](https://wiki.gnuradio.org/index.php/DC_Blocker) · [Remove DC Spike AutoSync](https://wiki.gnuradio.org/index.php/Remove_DC_Spike_AutoSync) · [Osmocom gr-iqbal](https://github.com/osmocom/gr-iqbal)

## Equations

The installed DC block behaved as a first-order IIR estimator in a step test. The measured coefficient was approximately `α = 1e-5` in GNU Radio 3.10.12.0.

```text
m[n] = (1 - α) · m[n-1] + α · r[n]
z[n] = r[n] - m[n]
fc_notch ≈ α · Fs / (2π)
```

The approximate cutoff is 31.8 Hz at 20 MS/s and 12.7 Hz at 8 MS/s. Content very close to DC is affected. The display is relative, not calibrated RF power.

After removing DC, model the measured IQ as `z = a·x + b·conj(x)`. An isolated reference tone provides complex amplitudes `A_plus` for the desired tone and `A_minus` for its mirror.

```text
κ = b / conj(a) = A_minus / conj(A_plus)
y = (z - κ · conj(z)) / (1 - abs(κ)²)
```

This suppresses the conjugate component while retaining the direct gain `a`. It does not recover a saturated ADC or calibrate the frequency response. A single coefficient only approximates mismatch that is reasonably stable across frequency, gain, and temperature.

## Try the before/after display

```bash
./tools/live.py --source synthetic --stage 1 --demo-iq-image
./tools/live.py --source dataset --capture 01 --stage 1
```

In the synthetic display, inspect DC at 98 MHz and the image at approximately 97.5 MHz, the mirror of the 98.5 MHz signal. In database replay, DC correction runs without applying an unmeasured I/Q balance coefficient. [Capture 01 metadata](https://github.com/dramirezbe/DataBase-IQ-FM-88MHz-108MHz/blob/main/01_98MHz_20Ms_L16dB_G16dB_NoAmp.sigmf-meta)

To estimate a coefficient, use a **calibration capture with a known isolated tone and no competing signal at its mirror**. The estimator takes absolute RF frequency and reports the coefficient, image level, and fit residual.

```bash
./tools/estimate_iq.py --meta /path/to/reference.sigmf-meta --tone-hz 98150000
```

Set `KAPPA` to the returned coefficient before using it on a matching receiver configuration.

```bash
/usr/bin/python3 fm_pipeline.py --database --capture 01 --iq-image="$KAPPA" --work runs/db01-corrected
/usr/bin/python3 fm_pipeline.py --real --center 98000000 --station 98500000 --iq-image="$KAPPA" --work runs/rx-iq
```

Do not treat an arbitrary broadcast capture as a calibration tone. Check the receiver, frequency, bandwidth, and gain settings before reusing a coefficient. The continuous report records the effective setting. Batch mode records it in `preprocess.json`.

## Verify

```bash
/usr/bin/python3 tools/verify_preprocess.py
```

With a controlled `ci8` tone at 20 MS/s and a known coefficient, the tested preprocessor reduced the DC component by 88.9 dB and improved the image-to-signal ratio by 52.2 dB. The reference tone changed by less than 0.05 dB. These are fixture results, not measured performance on the public recording or physical hardware.

#!/usr/bin/env python3
"""Estimate the I/Q image coefficient from a SigMF with an isolated reference tone."""
import argparse
import json
from pathlib import Path

import numpy as np

from run_pipeline import lab


def estimate(meta, tone_hz, start=0.0, span=0.10):
    data = meta.with_suffix(".sigmf-data")
    fs, fc = lab.capture_metadata(meta, data)
    if not np.isfinite(start) or not np.isfinite(span) or start < 0 or span < 0.04:
        raise ValueError("At least 40 ms are required, starting at a nonnegative time.")
    count, begin = round(0.02*fs), round(start*fs)
    windows = int(span*fs)//count
    if begin + windows*count > data.stat().st_size//2:
        raise ValueError("The requested window is outside the recording.")
    delta = tone_hz-fc
    if not 1000 <= abs(delta) < fs/2-1000:
        raise ValueError("Use a known tone away from DC and the Nyquist edges.")
    # Center each slice and project onto both exact frequencies with a Hann window.
    window = np.hanning(count)
    down = window*np.exp(-2j*np.pi*delta*np.arange(count)/fs)/window.sum()
    main, mirror = [], []
    raw = np.memmap(data, dtype=np.int8, mode="r").reshape(-1, 2)
    for i in range(windows):
        pos = begin+i*count
        v = raw[pos:pos+count].astype(np.float64)/128
        u = (v[:, 0]-v[:, 0].mean())+1j*(v[:, 1]-v[:, 1].mean())
        main.append(u @ down)
        mirror.append(u @ down.conj())
    pos, neg = np.asarray(main), np.asarray(mirror)
    main_energy = np.sum(np.abs(pos)**2)
    if main_energy <= windows*1e-12:
        raise ValueError("Insufficient energy at the specified reference tone.")
    coeff = lab.iq_coeff(np.sum(neg*pos)/main_energy)
    residual = np.sqrt(np.sum(np.abs(neg-coeff*pos.conj())**2) /
                       max(np.sum(np.abs(neg)**2), 1e-30))
    return dict(coefficient=str(complex(coeff)), iq_image_real=float(coeff.real),
                iq_image_imag=float(coeff.imag), input_db_image_relative=20*np.log10(max(abs(coeff), 1e-15)),
                relative_fit_residual=float(residual), windows=windows, sample_rate=fs,
                center_hz=fc, tone_hz=tone_hz,
                assumption="isolated known reference tone with unoccupied mirror frequency")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--meta", type=Path, required=True)
    parser.add_argument("--tone-hz", type=int, required=True, help="Absolute RF frequency of the known reference tone.")
    parser.add_argument("--start-s", type=float, default=0.0)
    parser.add_argument("--seconds", type=float, default=0.10)
    args = parser.parse_args()
    try:
        if args.meta.suffix != ".sigmf-meta":
            raise ValueError("--meta requires a .sigmf-meta file.")
        print(json.dumps(estimate(args.meta, args.tone_hz, args.start_s, args.seconds), indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()

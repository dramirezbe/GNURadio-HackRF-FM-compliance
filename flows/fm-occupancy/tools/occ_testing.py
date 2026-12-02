"""Test-only helpers for occ_lib (not part of the library).

psd_from_iq: bin powers with the contract normalisation (Blackman, frame mean).
synth_iq: complex IQ with tones of known dBFS level and white noise of known power.
"""
import math

import numpy as np


def psd_from_iq(x, fft_size, remove_dc=False):
    """P[k] = mean over frames of |FFT(w x)[k]|^2 / (N * sum w^2), FFT-shifted.

    Non-overlapping frames of fft_size samples; the sum of all bins equals the
    (window-weighted) mean power of the input.
    """
    x = np.asarray(x, dtype=complex)
    if remove_dc:
        x = x - x.mean()
    n = int(fft_size)
    frames = x.size // n
    if frames < 1:
        raise ValueError("need at least one frame")
    w = np.blackman(n)
    seg = x[: frames * n].reshape(frames, n) * w
    spec = np.fft.fft(seg, axis=1)
    p = np.mean(np.abs(spec) ** 2, axis=0) / (n * np.sum(w ** 2))
    return np.fft.fftshift(p)


def bandlimited_noise(n, sample_rate, centre_offset_hz, width_hz, power, seed=0):
    """Complex Gaussian noise limited to a band, scaled to mean power `power`.

    The band is centred at centre_offset_hz (relative to the tuned centre), has
    width_hz, and excludes 0 Hz, so the result has zero mean.
    """
    rng = np.random.default_rng(seed)
    w = rng.standard_normal(n) + 1j * rng.standard_normal(n)
    f = np.fft.fftfreq(n, 1.0 / sample_rate)
    keep = np.abs(f - centre_offset_hz) <= width_hz / 2.0
    s = np.fft.ifft(np.fft.fft(w) * keep)
    s *= math.sqrt(power / np.mean(np.abs(s) ** 2))
    return s


def synth_iq(n, sample_rate, tones=(), noise_power=0.0, seed=0, dc=0j, gates=None):
    """Synthetic baseband IQ of n samples.

    tones: list of (offset_hz, level_dbfs); offset is relative to the tuned centre.
           A complex tone of amplitude A has power A^2, so level = 20*log10(A).
    gates: optional list of (first_sample, end_sample) per tone; outside: zero.
    noise_power: total complex white Gaussian noise power (E|n|^2).
    dc: constant offset added to all samples.
    Deterministic for a given seed.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(n) / float(sample_rate)
    x = np.zeros(n, dtype=complex)
    for i, (f_off, level) in enumerate(tones):
        phase = rng.uniform(0.0, 2.0 * math.pi)
        amp = 10.0 ** (level / 20.0)
        s = amp * np.exp(1j * (2.0 * math.pi * f_off * t + phase))
        if gates is not None:
            a, b = gates[i]
            mask = np.zeros(n)
            mask[a:b] = 1.0
            s = s * mask
        x += s
    if noise_power > 0:
        x += math.sqrt(noise_power / 2.0) * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    return x + dc

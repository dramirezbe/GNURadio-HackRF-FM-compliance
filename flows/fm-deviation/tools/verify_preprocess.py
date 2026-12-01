#!/usr/bin/env python3
"""Measure the DC notch and the I/Q image rejection on a known complex tone."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import yaml

from build_grc import Graph, ROOT, preprocess, preprocess_variables
from estimate_iq import estimate
from run_pipeline import lab


def db(x):
    return 20*np.log10(max(abs(x), 1e-15))


class PreprocessTests(unittest.TestCase):
    def test_native_gnu_radio_and_bypass(self):
        with tempfile.TemporaryDirectory(prefix="fm-preprocess-") as out:
            root = Path(out)
            graph = Graph("test_iq", "Test I/Q", "Controlled native preprocessing")
            graph.var("cfg", "fm_lab.config()", 16)
            preprocess_variables(graph)
            inp = graph.source("raw", "raw.sigmf-data", "byte", 16, 245)
            convert = graph.add("blocks_interleaved_char_to_complex", "iq_signed",
                                280, 245, scale_factor="128.0")
            graph.link(inp, convert)
            corrected = preprocess(graph, convert, 515, 245)
            graph.link(corrected, graph.sink("out_file", "filtered.c64", "complex", 1740, 245))
            (root/"test_iq.grc").write_text(yaml.safe_dump(graph.doc))
            fs, f, k = 20_000_000, 531_150, lab.DEMO_IMAGE
            tone = np.exp(2j*np.pi*f*np.arange(fs//10)/fs).astype(np.complex64)
            v = 0.4*(tone+k*tone.conj())+0.09375+0.046875j
            iq = np.rint(128*np.column_stack((v.real, v.imag))).astype(np.int8)
            iq.tofile(root/"raw.sigmf-data")
            raw = ((iq[:, 0].astype(np.float32)+1j*iq[:, 1])/128).astype("<c8")
            env = dict(os.environ, PYTHONPATH=str(ROOT), FM_LAB_RUN=str(root))
            subprocess.run(["grcc", "-o", out, root/"test_iq.grc"],
                           check=True, cwd=ROOT, env=env)

            def run(remove_dc, k):
                cfg = dict(lab.DEFAULT, sample_rate=fs, remove_dc=remove_dc,
                           iq_image_real=k.real, iq_image_imag=k.imag)
                lab.dump(root/"run.json", cfg)
                subprocess.run([sys.executable, root/"test_iq.py"], env=env, cwd=ROOT, check=True)
                return np.fromfile(root/"filtered.c64", dtype="<c8")

            plain = run(False, 0j)
            np.testing.assert_array_equal(plain, raw)
            dc_only = run(True, 0j)[-400_000:]
            balanced = run(True, k)[-400_000:]
            original, carrier = raw[-400_000:], tone[-400_000:]

            def main(x):
                return np.mean(x*carrier.conj())

            def image(x):
                return db(np.mean(x*carrier)/main(x))

            dc_reduction = db(original.mean())-db(dc_only.mean())
            image_reduction = image(original)-image(balanced)
            print(f"DC rejection: {dc_reduction:.1f} dB, "
                  f"image rejection improvement: {image_reduction:.1f} dB", flush=True)
            self.assertGreater(dc_reduction, 45)
            self.assertGreater(image_reduction, 30)
            self.assertLess(abs(db(main(balanced))-db(main(original))), 0.05)
            self.assertAlmostEqual(image(dc_only), image(original), delta=0.05)

    def test_estimator_sigmf_ci8(self):
        with tempfile.TemporaryDirectory(prefix="fm-tone-") as out:
            path = Path(out)
            fs, fc, f, k = 2_000_000, 98_000_000, 150_000, lab.DEMO_IMAGE
            carrier = 0.54*np.exp(2j*np.pi*f*np.arange(fs//8)/fs+0.5j)
            z = carrier+k*carrier.conj()+0.09+0.05j
            arr = np.rint(np.column_stack((z.real, z.imag))*128).astype(np.int8)
            arr.tofile(path/"tone.sigmf-data")
            meta = path/"tone.sigmf-meta"
            lab.dump(meta, lab.sigmf_meta("ci8", fs, fc, "Controlled calibration tone"))
            result = estimate(meta, fc+f)
            self.assertLess(abs(complex(result["coefficient"])-k), 0.006)
            self.assertLess(result["relative_fit_residual"], 0.01)


if __name__ == "__main__":
    unittest.main(verbosity=2)

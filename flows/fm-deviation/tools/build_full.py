#!/usr/bin/env python3
"""Generate the final pair and optionally a ZIP with all other GRC compilations."""
import argparse
import ast
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import zipfile

from build_live_grc import create, ROOT
from run_pipeline import lab

NAME = "fm_pipeline_full"
FINAL = ROOT/"fm_pipeline.py"
GRAPH = ROOT/"grc"/f"{NAME}.grc"
SUPPORT_MODULE = f"{NAME}_full_support"

HEADER = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Complete GNU Radio FM pipeline in one executable Python file.

    /usr/bin/python3 fm_pipeline.py --synth
    /usr/bin/python3 fm_pipeline.py --database --capture 01
    /usr/bin/python3 fm_pipeline.py --real --center 98000000 --station 98500000

The flowgraph runs from IQ input through DC and I/Q conditioning, DDC and
tracking, FM/MPX, windowed measures, simulated alerts, and SigMF evidence.
Close the window to stop. Use --edit to open the editable graph with the
same input profile.

tools/build_full.py generates this program and fm_pipeline_full.grc.
The support sections are included as readable source. To run this file
you need GNU Radio, NumPy, and Qt, but not grcc or other project Python
files. Soapy HackRF is used only in hardware receive mode.
"""

from pathlib import Path as _Path
import sys as _sys
import types as _types

def _support_file():
    path = _Path(globals().get("__file__", _Path.cwd() / "fm_pipeline.py")).resolve()
    if path.name == "fm_pipeline_full_full_support.py" and path.parent.name == "grc":
        return path.parent.parent / "fm_pipeline.py"
    return path


def _install_module(name, source):
    """Keep the bundled code in the same namespaces as the flowgraph."""
    module = _types.ModuleType(name)
    module.__file__ = str(_support_file())
    _sys.modules[name] = module
    exec(compile(source, f"{module.__file__}::{name}", "exec"), module.__dict__)
    return module

'''


def source_for(path, omit=()):
    code = path.read_text()
    if not omit:
        return code
    lines = code.splitlines(keepends=True)
    for node in reversed(ast.parse(code).body):
        if getattr(node, "name", None) in omit:
            del lines[node.lineno-1:node.end_lineno]
    return "".join(lines)


def embedded(name, code, assignment=""):
    marker = "'''"
    if marker in code:
        raise ValueError(f"Delimiter collision in {name}")
    return f'{assignment}_install_module("{name}", r{marker}{code}{marker})\n'


def support_code():
    lab = source_for(ROOT/"fm_lab.py", {"rows", "line", "archive", "acquisition_summary"})
    lab = lab.replace("from collections import Counter\n", "").replace("import shutil\n", "")
    live = source_for(ROOT/"fm_live.py").replace("import fm_lab as lab", "import _fm_full_lab as lab")
    unified = source_for(ROOT/"fm_unified.py").replace(
        "import fm_lab as lab", "import _fm_full_lab as lab").replace("import fm_live as live",
                                                                  "import _fm_full_live as live")
    return (HEADER+"\n# 1. IQ contract, synthetic generator, and measurement equations.\n"
            +embedded("_fm_full_lab", lab, "lab = ")
            +"\n# 2. Tracking, windowing, rules, and continuous archiving.\n"
            +embedded("_fm_full_live", live, "live = ")
            +"\n# 3. Input selection, command line, and the shared GRC profile.\n"
            +embedded("_fm_full_unified", unified, "unified = "))


def compile_grc(out, paths, *, standalone=False):
    env = dict(os.environ)
    if standalone:
        env.pop("PYTHONPATH", None)
    else:
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(ROOT), env.get("PYTHONPATH"))))
    # A build must not pick up a user's previously chosen receiver/profile.
    env.pop("FM_FULL_MODE", None)
    env["FM_LAB_RUN"] = str(out/"unconfigured")
    subprocess.run(["grcc", "-o", str(out), *(str(p) for p in paths)], cwd=out,
                   env=env, check=True)


def build_final():
    support = support_code()
    create(6, unified=True, embedded_support=support, signature_window=lab.WINDOW)
    with tempfile.TemporaryDirectory(prefix="fm-full-") as temp:
        folder = Path(temp)
        compile_grc(folder, [GRAPH], standalone=True)
        native = (folder/f"{NAME}.py").read_text()
        body, launch = native.rsplit("if __name__ == '__main__':", 1)
        if launch.strip() != "main()":
            raise ValueError("The GNU Radio entry-point template changed.")
        comments = {
            "self.selected_source =": "# Acquire exactly one source at its nominal sample rate.",
            "self.remove_dc_spike =": "# Remove DC before translating the selected station to baseband.",
            "self.weight_image =": "# Subtract the I/Q image with the conjugate branch.",
            "self.tune_to_channel =": "# First DDC and decimation to the intermediate rate.",
            "self.channel_select =": "# Channel filter and final 400 kS/s output.",
            "self.fm_to_mpx =": "# Scale the FM discriminator to instantaneous deviation in Hz.",
            "self.measure_live =": "# Compute measurands on 8,000-sample windows aligned with channel IQ.",
            "self.evaluate_live =": "# Persistence, hysteresis, and simulated alerts.",
            "self.archive_live =": "# Continuous reporting with bounded SigMF evidence per session.",
        }
        commented = []
        for row in body.splitlines(keepends=True):
            comment = next((desc for pattern, desc in comments.items()
                            if row.lstrip().startswith(pattern)), None)
            if comment:
                commented.append(row[:len(row)-len(row.lstrip())]+comment+"\n")
            commented.append(row)
        # Indent the calls, not the source text inside the raw strings.
        wrappers = "".join("    "+embedded(path.stem, path.read_text())
                           for path in sorted(folder.glob(f"{NAME}_*.py"))
                           if path.stem != SUPPORT_MODULE)
        native_section = "".join(commented)+"\nunified.cli(main)\n"
        assembled = (support+"\n\nif __name__ == '__main__':\n"
                     "    # 4. Embedded Python wrappers and the flowgraph generated by grcc.\n"
                     f"    _sys.modules[{SUPPORT_MODULE!r}] = _sys.modules[__name__]\n"+wrappers+
                     textwrap.indent(native_section, "    "))
        # Verify that the standalone artifact can be parsed before writing it.
        compile(assembled, str(FINAL), "exec")
        FINAL.write_text(assembled)
        FINAL.chmod(0o755)


PACKAGE_README = """FM pipeline / GNU Radio 3.10.12.0 builds

Recommended single-file entry point:
  /usr/bin/python3 fm_pipeline.py --synth
  /usr/bin/python3 fm_pipeline.py --database --meta /path/to/capture.sigmf-meta
  /usr/bin/python3 fm_pipeline.py --real

fm_pipeline_full.grc opens directly in GNU Radio Companion. To open it
from the Python launcher, keep it next to fm_pipeline.py and choose a
source mode with --edit.

batch/ contains the seven batch builds. live/ contains the seven
independent continuous builds. generated_final/ contains the direct
grcc output for the unified graph. fm_pipeline.py bundles its support
code and compiled graph in one executable.

The intermediate scripts use fm_lab.py, fm_blocks.py, and fm_live.py.
Set PYTHONPATH="$PWD" from the extracted root and set FM_LAB_RUN to the
absolute path of a prepared run profile. The ZIP contains no recordings.
"""


def build_zip():
    dist = ROOT/"dist"
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fm-all-grc-") as temp:
        folder = Path(temp)
        for subdir, sources in (
                ("batch", sorted(p for p in (ROOT/"grc").glob("*.grc") if p != GRAPH)),
                ("live", sorted((ROOT/"grc/live").glob("*.grc"))),
                ("generated_final", [GRAPH])):
            target = folder/subdir
            target.mkdir()
            compile_grc(target, sources, standalone=subdir == "generated_final")
        for path in (FINAL, GRAPH, ROOT/"fm_lab.py", ROOT/"fm_blocks.py", ROOT/"fm_live.py"):
            shutil.copy2(path, folder/path.name)
        (folder/"README.txt").write_text(PACKAGE_README)
        output = dist/"compiled-python.zip"
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as package:
            for path in sorted(folder.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts:
                    package.write(path, path.relative_to(folder))
        print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="Compile all other flowgraphs and write the ZIP.")
    args = parser.parse_args()
    build_final()
    if args.all:
        build_zip()

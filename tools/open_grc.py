#!/usr/bin/env python3
"""Open GNU Radio Companion with F6 output in its console, without xterm."""
import argparse
import os
from pathlib import Path
import sys

TOOL = Path(__file__).resolve()
ROOT = TOOL.parents[1]


def main():
    # GRC's No GUI generator calls the configured terminal as: executable -e command.
    if sys.argv[1:2] == ["-e"]:
        cmd = sys.argv[2:]
        if not cmd:
            sys.exit("GRC did not provide an execution command.")
        if len(cmd) == 3 and cmd[1] == "-u":
            program = Path(cmd[2]).resolve()
            if program.parent == ROOT/"grc" and program.with_suffix(".grc").is_file():
                work = os.environ.get("FM_LAB_RUN", str(ROOT/"runs/grc-demo"))
                os.execv(sys.executable, [sys.executable, str(TOOL.with_name("run_pipeline.py")),
                                         "--work", work, "generated", str(program)])
        os.execvp(cmd[0], cmd)

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=ROOT/"runs/grc-demo",
                        help="Run directory. F6 prepares the synthetic example if it is empty.")
    parser.add_argument("graphs", metavar="GRC", nargs="*", type=Path,
                        help="Diagrams to open. Defaults to the SigMF acquisition graph.")
    args = parser.parse_args()
    graphs = args.graphs or [ROOT/"grc/fm01_acquire_sigmf.grc"]
    for graph in graphs:
        if not graph.is_file():
            parser.error(f"Diagram does not exist: {graph}")
    env = dict(os.environ, GR_CONF_GRC_XTERM_EXECUTABLE=str(TOOL),
               FM_LAB_RUN=str(args.work.resolve()),
               PYTHONPATH=os.pathsep.join(p for p in (str(ROOT), os.environ.get("PYTHONPATH")) if p))
    try:
        os.execvpe("gnuradio-companion",
                   ["gnuradio-companion", *(str(p.resolve()) for p in graphs)], env)
    except OSError as exc:
        parser.exit(1, f"Could not open GNU Radio Companion: {exc}\n")


if __name__ == "__main__":
    main()

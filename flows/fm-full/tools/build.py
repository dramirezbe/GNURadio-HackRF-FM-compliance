#!/usr/bin/env python3
"""Compile the fm-full GRC graphs in two steps (standard library only).

Step 1: every hier block `grc/blocks/*.grc` goes to `generated/` with `grcc`, which writes
`<name>.py` and `<name>.block.yml`.
Step 2: every top graph `grc/*.grc` is compiled to `generated/<name>.py`, with
`GRC_BLOCKS_PATH` pointing at `generated/` so that the hier blocks are found.

Usage (from flows/fm-full/):
    uv run python tools/build.py [--clean] [--only NAME] [--root PATH]

--clean      remove generated/ first
--only NAME  compile only the top graph NAME (file stem or NAME.grc); blocks are always built
--root PATH  flow folder that holds grc/ and generated/ (default: the parent of tools/)

Exit status: 0 when every step succeeds (also when there are no graphs), 1 on a failed compile or a
missing output, 2 on a usage error or when grcc is not installed.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def run_grcc(grcc, args, env, label):
    """Run grcc; on failure print its output. Return True when it succeeded and wrote its outputs."""
    cmd = [grcc] + args
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        print("FAIL  %s" % label, file=sys.stderr)
        print("$ " + " ".join(cmd), file=sys.stderr)
        if proc.stdout:
            print(proc.stdout, file=sys.stderr, end="" if proc.stdout.endswith("\n") else "\n")
        if proc.stderr:
            print(proc.stderr, file=sys.stderr, end="" if proc.stderr.endswith("\n") else "\n")
        return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compile the fm-full GRC blocks and graphs.")
    parser.add_argument("--clean", action="store_true", help="remove generated/ before building")
    parser.add_argument("--only", metavar="NAME", help="compile only this top graph")
    parser.add_argument("--root", metavar="PATH", default=None,
                        help="flow folder with grc/ and generated/ (default: parent of tools/)")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    grc_dir = root / "grc"
    blocks_dir = grc_dir / "blocks"
    gen_dir = root / "generated"

    grcc = shutil.which("grcc")
    if grcc is None:
        print("error: grcc not found on PATH (GNU Radio Companion tools are a system package)", file=sys.stderr)
        return 2

    if args.clean and gen_dir.exists():
        shutil.rmtree(gen_dir)

    blocks = sorted(blocks_dir.glob("*.grc")) if blocks_dir.is_dir() else []
    graphs = sorted(grc_dir.glob("*.grc")) if grc_dir.is_dir() else []
    if args.only:
        wanted = args.only[:-4] if args.only.endswith(".grc") else args.only
        graphs = [g for g in graphs if g.stem == wanted]
        if not graphs:
            print("error: no top graph named %s in %s" % (args.only, grc_dir), file=sys.stderr)
            return 2

    if not blocks and not graphs:
        print("no graphs: nothing in %s or %s" % (grc_dir, blocks_dir))
        return 0

    gen_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["GRC_BLOCKS_PATH"] = str(gen_dir)
    failures = 0

    # Step 1: hier blocks.
    if blocks:
        ok = run_grcc(grcc, ["-o", str(gen_dir)] + [str(b) for b in blocks], env, "hier blocks")
        for b in blocks:
            outs = [gen_dir / (b.stem + ".py"), gen_dir / (b.stem + ".block.yml")]
            if ok and not all(o.exists() for o in outs):
                print("FAIL  block %s: grcc did not write %s" % (b.name, " and ".join(o.name for o in outs)),
                      file=sys.stderr)
                ok = False
            print("%s  block  %s" % ("ok  " if ok else "FAIL", b.name))
        if not ok:
            failures += 1
            print("error: hier blocks failed; top graphs not built", file=sys.stderr)
            return 1

    # Step 2: top graphs, each separately so that one failure does not hide the others.
    for g in graphs:
        out = gen_dir / (g.stem + ".py")
        ok = run_grcc(grcc, ["-o", str(gen_dir), str(g)], env, "graph %s" % g.name)
        if ok and not out.exists():
            print("FAIL  graph %s: grcc did not write %s" % (g.name, out.name), file=sys.stderr)
            ok = False
        print("%s  graph  %s -> %s" % ("ok  " if ok else "FAIL", g.name,
                                        out.relative_to(root) if ok else "-"))
        if not ok:
            failures += 1

    if failures:
        print("error: %d step(s) failed" % failures, file=sys.stderr)
        return 1
    print("built %d block(s) and %d graph(s) into %s" % (len(blocks), len(graphs), gen_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())

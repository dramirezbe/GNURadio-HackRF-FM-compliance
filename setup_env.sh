#!/usr/bin/env bash
# Creates (or repairs) .venv: the system Python that has GNU Radio, with --system-site-packages,
# then checks every module and tool the flows need.
#
#   ./setup_env.sh                 # uses /usr/bin/python3
#   PYTHON=/path/to/python3 ./setup_env.sh
#
# Afterwards run the flows with `uv run python ...` (or .venv/bin/python).
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-/usr/bin/python3}"

if ! "$PY" -c "import gnuradio" 2>/dev/null; then
    echo "error: $PY cannot import gnuradio." >&2
    echo "Install GNU Radio for the system Python (Arch: gnuradio gnuradio-companion; Debian/Ubuntu: gnuradio)," >&2
    echo "or set PYTHON to the interpreter that has it." >&2
    exit 1
fi

if [ -f .venv/pyvenv.cfg ] && ! grep -q "^include-system-site-packages = true" .venv/pyvenv.cfg; then
    echo "Existing .venv has no access to the system packages (probably created by 'uv run' or 'uv sync'); recreating it."
    rm -rf .venv
fi

if [ ! -d .venv ]; then
    if command -v uv >/dev/null 2>&1; then
        uv venv --system-site-packages --python "$PY" .venv
    else
        echo "uv not found; using python -m venv."
        "$PY" -m venv --system-site-packages .venv
    fi
fi

echo "Checking Python modules in .venv:"
.venv/bin/python - <<'EOF'
import importlib
import sys

required = ["gnuradio", "gnuradio.blocks", "gnuradio.fft", "gnuradio.soapy", "pmt", "numpy", "scipy", "yaml",
            "PyQt5.Qt", "PyQt5.sip", "gnuradio.qtgui"]
missing = []
for name in required:
    try:
        importlib.import_module(name)
    except Exception as exc:  # report every missing module, not only the first
        missing.append(f"{name} ({exc.__class__.__name__}: {exc})")
from gnuradio import gr
import numpy, scipy
print(f"  python {sys.version.split()[0]} at {sys.executable}")
print(f"  gnuradio {gr.version()}, numpy {numpy.__version__} ({numpy.__file__}), scipy {scipy.__version__}")
if missing:
    print("  missing:", *missing, sep="\n    ")
    sys.exit(1)
print("  all required modules import")
EOF

echo "Checking tools:"
status=0
for tool in grcc; do
    if command -v "$tool" >/dev/null 2>&1; then echo "  $tool: $(command -v "$tool")"; else echo "  $tool: MISSING (required)"; status=1; fi
done
for tool in SoapySDRUtil hackrf_info hackrf_transfer; do
    if command -v "$tool" >/dev/null 2>&1; then echo "  $tool: $(command -v "$tool")"; else echo "  $tool: missing (needed only for the HackRF)"; fi
done
if command -v SoapySDRUtil >/dev/null 2>&1; then
    soapy_info="$(SoapySDRUtil --info 2>&1 || true)"
    if [[ "$soapy_info" == *HackRF* || "$soapy_info" == *hackrf* ]]; then
        echo "  SoapySDR HackRF module: found"
    else
        echo "  SoapySDR has no HackRF module (Arch: soapyhackrf; Debian/Ubuntu: soapysdr-module-hackrf); needed only for --real"
    fi
fi
exit $status

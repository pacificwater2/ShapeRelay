"""Rebuild the independent wrist or the full workcell from local source."""
from pathlib import Path
import argparse
import subprocess
import hashlib
import os
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

def run(python, script):
    print("Building", script, flush=True)
    subprocess.run([python, "-X", "utf8", HERE / script], cwd=HERE, check=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Use user-provided ABB STEP archives")
    args = parser.parse_args()
    model = sys.executable
    cad = os.environ.get("SHAPERELAY_CAD_PY", ROOT / ".cad-env/Scripts/python.exe")
    runtime = os.environ.get("SHAPERELAY_RTX_PY", ROOT / ".venv/Scripts/python.exe")
    if args.full:
        for name, digest in [
            ("3820.zip", "c382fc479b10b468588ba9185237e319bace09999659db84b61e870f3af384b4"),
            ("3821.zip", "c499a71a913db40e4a7b26fd6eb94c774f28fa0a7a163b9615b6fa84436edaad"),
        ]:
            src = HERE / "cad" / name
            if not src.is_file() or hashlib.sha256(src.read_bytes()).hexdigest() != digest:
                raise SystemExit(f"Missing or unexpected {src}. See README.md for required STEP archives.")
    for script in ("wrist_model.py", "wrist_usd.py"):
        run(model, script)
    if args.full:
        run(cad, "cad_import.py")
        for script in ("parts.py", "service_model.py", "assemble.py", "service_usd.py", "bake.py"):
            run(model, script)
        run(runtime, "physics.py")
        run(runtime, "playback.py")

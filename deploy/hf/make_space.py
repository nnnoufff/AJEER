"""Write the folder that is uploaded to the Hugging Face Space (and, optionally, the private assets folder). Member 4.

    python deploy/hf/make_space.py OUT_DIR                     # the Space: code only
    python deploy/hf/make_space.py OUT_DIR --assets ASSETS_DIR \
        --model data/models/damage-seg.pt --index PATH/TO/policy_index   # + the private assets repo folder

Only files tracked by git are copied (so no .env, keys, data or weights), minus tests and docs, from the working tree.
Text files are written with LF line endings (the Space builds on Linux; a CRLF start.sh does not run).
Nothing is uploaded: see deploy/hf/DEPLOY.md for the upload commands.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SERVICES = ("gateway", "vision", "policy", "decision")
SKIP_PARTS = {"tests", "docs", "scripts", "__pycache__"}
SKIP_SUFFIX = {".pt", ".onnx", ".db", ".bat"}
TEXT_SUFFIX = {".py", ".sh", ".txt", ".toml", ".ini", ".json", ".md", ".cfg", ".yml", ".yaml", ""}
SPACE_FILES = {"Dockerfile": "Dockerfile", "start.sh": "start.sh", "fetch_assets.py": "fetch_assets.py",
               "SPACE_README.md": "README.md"}


def _copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix in TEXT_SUFFIX:
        dst.write_bytes(src.read_bytes().replace(b"\r\n", b"\n"))
    else:
        shutil.copy2(src, dst)


def tracked(prefix: str) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z", prefix], cwd=ROOT, capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def make_space(out: Path) -> int:
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty: give a new folder")
    n = 0
    for prefix in ["contracts/", *(f"backend/{s}/" for s in SERVICES)]:
        for rel in tracked(prefix):
            p = Path(rel)
            if SKIP_PARTS & set(p.parts[:-1]) or p.suffix in SKIP_SUFFIX or p.name.startswith(".env"):
                continue
            if (ROOT / p).is_file():
                _copy(ROOT / p, out / p)
                n += 1
    for src, dst in SPACE_FILES.items():
        _copy(HERE / src, out / dst)
    return n + len(SPACE_FILES)


def make_assets(out: Path, model: Path, index: Path) -> None:
    if not model.is_file() or not (index / "chroma").is_dir():
        sys.exit("need --model (damage-seg.pt) and --index (a folder with chroma/)")
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy2(model, out / "damage-seg.pt")
    shutil.copytree(index, out / "policy_index", dirs_exist_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--assets", type=Path)
    ap.add_argument("--model", type=Path, default=ROOT / "data" / "models" / "damage-seg.pt")
    ap.add_argument("--index", type=Path)
    a = ap.parse_args()
    print(f"space: {make_space(a.out)} files in {a.out}")
    if a.assets:
        if a.index is None:
            sys.exit("--assets needs --index")
        make_assets(a.assets, a.model, a.index)
        print(f"assets: {a.assets} (upload to the PRIVATE repo only)")


if __name__ == "__main__":
    main()

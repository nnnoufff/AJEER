"""Download AJEER's private assets into /data at Space start-up. Member 4.

The private Hugging Face repo AJEER_ASSETS_REPO (read with the HF_TOKEN secret) holds:
  damage-seg.pt          the damage model (vision)
  policy_index/...       the built policy index (chroma/, clauses/, terms/)
Neither is ever committed to GitHub. Files already in /data are kept (a Space with persistent storage keeps them,
and an office policy ingested since start-up lives in /data/policy_index).
"""

import os
import shutil
import sys
from pathlib import Path

DATA = Path(os.getenv("DATA_DIR", "/data"))
MODEL = DATA / "models" / "damage-seg.pt"
INDEX = DATA / "policy_index"


def main() -> int:
    repo, token = os.getenv("AJEER_ASSETS_REPO", ""), os.getenv("HF_TOKEN", "")
    if MODEL.is_file() and (INDEX / "chroma").is_dir():
        print("assets: already in /data")
        return 0
    if not repo or not token:
        print("WARNING assets: AJEER_ASSETS_REPO or HF_TOKEN missing: vision has no model, policy has no index",
              file=sys.stderr)
        return 0
    from huggingface_hub import snapshot_download

    got = Path(snapshot_download(repo_id=repo, repo_type=os.getenv("AJEER_ASSETS_REPO_TYPE", "model"), token=token,
                                 local_dir=DATA / "assets", allow_patterns=["damage-seg.pt", "policy_index/**"]))
    if not MODEL.is_file() and (got / "damage-seg.pt").is_file():
        MODEL.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(got / "damage-seg.pt", MODEL)
    if not (INDEX / "chroma").is_dir() and (got / "policy_index").is_dir():
        shutil.copytree(got / "policy_index", INDEX, dirs_exist_ok=True)
    print(f"assets: model {'ok' if MODEL.is_file() else 'MISSING'}, index {'ok' if (INDEX / 'chroma').is_dir() else 'MISSING'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

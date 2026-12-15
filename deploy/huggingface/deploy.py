"""Deploy the Snag API to a Hugging Face Docker Space (free CPU hardware).

    hf auth login                                   # once; a token with write access
    python deploy/huggingface/deploy.py --space <user>/snag-api --frontend https://snag.<you>.workers.dev

Copies only what the container needs (the Dockerfile, the backend package and the scenarios) into a
staging folder, creates the Space if needed, sets its public settings and uploads. The Space then
builds the image and starts it; the API is at https://<user>-snag-api.hf.space.
"""

from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".hypothesis", "*.db*")


def stage(dest: Path) -> None:
    shutil.copy(HERE / "Dockerfile", dest / "Dockerfile")
    shutil.copy(HERE / "SPACE_README.md", dest / "README.md")
    (dest / "backend").mkdir()
    shutil.copy(ROOT / "backend" / "pyproject.toml", dest / "backend" / "pyproject.toml")
    shutil.copytree(ROOT / "backend" / "snag", dest / "backend" / "snag", ignore=IGNORE)
    shutil.copytree(ROOT / "scenarios", dest / "scenarios", ignore=IGNORE)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--space", required=True, help="the Space id, e.g. yourname/snag-api")
    ap.add_argument("--frontend", required=True,
                    help="the web UI's URL (for CORS and review links), e.g. https://snag.yourname.workers.dev")
    args = ap.parse_args()
    frontend = args.frontend.rstrip("/")

    api = HfApi()
    print(f"Signed in as {api.whoami()['name']}")
    api.create_repo(args.space, repo_type="space", space_sdk="docker", exist_ok=True)
    for key, value in {"SNAG_CORS_ORIGINS": frontend, "SNAG_PUBLIC_URL": frontend}.items():
        api.add_space_variable(args.space, key, value)

    with tempfile.TemporaryDirectory() as tmp:
        stage(Path(tmp))
        api.upload_folder(repo_id=args.space, repo_type="space", folder_path=tmp,
                          commit_message="Deploy Snag API", delete_patterns=["backend/**", "scenarios/**"])

    owner, name = args.space.split("/")
    print(f"Uploaded. The Space builds for a few minutes: https://huggingface.co/spaces/{args.space}")
    print(f"API: https://{owner.lower()}-{name.lower().replace('_', '-')}.hf.space/api/health")


if __name__ == "__main__":
    main()

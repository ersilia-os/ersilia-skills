"""Upload a model's ``fit/training_data/`` folder to eosvc without overwriting anything.

Steps, from the model repo root:

1. Run the checks of ``check_training_data.py``; stop on any error.
2. Guard: stop if ``fit/training_data/`` already has objects in either eosvc bucket
   (``eosvc upload`` overwrites silently).
3. Add ``"fit"`` to ``access.json`` if missing (an existing value is kept), and the
   eosvc block to ``.gitignore`` if no line already ignores ``model/framework/fit``.
   Lines are compared exactly: repos that keep the fit/ skeleton with
   ``model/framework/fit/**`` plus ``!`` exceptions are left alone.
4. ``eosvc upload --path fit/training_data`` (never ``fit`` or ``.``), then check the
   number of objects in S3 equals the number of local files.

It never commits or pushes. Needs the AWS CLI with the eosvc credentials.

Usage
-----
    python upload_training_data.py <model-repo> --bucket public|private --dry-run
    python upload_training_data.py <model-repo> --bucket public|private
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

from check_training_data import FIT, RUN_COLUMNS, check_folder

BUCKETS = {"public": "eosvc-models-public", "private": "eosvc-models-private"}
EOSVC = "conda run -n eosvc eosvc"
IGNORE_BLOCK = [
    "# eosvc local bookkeeping (access policy lock)",
    ".eosvc/",
    "",
    "#eosvc managed",
    "model/framework/fit/*",
]
FIT_IGNORES = {
    "model/framework/fit/*",
    "model/framework/fit/**",
    "model/framework/fit/",
    "/model/framework/fit/*",
    "/model/framework/fit/**",
}


def remote_objects(model: str) -> dict[str, int]:
    out = {}
    for name, bucket in BUCKETS.items():
        r = subprocess.run(
            ["aws", "s3", "ls", f"s3://{bucket}/{model}/{FIT}/", "--recursive"],
            capture_output=True,
            text=True,
            check=False,
        )
        if r.returncode not in (0, 1) or "credentials" in r.stderr.lower():
            sys.exit(f"aws s3 ls failed for {bucket}: {r.stderr.strip()}")
        out[name] = len([ln for ln in r.stdout.splitlines() if ln.strip()])
    return out


def new_access(repo: Path, bucket: str) -> tuple[dict, bool]:
    path = repo / "access.json"
    access = json.loads(path.read_text()) if path.exists() else {}
    if "fit" in access:
        return access, False
    return {**access, "fit": bucket}, True


def new_gitignore(repo: Path) -> tuple[str, bool]:
    path = repo / ".gitignore"
    before = path.read_text() if path.exists() else ""
    lines = before.splitlines()
    stripped = [ln.strip() for ln in lines]
    add = []
    if ".eosvc/" not in stripped and ".eosvc" not in stripped:
        add += [*IGNORE_BLOCK[:2], ""]
    if not FIT_IGNORES & set(stripped):
        if "#eosvc managed" in stripped:
            lines.insert(stripped.index("#eosvc managed") + 1, IGNORE_BLOCK[4])
        else:
            add += IGNORE_BLOCK[3:]
    text = "\n".join(lines) + "\n" if lines else ""
    if add:
        prefix = text.rstrip("\n") + "\n\n" if text.strip() else ""
        text = prefix + "\n".join(add).rstrip("\n") + "\n"
    return text, text != before


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("repo", help="model repo root")
    ap.add_argument(
        "--bucket", choices=BUCKETS, required=True, help="as confirmed by the user"
    )
    ap.add_argument("--eosvc", default=EOSVC, help=f"eosvc command (default: {EOSVC})")
    ap.add_argument("--model", help="model id, if the repo folder has another name")
    ap.add_argument("--dry-run", action="store_true", help="report, change nothing")
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    model = a.model or repo.name
    if not re.fullmatch(r"eos[1-9][a-z0-9]{3}", model):
        sys.exit(f"'{model}' is not a model id: pass --model")
    folder = repo / FIT

    errors, flags, rule_bucket = check_folder(folder, repo / RUN_COLUMNS, None)
    if errors:
        sys.exit(
            "check_training_data failed:\n" + "\n".join(f"  - {e}" for e in errors)
        )
    if rule_bucket == "private" and a.bucket == "public":
        sys.exit("Stored proprietary data cannot go to the public bucket.")

    remote = remote_objects(model)
    if any(remote.values()):
        sys.exit(f"Stop: {FIT}/ already in eosvc {remote}. Nothing changed.")

    access, access_changed = new_access(repo, a.bucket)
    ignore, ignore_changed = new_gitignore(repo)
    files = sorted(p.name for p in folder.iterdir() if p.is_file())
    size = sum((folder / f).stat().st_size for f in files)
    print(
        f"model {model}: {len(files)} files, {size / 1e6:.2f} MB, flags: {', '.join(flags) or 'none'}"
    )
    print(
        f"access.json fit: {access['fit']}"
        + (" (new)" if access_changed else " (kept)")
    )
    if access["fit"] != a.bucket:
        print(
            f"note: access.json already says '{access['fit']}', which wins over --bucket"
        )
    print(".gitignore: " + ("eosvc block added" if ignore_changed else "unchanged"))
    if a.dry_run:
        print("dry run: nothing written or uploaded")
        return

    if access_changed:
        (repo / "access.json").write_text(json.dumps(access, indent=2) + "\n")
    if ignore_changed:
        (repo / ".gitignore").write_text(ignore)
    cmd = [*shlex.split(a.eosvc), "upload", "--path", "fit/training_data"]
    r = subprocess.run(cmd, cwd=repo, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        sys.exit(f"eosvc upload failed: {r.stderr.strip() or r.stdout.strip()}")
    after = remote_objects(model)
    where = access["fit"]
    if after[where] != len(files):
        sys.exit(
            f"Upload incomplete: {after[where]} objects in {where}, {len(files)} local"
        )
    print(
        f"uploaded {len(files)} files to {BUCKETS[where]}. Not committed: review and commit "
        "access.json and .gitignore if they changed."
    )


if __name__ == "__main__":
    main()

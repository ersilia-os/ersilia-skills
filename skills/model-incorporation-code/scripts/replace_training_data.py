"""Replace a model's ``fit/training_data/`` record that is already in eosvc, showing what changes.

``upload_training_data.py`` refuses a record that already exists, and ``eosvc upload``
overwrites without warning. This script is the guarded way to replace one. From the model
repo root:

1. Run the checks of ``check_training_data.py`` on the local folder; stop on any error.
2. Download the stored record with ``eosvc download`` into a backup folder (kept, so the
   old record can be restored) and compare it with the local one, file by file (sha256).
3. Stop when a data file (anything but README.md, ``training_data.json`` and the tables)
   is new, changed or missing, unless ``--allow-data-change`` is given; and when the
   stored record has files the local one does not, unless ``--keep-stale`` is given
   (they stay in eosvc: this script never deletes anything).
4. ``eosvc upload --path model/framework/fit/training_data``, then download the record
   again and check every local file arrived unchanged.

The bucket comes from ``access.json`` (``fit``); ``--bucket`` must match it, as a
confirmation. It never commits, never changes ``access.json`` or ``.gitignore``, and never
deletes objects. Needs the ``eosvc`` conda environment (and credentials to upload).

Usage
-----
    python replace_training_data.py <model-repo> --bucket public|private --dry-run
    python replace_training_data.py <model-repo> --bucket public|private
"""

import argparse
import csv
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from _training_data import SPEC, TABLES
from check_training_data import FIT, RUN_COLUMNS, check_folder

EOSVC = "conda run -n eosvc eosvc"
RECORD_FILES = {"README.md", SPEC, *TABLES}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def files(folder: Path) -> dict[str, Path]:
    if not folder.is_dir():
        return {}
    return {p.name: p for p in sorted(folder.iterdir()) if p.is_file()}


def rows(path: Path) -> int:
    with open(path, newline="") as f:
        return max(sum(1 for _ in csv.reader(f)) - 1, 0)


def download(eosvc: str, model: str, access: Path, dest: Path) -> dict[str, Path]:
    """Download the stored record into dest/<model>/ and return its files ({} if none)."""
    repo = dest / model
    repo.mkdir(parents=True)
    shutil.copy(access, repo / "access.json")
    r = subprocess.run(
        [*shlex.split(eosvc), "download", "--path", FIT],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "EVC_REPO_NAME": model},
    )
    out = (r.stdout + r.stderr).strip()
    if r.returncode != 0 and "Nothing found" in out:
        return {}
    if r.returncode != 0:
        sys.exit(f"eosvc download failed: {out}")
    return files(repo / FIT)


def compare(local: dict[str, Path], stored: dict[str, Path]) -> dict[str, list[str]]:
    diff = {"same": [], "changed": [], "new": [], "stale": []}
    for name, path in local.items():
        if name not in stored:
            diff["new"].append(name)
        elif sha256(path) == sha256(stored[name]):
            diff["same"].append(name)
        else:
            diff["changed"].append(name)
    diff["stale"] = [n for n in stored if n not in local]
    return diff


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("repo", help="model repo root")
    ap.add_argument(
        "--bucket",
        choices=("public", "private"),
        required=True,
        help="must match access.json fit (a confirmation)",
    )
    ap.add_argument(
        "--allow-data-change",
        action="store_true",
        help="accept new, changed or missing data files (after a decision)",
    )
    ap.add_argument(
        "--keep-stale",
        action="store_true",
        help="accept stored files that the local record no longer has",
    )
    ap.add_argument(
        "--backup",
        help="where to keep the stored record "
        "(default: <repo>/../.training_data_backup/<model>-<time>)",
    )
    ap.add_argument("--eosvc", default=EOSVC, help=f"eosvc command (default: {EOSVC})")
    ap.add_argument("--model", help="model id, if the repo folder has another name")
    ap.add_argument(
        "--dry-run", action="store_true", help="compare and report, upload nothing"
    )
    a = ap.parse_args()

    repo = Path(a.repo).resolve()
    model = a.model or repo.name
    if not re.fullmatch(r"eos[1-9][a-z0-9]{3}", model):
        sys.exit(f"'{model}' is not a model id: pass --model")
    access_path = repo / "access.json"
    if not access_path.exists():
        sys.exit(
            "No access.json: a record that was never uploaded goes through upload_training_data.py"
        )
    where = json.loads(access_path.read_text()).get("fit")
    if where != a.bucket:
        sys.exit(
            f"access.json says fit = {where!r}, --bucket says {a.bucket!r}: settle the bucket first"
        )

    folder = repo / FIT
    errors, flags, rule_bucket = check_folder(folder, repo / RUN_COLUMNS, access_path)
    if errors:
        sys.exit(
            "check_training_data failed:\n" + "\n".join(f"  - {e}" for e in errors)
        )
    if rule_bucket == "private" and a.bucket == "public":
        sys.exit("Stored proprietary data cannot go to the public bucket.")

    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = (
        Path(a.backup)
        if a.backup
        else repo.parent / ".training_data_backup" / f"{model}-{stamp}"
    )
    stored = download(a.eosvc, model, access_path, backup)
    if not stored:
        shutil.rmtree(backup)
        sys.exit("Nothing stored for this model: use upload_training_data.py")

    local = files(folder)
    diff = compare(local, stored)
    print(f"model {model}, bucket {a.bucket}, flags: {', '.join(flags) or 'none'}")
    print(f"stored record kept in {backup}")
    for kind in ("same", "changed", "new", "stale"):
        for name in diff[kind]:
            extra = ""
            if name.endswith(".csv") and name not in RECORD_FILES:
                before = rows(stored[name]) if name in stored else None
                after = rows(local[name]) if name in local else None
                extra = f" (rows {before} -> {after})"
            print(f"  {kind:8} {name}{extra}")

    data_moves = [
        n for k in ("changed", "new", "stale") for n in diff[k] if n not in RECORD_FILES
    ]
    problems = []
    if [
        n for n in data_moves if n in diff["changed"] or n in diff["new"]
    ] and not a.allow_data_change:
        problems.append(
            "data files would change: needs a decision, then --allow-data-change"
        )
    if diff["stale"] and not a.keep_stale:
        problems.append(
            "stored files missing locally: they would stay in eosvc; "
            "pass --keep-stale to accept, or delete them by hand after a decision"
        )
    if not diff["changed"] and not diff["new"]:
        problems.append(
            "nothing to replace: the stored record already equals the local one"
        )
    if problems:
        sys.exit("Stop:\n" + "\n".join(f"  - {p}" for p in problems))
    if a.dry_run:
        print("dry run: nothing uploaded")
        return

    r = subprocess.run(
        [*shlex.split(a.eosvc), "upload", "--path", FIT],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "EVC_REPO_NAME": model},
    )
    if r.returncode != 0:
        sys.exit(f"eosvc upload failed: {(r.stderr or r.stdout).strip()}")
    with tempfile.TemporaryDirectory() as tmp:
        after = download(a.eosvc, model, access_path, Path(tmp))
        missing = [
            n for n in local if n not in after or sha256(local[n]) != sha256(after[n])
        ]
        if missing:
            sys.exit(
                f"Upload not confirmed for: {', '.join(missing)}. The old record is in {backup}"
            )
    print(
        f"replaced: {len(diff['changed'])} changed, {len(diff['new'])} new, "
        f"{len(diff['stale'])} stale kept; every local file confirmed in eosvc. "
        "Nothing committed."
    )


if __name__ == "__main__":
    main()

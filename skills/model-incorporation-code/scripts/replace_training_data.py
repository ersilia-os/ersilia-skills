"""Replace data files of a training data record that are already in eosvc.

``upload_training_data.py`` refuses when ``fit/training_data/data/`` is already in
eosvc, and ``eosvc upload`` overwrites without warning. This script is the guarded way
to replace those files, for a refit or a fix found in review. From the model repo root:

1. Run ``check_training_data.py``; stop on any error. The record must already hold the
   sha256 of the local files (``build_training_data.py --yes`` writes them).
2. Download the stored ``data/`` and compare it with the local one by sha256.
3. Stop when a data file is new or changed, unless ``--allow-data-change`` is given;
   when a stored data file is no longer local, unless ``--keep-stale`` is given (it stays
   in eosvc: this script never deletes); and when nothing changed.

Without ``--yes`` it stops there and keeps nothing. With ``--yes`` it keeps the stored
files in a backup folder, uploads ``fit/training_data/data``, compares the sha256 eosvc
stored with each file, and downloads them again to confirm the bytes.

The bucket comes from ``access.json`` (``fit``); ``--bucket`` must match it, as a
confirmation. It never commits, never changes a local file, and never deletes objects.
Until the pull request with the new ``training_data.json`` is merged, the record on the
default branch no longer matches eosvc: merge it soon.

Usage
-----
    python replace_training_data.py <model-repo> --bucket public|private          # plan
    python replace_training_data.py <model-repo> --bucket public|private --yes    # do it
"""

import argparse
import json
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

from _training_data import FIT, count, sha256
from upload_training_data import (
    EOSVC,
    eosvc,
    prepare,
    require_sha256_command,
    upload_and_verify,
)


def data_files(folder: Path) -> dict[str, Path]:
    """Return the files under ``data/`` of a training_data folder, by relative path."""
    found = (folder / "data").rglob("*")
    return {p.relative_to(folder).as_posix(): p for p in found if p.is_file()}


def download(cmd: str, model: str, access: Path, dest: Path) -> dict[str, Path]:
    """Download the stored data/ into dest/<model>/ and return its files."""
    repo = dest / model
    repo.mkdir(parents=True)
    shutil.copy(access, repo / "access.json")
    r = eosvc(cmd, model, repo, "download", "--path", "fit/training_data/data")
    out = (r.stdout + r.stderr).strip()
    if r.returncode != 0 and "Nothing found" not in out:
        sys.exit(f"eosvc download --path fit/training_data/data failed: {out}")
    return data_files(repo / FIT)


def compare(local: dict[str, Path], stored: dict[str, Path]) -> dict[str, list[str]]:
    """Sort files into same, changed, new (local only) and stale (stored only)."""
    diff: dict[str, list[str]] = {"same": [], "changed": [], "new": [], "stale": []}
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
    """Replace the data files of the model given on the command line."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("repo", help="model repo root")
    ap.add_argument(
        "--bucket", choices=("public", "private"), required=True, help="must match fit"
    )
    ap.add_argument("--yes", action="store_true", help="upload, after a yes")
    ap.add_argument(
        "--allow-data-change", action="store_true", help="accept new or changed data"
    )
    ap.add_argument(
        "--keep-stale", action="store_true", help="accept stored files no longer local"
    )
    ap.add_argument("--backup", help="where to keep the stored files (with --yes)")
    ap.add_argument("--eosvc", default=EOSVC, help=f"eosvc command (default: {EOSVC})")
    ap.add_argument("--model", help="model id, if the repo folder has another name")
    ap.add_argument("--checker", help="local ersilia checkout or training_data.py")
    a = ap.parse_args()

    repo = Path(a.repo).resolve()
    model = a.model or repo.name
    if not re.fullmatch(r"eos[1-9][a-z0-9]{3}", model):
        sys.exit(f"'{model}' is not a model id: pass --model")
    access = repo / "access.json"
    where = json.loads(access.read_text()).get("fit") if access.exists() else None
    if where != a.bucket:
        sys.exit(f"access.json says fit = {where!r}, --bucket says {a.bucket!r}")
    require_sha256_command(a.eosvc, repo, model)
    _, added, flags, _ = prepare(repo, model, a.checker)
    if added:
        sys.exit(
            "Stop: the record has no sha256 for "
            + ", ".join(added)
            + ". Run build_training_data.py --yes first."
        )

    tmp = Path(tempfile.mkdtemp(prefix="training_data_stored_"))
    stored = download(a.eosvc, model, access, tmp)
    if not stored:
        shutil.rmtree(tmp)
        sys.exit("Nothing stored under data/: use upload_training_data.py")
    local = data_files(repo / FIT)
    diff = compare(local, stored)
    print(f"model {model}, bucket {a.bucket}, flags: {', '.join(flags) or 'none'}")
    for kind, names in diff.items():
        for name in names:
            before = count(stored[name])[1] if name in stored else None
            after = count(local[name])[1] if name in local else None
            print(f"  {kind:8} {name} (rows {before} -> {after})")

    problems = []
    if (diff["changed"] or diff["new"]) and not a.allow_data_change:
        problems.append(
            "data files would change: needs a decision, then --allow-data-change"
        )
    if diff["stale"] and not a.keep_stale:
        problems.append(
            "stored files missing locally would stay in eosvc: pass --keep-stale to "
            "accept; deleting them is a separate decision"
        )
    if not diff["changed"] and not diff["new"]:
        problems.append("nothing to replace: eosvc already holds the local files")
    if problems or not a.yes:
        shutil.rmtree(tmp)
        if problems:
            sys.exit("Stop:\n" + "\n".join(f"  - {p}" for p in problems))
        print("Plan only: nothing uploaded. Run again with --yes after a yes.")
        return

    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = Path(
        a.backup or repo.parent / ".training_data_backup" / f"{model}-{stamp}"
    )
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(tmp, backup)
    print(f"stored files kept in {backup}")
    upload_and_verify(a.eosvc, model, repo, readme=False)
    with tempfile.TemporaryDirectory() as again:
        after = download(a.eosvc, model, access, Path(again))
        wrong = [
            n for n in local if n not in after or sha256(local[n]) != sha256(after[n])
        ]
    if wrong:
        sys.exit(f"Upload not confirmed for: {', '.join(wrong)}. Old files in {backup}")
    print(
        f"replaced: {len(diff['changed'])} changed, {len(diff['new'])} new, "
        f"{len(diff['stale'])} stale kept; every local file confirmed in eosvc. "
        f"Nothing committed: commit the record and open a pull request."
    )


if __name__ == "__main__":
    main()

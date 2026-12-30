"""Upload the data files of a model's training data record to eosvc, never the record.

The record ``training_data.json`` stays in git. From the model repo root:

1. Work out the sha256 of every data file. A file without one gets it right after
   ``file``; a recorded sha256 that differs from the file stops everything (the file
   changed after the record was reviewed).
2. Run ``check_training_data.py`` on the record with those values; stop on any error.
3. List what eosvc already holds under ``fit/training_data/`` in both buckets. Stop if
   ``data/`` has anything (``eosvc upload`` overwrites without warning: use
   ``replace_training_data.py``). Files of the old layout are listed, never deleted.
4. Stop if stored proprietary data would go to the public bucket, unless
   ``--proprietary-already-public`` says the same data is already public.
5. Show the changes: sha256 values for ``training_data.json``, the one-sentence
   ``README.md``, ``fit`` in ``access.json`` if missing (an existing value must equal
   ``--bucket``), and the old ``model/framework/fit`` lines of ``.gitignore`` replaced
   by the block that keeps the record in git.

Without ``--yes`` it stops there and changes nothing. With ``--yes`` it writes those
files, checks that git keeps the record, uploads ``fit/training_data/data`` and
``fit/training_data/README.md`` one path at a time (never ``fit``,
``fit/training_data`` or ``.``, which would put the record in S3), then reads back the
sha256 eosvc stored with each file, compares it with the record, and checks that
``training_data.json`` did not reach S3.

It never commits, pushes or deletes. Needs eosvc 1.4.0 or later (``eosvc sha256``)
and the AWS CLI with the eosvc credentials.

Usage
-----
    python upload_training_data.py <model-repo> --bucket public|private          # plan
    python upload_training_data.py <model-repo> --bucket public|private --yes    # do it
"""

import argparse
import difflib
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

from _training_data import (
    FIT,
    GITIGNORE_BLOCK,
    RUN_COLUMNS,
    SPEC,
    add_sha256,
    entries,
    load_checker,
    readme_text,
    sha256,
    write_record,
)
from check_training_data import check_folder

BUCKETS = {"public": "eosvc-models-public", "private": "eosvc-models-private"}
EOSVC = "conda run -n eosvc eosvc"
LOCK_LINES = ["# eosvc local bookkeeping (access policy lock)", ".eosvc/"]
FIT_LINE = re.compile(r"!?/?model/framework/fit\b")
CHECKPOINTS_LINE = re.compile(r"!?/?model/checkpoints\b")


def eosvc(cmd: str, model: str, repo: Path, *args: str) -> subprocess.CompletedProcess:
    """Run an eosvc command from the repo root, for this model."""
    return subprocess.run(
        [*shlex.split(cmd), *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "EVC_REPO_NAME": model},
    )


def require_sha256_command(cmd: str, repo: Path, model: str) -> None:
    """Stop unless eosvc has the ``sha256`` command (eosvc 1.4.0 or later)."""
    if eosvc(cmd, model, repo, "sha256", "--help").returncode != 0:
        sys.exit(
            "eosvc 1.4.0 or later is needed: it stores the sha256 of each file "
            "(eosvc sha256 is missing)"
        )


def remote_objects(model: str) -> dict[str, list[str]]:
    """Return the keys under ``fit/training_data/`` in each bucket, relative to it."""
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
        prefix = f"{model}/{FIT}/"
        keys = [ln.split(maxsplit=3)[-1] for ln in r.stdout.splitlines() if ln.strip()]
        out[name] = [k[len(prefix) :] for k in keys if k.startswith(prefix)]
    return out


def stored_sha256(cmd: str, model: str, repo: Path) -> dict[str, str]:
    """Return the sha256 eosvc stored with each file under ``fit/training_data/``.

    Keys are paths relative to ``training_data/``. Files without a value (the old
    layout) are left out; eosvc then exits with status 1, which is expected here.
    """
    r = eosvc(cmd, model, repo, "sha256", "--path", "fit/training_data")
    if r.returncode not in (0, 1):
        sys.exit(f"eosvc sha256 failed: {(r.stderr or r.stdout).strip()}")
    out = {}
    for line in r.stdout.splitlines():
        value, _, path = line.partition("  ")
        if path.startswith(FIT + "/"):
            out[path[len(FIT) + 1 :]] = value.strip().lower()
    return out


def expected_sha256(folder: Path, readme: bool) -> dict[str, str]:
    """Return the sha256 each uploaded file must carry: the record's, and README's."""
    record = json.loads((folder / SPEC).read_text(encoding="utf-8"))
    out = {e["file"]: e["sha256"] for _, e in entries(record) if "file" in e}
    if readme:
        out["README.md"] = sha256(folder / "README.md")
    return out


def upload_and_verify(cmd: str, model: str, repo: Path, readme: bool = True) -> None:
    """Upload data/ (and README.md), then compare the sha256 eosvc stored with each."""
    folder = repo / FIT
    paths = ["fit/training_data/README.md"] if readme else []
    if any(p.is_file() for p in (folder / "data").rglob("*")):
        paths.insert(0, "fit/training_data/data")
    for path in paths:
        r = eosvc(cmd, model, repo, "upload", "--path", path)
        if r.returncode != 0:
            sys.exit(
                f"eosvc upload --path {path} failed: {(r.stderr or r.stdout).strip()}"
            )
    stored = stored_sha256(cmd, model, repo)
    wrong = [
        f"{f}: stored {stored.get(f, 'nothing')}, expected {h}"
        for f, h in expected_sha256(folder, readme).items()
        if stored.get(f) != h
    ]
    # Old copies have no sha256, so one listed here was uploaded by eosvc 1.4.0 or later.
    if SPEC in stored:
        wrong.append(f"{SPEC} is in eosvc with a new sha256: it must stay in git only")
    if wrong:
        sys.exit("Upload not confirmed:\n" + "\n".join(f"  - {w}" for w in wrong))


def new_access(repo: Path, bucket: str) -> tuple[dict, bool]:
    """Return the ``access.json`` content with ``fit``, and whether it changed."""
    path = repo / "access.json"
    access = json.loads(path.read_text()) if path.exists() else {}
    if "fit" in access:
        if access["fit"] != bucket:
            sys.exit(
                f"access.json says fit = {access['fit']!r}, --bucket says {bucket!r}: "
                "settle the bucket first"
            )
        return access, False
    return {**access, "fit": bucket}, True


def new_gitignore(repo: Path) -> tuple[str, list[str], list[str]]:
    """Return the new ``.gitignore`` text, the lines added and the lines removed.

    Every ``model/framework/fit`` line and ``#eosvc managed`` marker is removed, and the
    block that keeps ``training_data.json`` in git goes at the end, with any
    ``model/checkpoints`` lines right under the marker. Appending the block is not
    enough: an earlier ``model/framework/fit/`` or a later ``model/framework/fit/*``
    hides the record again. A file that already ends with the block, and ignores
    ``.eosvc/``, is unchanged.
    """
    path = repo / ".gitignore"
    before = path.read_text() if path.exists() else ""
    lines = before.splitlines()
    checkpoints = [s.strip() for s in lines if CHECKPOINTS_LINE.match(s.strip())]
    body = [
        s
        for s in lines
        if not (
            s.strip() == GITIGNORE_BLOCK[0]
            or FIT_LINE.match(s.strip())
            or CHECKPOINTS_LINE.match(s.strip())
        )
    ]
    while body and not body[-1].strip():
        body.pop()
    if not {".eosvc/", ".eosvc"} & {s.strip() for s in body}:
        body += ["", *LOCK_LINES]
    block = [GITIGNORE_BLOCK[0], *dict.fromkeys(checkpoints), *GITIGNORE_BLOCK[1:]]
    text = "\n".join([*body, "", *block] if body else block) + "\n"
    diff = list(difflib.unified_diff(lines, text.splitlines(), lineterm="", n=0))
    added = [d[1:] for d in diff if d.startswith("+") and not d.startswith("+++")]
    removed = [d[1:] for d in diff if d.startswith("-") and not d.startswith("---")]
    return text, added, removed


def prepare(
    repo: Path, model: str, checker_path: str | None
) -> tuple[dict, list[str], list[str], str]:
    """Work out the sha256 values, then check the record with them; stop on any error.

    Nothing is written. Returns the record with the sha256 values, what they add, the
    flags of the check and the bucket the rule proposes.
    """
    folder = repo / FIT
    spec = folder / SPEC
    if not spec.is_file():
        sys.exit(f"No {SPEC} in {folder}")
    checker = load_checker(checker_path)
    # A record that does not parse, or has a key twice, would lose content if rewritten.
    unreadable = [
        p for p in checker.check_training_data(spec) if p.startswith(str(spec))
    ]
    if unreadable:
        sys.exit("\n".join(unreadable))
    record, added, changed = add_sha256(
        folder, json.loads(spec.read_text(encoding="utf-8"))
    )
    if changed:
        sys.exit("Stop:\n" + "\n".join(f"  - {c}" for c in changed))
    errors, flags, bucket = check_folder(
        folder, repo / RUN_COLUMNS, None, checker, record=record
    )
    if record.get("eos_id") != model:
        errors.append(
            f"the record is for {record.get('eos_id')}, the repo for {model} "
            "(pass --model)"
        )
    if errors:
        sys.exit(
            "check_training_data failed:\n" + "\n".join(f"  - {e}" for e in errors)
        )
    return record, added, flags, bucket


def uncommitted(repo: Path, path: str) -> bool:
    """Return whether a file differs from the last commit (also when git ignores it)."""
    r = subprocess.run(
        # --no-optional-locks: a plan must not even refresh the git index.
        ["git", "--no-optional-locks", "-C", str(repo), "status", "--porcelain"]
        + ["--ignored", "--", path],
        capture_output=True,
        text=True,
        check=False,
    )
    return r.returncode != 0 or bool(r.stdout.strip())


def main() -> None:
    """Upload the record given on the command line."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("repo", help="model repo root")
    ap.add_argument("--bucket", choices=BUCKETS, required=True, help="as confirmed")
    ap.add_argument("--yes", action="store_true", help="write and upload, after a yes")
    ap.add_argument(
        "--proprietary-already-public",
        action="store_true",
        help="stored proprietary data may go public: it already is, and licence_note "
        "says where",
    )
    ap.add_argument("--eosvc", default=EOSVC, help=f"eosvc command (default: {EOSVC})")
    ap.add_argument("--model", help="model id, if the repo folder has another name")
    ap.add_argument("--checker", help="local ersilia checkout or training_data.py")
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    model = a.model or repo.name
    if not re.fullmatch(r"eos[1-9][a-z0-9]{3}", model):
        sys.exit(f"'{model}' is not a model id: pass --model")
    folder = repo / FIT
    require_sha256_command(a.eosvc, repo, model)
    record, added, flags, bucket = prepare(repo, model, a.checker)
    if (
        bucket == "private"
        and a.bucket == "public"
        and not a.proprietary_already_public
    ):
        sys.exit(
            "Stop: proprietary data is stored, so the rule gives the private bucket. "
            "Only if the same data is already public (for example in model/checkpoints/), "
            "say where in licence_note and pass --proprietary-already-public."
        )

    remote = remote_objects(model)
    data_stored = {
        n: [k for k in keys if k.startswith("data/")] for n, keys in remote.items()
    }
    if any(data_stored.values()):
        sys.exit(
            f"Stop: data/ is already in eosvc {data_stored}. Use "
            "replace_training_data.py. Nothing uploaded."
        )
    access, access_changed = new_access(repo, a.bucket)
    ignore, ignore_added, ignore_removed = new_gitignore(repo)
    readme = folder / "README.md"
    readme_new = readme_text(model)
    readme_changed = not readme.is_file() or readme.read_text() != readme_new
    files = sorted(p for p in (folder / "data").rglob("*") if p.is_file())
    size = sum(p.stat().st_size for p in files)

    print(
        f"model {model}: {len(files)} data files, {size / 1e6:.2f} MB, to {BUCKETS[a.bucket]}"
    )
    print(f"flags: {', '.join(flags) or 'none'}")
    print(f"{SPEC}: " + ("; ".join(added) or "unchanged"))
    print("README.md: " + ("written" if readme_changed else "unchanged"))
    print(f"access.json fit: {access['fit']}" + (" (added)" if access_changed else ""))
    print(
        ".gitignore: " + ("changed" if ignore_added or ignore_removed else "unchanged")
    )
    for sign, lines in (("-", ignore_removed), ("+", ignore_added)):
        print("".join(f"  {sign} {ln}\n" for ln in lines), end="")
    for name, keys in remote.items():
        old = [k for k in keys if k != "README.md" or name != access["fit"]]
        if "README.md" in keys and name == access["fit"]:
            print(
                f"eosvc {name}: README.md will be replaced by the one-sentence pointer"
            )
        if old:
            print(
                f"eosvc {name}: {len(old)} files of the old layout stay "
                f"(removing them is a separate step that needs a yes): {', '.join(old)}"
            )
    to_commit = [SPEC] if added or uncommitted(repo, f"{FIT}/{SPEC}") else []
    to_commit += [".gitignore"] if ignore_added or ignore_removed else []
    to_commit += ["access.json"] if access_changed else []
    print(
        "git: "
        + (f"commit {', '.join(to_commit)}" if to_commit else "nothing to commit")
    )
    if not a.yes:
        print(
            "Plan only: nothing written or uploaded. Run again with --yes after a yes."
        )
        return

    if added:
        write_record(folder / SPEC, record)
    if readme_changed:
        readme.write_text(readme_new)
    if access_changed:
        (repo / "access.json").write_text(json.dumps(access, indent=2) + "\n")
    if ignore_added or ignore_removed:
        (repo / ".gitignore").write_text(ignore)
    # A rule elsewhere (a nested .gitignore, a global exclude) could still hide the
    # record, and then the model's commit would leave it out.
    hidden = subprocess.run(
        ["git", "-C", str(repo), "check-ignore", "--no-index", "-q", f"{FIT}/{SPEC}"],
        capture_output=True,
        check=False,
    )
    if hidden.returncode == 0:
        sys.exit(
            f"Stop: git still ignores {FIT}/{SPEC} (see git check-ignore -v); fix that "
            "first. The local files are updated; nothing uploaded."
        )
    upload_and_verify(a.eosvc, model, repo)
    print(
        f"uploaded {len(files)} data files and README.md to {BUCKETS[access['fit']]}; "
        "the sha256 stored with each file matches. Nothing committed."
    )


if __name__ == "__main__":
    main()

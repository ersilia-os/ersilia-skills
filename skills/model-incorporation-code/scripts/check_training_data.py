"""Check a model's training data record before its data is uploaded or its PR merged.

The record ``training_data.json`` is checked with ersilia's own checker, which reads
the JSON Schema that defines every key and value (see ``load_checker``). This script
adds what needs the files: each file named in the record exists, its sha256, row and
positive counts match, an endpoint file has the columns ``smiles,value`` (values 0 or 1
for binary and binarised data), no file in ``data/`` is left out of the record, and the
endpoints follow ``run_columns.csv``. It changes nothing.

Errors (exit code 1) make the record wrong. Flags are printed for the person to judge
and never fail the check: non-commercial, no-derivatives or proprietary data,
``NOASSERTION``, a ``repo-license`` basis, a licence id that is not a known SPDX id, a
local ``README.md`` that is not the one-sentence pointer, and ``access.json`` values that
disagree with the bucket rule. ``bucket=`` is the bucket the rule proposes: private when
a stored file is proprietary, otherwise public.

Usage
-----
    python check_training_data.py <model-repo> [<model-repo> ...]
    python check_training_data.py <training_data folder>   # no run_columns.csv check
    python check_training_data.py --remote eos1abc eos2def ...
    python check_training_data.py --remote eos1abc --with-data

``--remote`` needs no clone and no credentials: it reads the record, ``run_columns.csv``
and ``access.json`` from the model's GitHub default branch, and compares the sha256 in
the record with the one eosvc stored with each file in the public bucket (one HEAD
request per file, nothing downloaded). ``--with-data`` downloads the files instead and
runs every check. A model whose ``fit`` is private gets the record check only.
``--checker`` points to a local ersilia checkout (or its ``training_data.py``), for
example an unreleased ersilia branch.
"""

import argparse
import csv
import json
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from types import ModuleType

from _training_data import (
    FIT,
    LOCAL_PATH,
    PROPRIETARY,
    RUN_COLUMNS,
    SPEC,
    count,
    entries,
    licence_flags,
    load_checker,
    readme_text,
    sha256,
)

BUCKET_URL = "https://eosvc-models-public.s3.amazonaws.com"
GITHUB_RAW = "https://raw.githubusercontent.com/ersilia-os"


def check_folder(
    folder: Path,
    run_columns: Path | None,
    access: Path | None,
    checker: ModuleType,
    with_data: bool = True,
    record: dict | None = None,
) -> tuple[list[str], list[str], str]:
    """Check one ``training_data`` folder.

    Parameters
    ----------
    folder : Path
        The ``training_data`` folder, holding ``training_data.json``.
    run_columns : Path or None
        ``run_columns.csv`` of the model, to check the endpoints against.
    access : Path or None
        ``access.json`` of the model, to compare with the bucket rule.
    checker : ModuleType
        ersilia's ``training_data`` module, from ``load_checker``.
    with_data : bool
        Check the files too. Without them only the record is checked.
    record : dict, optional
        Check this record instead of the file, for a change not written yet.

    Returns
    -------
    tuple of (list of str, list of str, str)
        Errors, flags, and the bucket the rule proposes (``public`` or ``private``).
    """
    spec = folder / SPEC
    if record is None:
        if not spec.is_file():
            return [f"no {SPEC} in {folder}"], [], "public"
        errors = checker.check_training_data(spec)
        try:
            record = json.loads(spec.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            return errors, [], "public"
    else:
        errors = checker.check_training_data(record)
    if not isinstance(record, dict):
        return errors, [], "public"
    if LOCAL_PATH.search(json.dumps(record, ensure_ascii=False)):
        errors.append(f"{SPEC}: contains a local filesystem path")

    flags: set[str] = set()
    stored_proprietary = False
    named, seen = set(), {}
    for where, e in entries(record):
        licence, basis = e.get("data_license", ""), e.get("data_license_basis", "")
        if isinstance(licence, str) and isinstance(basis, str):
            flags.update(licence_flags(licence, basis))
        file = e.get("file")
        if not isinstance(file, str):
            continue
        named.add(file)
        stored_proprietary |= bool(PROPRIETARY.search(str(licence)))
        if with_data:
            endpoint = where.startswith("endpoints")
            errors += check_file(where, e, folder / file, endpoint, seen)

    if with_data:
        # eosvc uploads every file under data/, so a file the record does not name
        # would be published without a sha256 or a licence.
        extra = [
            p.relative_to(folder).as_posix()
            for p in sorted((folder / "data").rglob("*"))
            if p.is_file() and p.relative_to(folder).as_posix() not in named
        ]
        errors += [
            f"{f}: in data/ but not in the record (it would be uploaded)" for f in extra
        ]
        readme = folder / "README.md"
        if readme.is_file() and readme.read_text() != readme_text(
            str(record.get("eos_id"))
        ):
            flags.add(
                "README.md is not the one-sentence pointer: the upload rewrites it"
            )

    if record.get("task") == "Annotation" and run_columns and run_columns.is_file():
        with open(run_columns, newline="") as f:
            columns = [r["name"] for r in csv.DictReader(f)]
        names = [e.get("name") for w, e in entries(record) if w.startswith("endpoints")]
        if names != columns:
            missing = [c for c in columns if c not in names]
            unknown = [n for n in names if n not in columns]
            errors.append(
                "endpoints: must be one per run_columns.csv output, in the same order"
                + (f"; missing {missing}" if missing else "")
                + (f"; not outputs {unknown}" if unknown else "")
            )

    bucket = "private" if stored_proprietary else "public"
    fit = fit_value(access)
    if access and access.is_file():
        if fit is None:
            flags.add("access.json has no 'fit' key yet: the upload adds it")
        elif fit == "public" and bucket == "private":
            flags.add(
                "proprietary data stored in the public bucket: allowed only when the "
                "same data is already public, and licence_note must say where"
            )
        elif fit == "private" and bucket == "public":
            flags.add(
                "fit is private without proprietary data: confirm it holds "
                "confidential partner data"
            )
    return errors, sorted(flags), bucket


def fit_value(access: Path | None) -> str | None:
    """Return the ``fit`` value of ``access.json``, or None."""
    if not access or not access.is_file():
        return None
    return json.loads(access.read_text()).get("fit")


def check_file(
    where: str, entry: dict, path: Path, endpoint: bool, seen: dict
) -> list[str]:
    """Return the problems of one data file against its entry.

    ``seen`` keeps the sha256 and counts of files already read, as several entries can
    share one file.
    """
    if not path.is_file():
        return [f"{where}: file {entry['file']} not found"]
    if path not in seen:
        seen[path] = (sha256(path), *count(path))
    digest, head, rows, positives, other = seen[path]
    errors = []
    if entry.get("sha256") != digest:
        errors.append(f"{where}: sha256 does not match {entry['file']}")
    if "n_rows" in entry and entry["n_rows"] != rows:
        errors.append(f"{where}: n_rows is {entry['n_rows']} but the file has {rows}")
    if "n_positives" in entry and entry["n_positives"] != positives:
        errors.append(
            f"{where}: n_positives is {entry['n_positives']} but the file has "
            f"{positives} rows with value 1"
        )
    if endpoint and head != ["smiles", "value"]:
        errors.append(f"{where}: columns {head}, expected ['smiles', 'value']")
    if entry.get("label_type") in ("binary", "binarised") and other:
        errors.append(
            f"{where}: {other} rows of {entry['file']} have a value not 0 or 1"
        )
    return errors


def fetch(url: str, dest: Path) -> bool:
    """Download url to dest; return False if it does not exist (OSError if unreachable)."""
    try:
        with urllib.request.urlopen(url, timeout=120) as r:
            dest.write_bytes(r.read())
        return True
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            return False
        raise


def stored_sha256(eos_id: str, file: str) -> str | None:
    """Return the sha256 eosvc stored with a public file, or None if there is none."""
    url = f"{BUCKET_URL}/{eos_id}/{FIT}/{file}"
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, method="HEAD"), timeout=60
        ) as r:
            return r.headers.get("x-amz-meta-sha256")
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            return None
        raise


def remote(eos_id: str, root: Path, with_data: bool) -> tuple[Path, bool]:
    """Copy a model's record, run_columns.csv and access.json (and data) under root.

    Returns the repo folder, and whether the data files were downloaded.
    """
    repo = root / eos_id
    (repo / FIT / "data").mkdir(parents=True)
    (repo / RUN_COLUMNS).parent.mkdir(parents=True)
    for rel in (f"{FIT}/{SPEC}", RUN_COLUMNS, "access.json"):
        fetch(f"{GITHUB_RAW}/{eos_id}/HEAD/{rel}", repo / rel)
    spec = repo / FIT / SPEC
    if (
        not with_data
        or fit_value(repo / "access.json") == "private"
        or not spec.is_file()
    ):
        return repo, False
    record = json.loads(spec.read_text(encoding="utf-8"))
    files = {e["file"] for _, e in entries(record) if isinstance(e.get("file"), str)}
    for rel in ("README.md", *sorted(files)):
        dest = repo / FIT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        fetch(f"{BUCKET_URL}/{eos_id}/{FIT}/{rel}", dest)
    return repo, True


def resolve(target: Path) -> tuple[Path, Path | None, Path | None]:
    """Return the training_data folder, run_columns.csv and access.json of a target."""
    if (target / SPEC).is_file():
        return target, None, None
    return target / FIT, target / RUN_COLUMNS, target / "access.json"


def compare_stored(eos_id: str, folder: Path, access: Path | None) -> list[str]:
    """Compare the record's sha256 with the values stored in the public bucket."""
    if fit_value(access) == "private":
        print(f"note {eos_id}: fit is private, data not checked")
        return []
    try:
        record = json.loads((folder / SPEC).read_text(encoding="utf-8"))
    except ValueError:
        return []
    errors = []
    seen = set()
    for where, e in entries(record):
        file = e.get("file")
        if not isinstance(file, str) or file in seen:
            continue
        seen.add(file)
        got = stored_sha256(eos_id, file)
        if got is None:
            errors.append(f"{where}: {file} not in eosvc, or stored without a sha256")
        elif got.strip().lower() != e.get("sha256"):
            errors.append(f"{where}: sha256 in eosvc ({got}) differs from the record")
    return errors


def main() -> None:
    """Check the records given on the command line."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("targets", nargs="+", help="model repos, or eos ids with --remote")
    ap.add_argument("--remote", action="store_true", help="read the records online")
    ap.add_argument(
        "--with-data", action="store_true", help="with --remote, download the files"
    )
    ap.add_argument("--checker", help="local ersilia checkout or training_data.py")
    ap.add_argument("--quiet", action="store_true", help="print failures only")
    a = ap.parse_args()
    checker = load_checker(a.checker)
    if not a.quiet:
        print(f"checker: {checker.LOADED_FROM}")
    failed = 0
    tmp = tempfile.TemporaryDirectory() if a.remote else None
    for i, t in enumerate(a.targets):
        downloaded = True
        if tmp:
            try:
                target, downloaded = remote(t, Path(tmp.name) / str(i), a.with_data)
            except OSError as e:
                print(f"FAIL {t}: could not read the record ({e})")
                failed += 1
                continue
        else:
            target = Path(t)
        folder, rc, acc = resolve(target)
        if tmp and not (folder / SPEC).is_file():
            print(f"FAIL {t}: no {SPEC} on the default branch on GitHub")
            failed += 1
            continue
        errors, flags, bucket = check_folder(folder, rc, acc, checker, downloaded)
        if tmp and not downloaded:
            errors += compare_stored(t, folder, acc)
        failed += bool(errors)
        if errors or not a.quiet:
            status = "FAIL" if errors else "ok"
            print(f"{status} {t}  bucket={bucket}  flags={', '.join(flags) or 'none'}")
            for e in errors:
                print(f"  - {e}")
    if tmp:
        tmp.cleanup()
    if len(a.targets) > 1:
        print(f"{len(a.targets) - failed}/{len(a.targets)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

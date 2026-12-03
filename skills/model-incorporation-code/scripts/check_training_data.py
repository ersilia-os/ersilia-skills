"""Check a model's ``fit/training_data/`` folder before it is uploaded or merged.

Errors (exit code 1) are things that make the record wrong or unusable: a missing
README, a table without its columns, a file whose row count does not match the
manifest, an output column with no coverage row, a licence claimed with no source.
Flags are printed for the person to judge, and never fail the check: non-commercial,
no-derivatives or proprietary data, ``NOASSERTION``, a ``repo-license`` basis, an
unknown record status, and an ``access.json`` with no ``fit`` key yet (the upload adds
it).

Usage
-----
    python check_training_data.py <model-repo>
    python check_training_data.py <folder> [--run-columns CSV] [--access JSON]
    python check_training_data.py <folder> <folder> ...   # several at once

With a model repo, the folder is ``model/framework/fit/training_data`` and
``run_columns.csv`` and ``access.json`` are read from the repo.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

from _training_data import (
    BASIS,
    COVERAGE,
    COVERAGE_STATUS,
    DATA_ROLES,
    LOCAL_PATH,
    MANIFEST_ANNOTATION,
    MANIFEST_REPRESENTATION,
    PROVENANCE,
    RECORD_STATUS,
    SPEC,
    TABLES,
    bases,
    data_files,
    header,
    licence_flags,
    read,
)

FIT = "model/framework/fit/training_data"
RUN_COLUMNS = "model/framework/columns/run_columns.csv"


def count_rows(path: Path) -> int:
    """Data records, not lines: a quoted field may hold a line break."""
    with open(path, newline="") as f:
        return max(sum(1 for row in csv.reader(f) if row) - 1, 0)


def check_licence(where: str, row: dict, errors: list[str], role: str = "") -> None:
    licence = row.get("data_license", "").strip()
    source = row.get("data_license_source", "").strip()
    basis = bases(row.get("data_license_basis", ""))
    if role == "none":
        return
    if not basis:
        errors.append(f"{where}: no data_license_basis")
    for b in basis:
        if b not in BASIS:
            errors.append(f"{where}: unknown basis '{b}'")
    if not licence:
        errors.append(f"{where}: no data_license (use NOASSERTION if unknown)")
    claims = licence and licence != "NOASSERTION"
    if claims and not source:
        errors.append(f"{where}: claims {licence} with no data_license_source")
    if basis == ["unrecorded"] and claims:
        errors.append(f"{where}: basis 'unrecorded' but claims {licence}")


def check_folder(
    folder: Path, run_columns: Path | None, access: Path | None
) -> tuple[list[str], list[str], str]:
    errors: list[str] = []
    flags: set[str] = set()
    if not (folder / "README.md").exists():
        errors.append("README.md is missing")
    for p in [folder / "README.md", *[folder / t for t in TABLES]]:
        if p.exists() and LOCAL_PATH.search(p.read_text(errors="replace")):
            errors.append(f"{p.name}: contains a local filesystem path")
    has_cov = (folder / "coverage.csv").exists()
    has_prov = (folder / "provenance.csv").exists()
    if has_cov and has_prov:
        errors.append("both coverage.csv and provenance.csv: use one")
    kind = "annotation" if has_cov else "representation" if has_prov else "readme-only"

    files = {p.name: p for p in data_files(folder)}
    man_path = folder / "manifest.csv"
    manifest = read(man_path) if man_path.exists() else []
    if files and not manifest:
        errors.append("data files present but no manifest.csv")
    if manifest:
        need = MANIFEST_ANNOTATION if kind == "annotation" else MANIFEST_REPRESENTATION
        missing = [c for c in need if c not in header(man_path)]
        if missing:
            errors.append(f"manifest.csv: missing columns {missing}")
    listed = set()
    stored_proprietary = False
    for r in manifest:
        name = Path(r.get("file", "")).name
        listed.add(name)
        where = f"manifest.csv {name}"
        if name not in files:
            errors.append(f"{where}: file not in folder")
            continue
        n = count_rows(files[name])
        if str(n) != r.get("n_rows", "").strip():
            errors.append(f"{where}: n_rows {r.get('n_rows')} but file has {n}")
        cols = header(files[name])
        want = (
            ["smiles", "value"]
            if kind == "annotation"
            else [c.strip() for c in r.get("content", "").split(",")]
        )
        if cols != want:
            errors.append(f"{where}: header {cols}, expected {want}")
        check_licence(where, r, errors, r.get("data_role", ""))
        file_flags = licence_flags(
            r.get("data_license", ""), r.get("data_license_basis", "")
        )
        stored_proprietary |= "proprietary" in file_flags
        flags.update(file_flags)
    for name in sorted(set(files) - listed):
        errors.append(f"{name}: data file not listed in manifest.csv")

    if has_cov:
        cov = read(folder / "coverage.csv")
        missing = [c for c in COVERAGE if c not in header(folder / "coverage.csv")]
        if missing:
            errors.append(f"coverage.csv: missing columns {missing}")
        for r in cov:
            where = f"coverage.csv {r.get('endpoint')}"
            status = r.get("coverage_status", "")
            if status not in COVERAGE_STATUS:
                errors.append(f"{where}: unknown coverage_status '{status}'")
            if r.get("has_file") == "yes":
                if Path(r.get("file", "")).name not in files:
                    errors.append(f"{where}: has_file=yes but file not in folder")
            elif (
                status not in ("extracted", "renamed")
                and not r.get("coverage_reason", "").strip()
            ):
                errors.append(f"{where}: status '{status}' needs a coverage_reason")
        if run_columns and run_columns.exists():
            declared = [r["name"] for r in read(run_columns)]
            covered = {r.get("endpoint") for r in cov}
            for c in declared:
                if c not in covered:
                    errors.append(f"coverage.csv: output column '{c}' has no row")
    elif kind == "annotation" or (files and kind != "representation"):
        errors.append("annotation data files need coverage.csv")

    if has_prov:
        prov = read(folder / "provenance.csv")
        missing = [c for c in PROVENANCE if c not in header(folder / "provenance.csv")]
        if missing:
            errors.append(f"provenance.csv: missing columns {missing}")
        if not prov:
            errors.append("provenance.csv: no rows")
        for i, r in enumerate(prov, 1):
            where = f"provenance.csv row {i}"
            role = r.get("data_role", "")
            if role not in DATA_ROLES:
                errors.append(f"{where}: unknown data_role '{role}'")
            if role == "none" and not r.get("reason", "").strip():
                errors.append(f"{where}: data_role 'none' needs a reason")
            check_licence(where, r, errors, role)
            flags.update(
                licence_flags(
                    r.get("data_license", ""), r.get("data_license_basis", "")
                )
            )
            stored = Path(r.get("materialised", "")).name
            if stored and stored not in files:
                errors.append(f"{where}: materialised '{stored}' not in folder")

    spec: dict = {}
    spec_path = folder / SPEC
    if spec_path.exists():
        try:
            spec = json.loads(spec_path.read_text())
        except json.JSONDecodeError as e:
            errors.append(f"{SPEC}: not valid JSON ({e})")
    status = spec.get("status", "")
    if status and status not in RECORD_STATUS:
        flags.add(f"status '{status}' is not one of {sorted(RECORD_STATUS)}")

    # Only stored proprietary files make the folder private. A proprietary library
    # recorded as a pointer in provenance.csv stores nothing, so it stays public. So
    # does a stored proprietary file that is already public elsewhere (for example in
    # model/checkpoints/), when training_data.json says where.
    already_public = str(spec.get("proprietary_already_public", "")).strip()
    bucket = "private" if stored_proprietary and not already_public else "public"
    if stored_proprietary and already_public:
        flags.add(
            f"proprietary data stored publicly: already public in {already_public}"
        )
    if access and access.exists():
        fit = json.loads(access.read_text()).get("fit")
        if fit is None:
            flags.add("access.json has no 'fit' key yet: the upload adds it")
        elif bucket == "private" and fit != "private":
            errors.append("access.json: proprietary data but fit is not private")
        elif fit == "private" and bucket == "public":
            flags.add(
                "fit is private without proprietary data: confirm it holds "
                "confidential partner data"
            )
    return errors, sorted(flags), bucket


def resolve(
    target: Path, a: argparse.Namespace
) -> tuple[Path, Path | None, Path | None]:
    if (target / FIT).exists() or (target / RUN_COLUMNS).exists():
        return (
            target / FIT,
            Path(a.run_columns) if a.run_columns else target / RUN_COLUMNS,
            Path(a.access) if a.access else target / "access.json",
        )
    return (
        target,
        Path(a.run_columns) if a.run_columns else None,
        Path(a.access) if a.access else None,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "targets", nargs="+", help="model repo(s) or training_data folder(s)"
    )
    ap.add_argument("--run-columns", help="run_columns.csv (one target only)")
    ap.add_argument("--access", help="access.json (one target only)")
    ap.add_argument("--quiet", action="store_true", help="print failures only")
    a = ap.parse_args()
    failed = 0
    for t in a.targets:
        folder, rc, acc = resolve(Path(t), a)
        if not folder.is_dir():
            print(f"FAIL {t}: {folder} does not exist")
            failed += 1
            continue
        errors, flags, bucket = check_folder(folder, rc, acc)
        status = "FAIL" if errors else "ok"
        failed += bool(errors)
        if errors or not a.quiet:
            print(f"{status} {t}  bucket={bucket}  flags={', '.join(flags) or 'none'}")
            for e in errors:
                print(f"  - {e}")
    if len(a.targets) > 1:
        print(f"{len(a.targets) - failed}/{len(a.targets)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

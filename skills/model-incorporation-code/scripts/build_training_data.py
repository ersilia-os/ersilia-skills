"""Fill in the counts and sha256 of a model's training data record, and its README.

Reads ``training_data.json`` (the facts the user confirmed) and the files it names in
``data/``, and computes for each entry with a file: ``sha256`` (right after ``file``),
``n_rows``, ``n_positives`` for binary and binarised data, and ``n_unparseable_smiles``
when RDKit is installed. Counts are computed from the files, never typed in. A count is
added where the status needs it (extracted, renamed, stored) and updated wherever it is
already given. It also writes the one-sentence ``README.md``. Nothing else changes.

Without ``--yes`` it only prints every value it would change, with the old one.

Usage
-----
    python build_training_data.py <model-repo>          # show the changes
    python build_training_data.py <model-repo> --yes    # write them
    python build_training_data.py <model-repo> --suggest-names   # map source names

The keys and values of the record are in ersilia's JSON Schema; see
``references/training-data.md``.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

from _training_data import (
    FIT,
    RUN_COLUMNS,
    SPEC,
    STORED,
    count,
    name_candidates,
    readme_text,
    sha256,
    with_values,
    write_record,
)


def unparseable(path: Path) -> int | None:
    """Count the SMILES RDKit cannot parse; None if RDKit is not installed."""
    try:
        from rdkit import Chem, RDLogger
    except ImportError:
        return None
    RDLogger.DisableLog("rdApp.*")
    with open(path, newline="") as f:
        return sum(
            1 for r in csv.DictReader(f) if Chem.MolFromSmiles(r["smiles"]) is None
        )


def filled(entry: dict, folder: Path) -> dict:
    """Return the entry with the sha256 and counts of its file."""
    path = folder / entry["file"]
    head, rows, positives, _ = count(path)
    values = {"sha256": sha256(path)}
    needed = entry.get("status") in STORED
    if needed or "n_rows" in entry:
        values["n_rows"] = rows
    binary = entry.get("label_type") in ("binary", "binarised")
    if binary and (needed or "n_positives" in entry):
        values["n_positives"] = positives
    if "smiles" in head and (needed or "n_unparseable_smiles" in entry):
        # Parsing millions of SMILES is slow: keep the count of a file that did not change.
        if entry.get("sha256") == values["sha256"] and "n_unparseable_smiles" in entry:
            values["n_unparseable_smiles"] = entry["n_unparseable_smiles"]
        elif (n := unparseable(path)) is not None:
            values["n_unparseable_smiles"] = n
    return with_values(entry, values)


def suggest(folder: Path, columns: list[str]) -> None:
    """Print the run_columns.csv name each data file should take."""
    for p in sorted((folder / "data").glob("*.csv")):
        if p.stem in columns:
            print(f"{p.name}: ok")
            continue
        hit = [c for c in name_candidates(p.stem) if c in columns]
        print(f"{p.name}: rename to {hit[0]}.csv" if hit else f"{p.name}: no match")


def main() -> None:
    """Build the record given on the command line."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("repo", help="model repo root")
    ap.add_argument("--yes", action="store_true", help="write the changes")
    ap.add_argument("--suggest-names", action="store_true", help="print renames, stop")
    a = ap.parse_args()
    repo = Path(a.repo)
    folder = repo / FIT
    if a.suggest_names:
        with open(repo / RUN_COLUMNS, newline="") as f:
            suggest(folder, [r["name"] for r in csv.DictReader(f)])
        return
    record = json.loads((folder / SPEC).read_text(encoding="utf-8"))
    missing, changes = [], []
    for key in ("endpoints", "libraries"):
        new = []
        for i, e in enumerate(record.get(key) or []):
            if "file" in e and not (folder / e["file"]).is_file():
                missing.append(e["file"])
            elif "file" in e:
                old, e = e, filled(e, folder)
                where = f"{key}[{i}] ({e.get('name')})"
                diff = [
                    f"{where}: {k} {old.get(k, '(none)')} -> {v}"
                    for k, v in e.items()
                    if old.get(k) != v
                ]
                if not diff and list(old) != list(e):
                    diff = [f"{where}: sha256 moved right after file"]
                changes += diff
            new.append(e)
        if key in record:
            record[key] = new
    if missing:
        sys.exit(
            "Not written. Missing files:\n" + "\n".join(f"  - {m}" for m in missing)
        )
    readme = folder / "README.md"
    text = readme_text(record["eos_id"])
    if not readme.is_file() or readme.read_text() != text:
        changes.append("README.md: the one-sentence pointer to the record")
    print("\n".join(changes) or "Nothing to change.")
    if not changes or not a.yes:
        if changes:
            print("Plan only: nothing written. Run again with --yes to write it.")
        return
    write_record(folder / SPEC, record)
    readme.write_text(text)
    print(f"Written {folder / SPEC} and README.md. Now run check_training_data.py.")


if __name__ == "__main__":
    main()

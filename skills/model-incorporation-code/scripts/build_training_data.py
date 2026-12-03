"""Write the tables and README of a model's ``fit/training_data/`` folder.

Reads ``training_data.json`` (the facts the user confirmed) and the data CSVs already
in the folder, and writes ``manifest.csv``, ``coverage.csv`` (Annotation) or
``provenance.csv`` (Representation, Sampling) and ``README.md``. Row and positive
counts are computed from the files, never typed in. Data files are not changed.

Usage
-----
    python build_training_data.py <model-repo>
    python build_training_data.py <folder> --run-columns <run_columns.csv>
    python build_training_data.py <model-repo> --suggest-names   # map source names

See ``references/training-data.md`` for the ``training_data.json`` format.
"""

import argparse
import csv
import datetime
import json
import sys
from pathlib import Path

from _training_data import (
    BASIS,
    COVERAGE,
    COVERAGE_STATUS,
    MANIFEST_ANNOTATION,
    MANIFEST_REPRESENTATION,
    PROVENANCE,
    RECORD_STATUS,
    SPEC,
    bases,
    data_files,
    licence_flags,
    name_candidates,
    read,
    write,
)

FIT = "model/framework/fit/training_data"
RUN_COLUMNS = "model/framework/columns/run_columns.csv"

HEADER = [
    "This folder records the data this model was trained on, or why there is none.",
    "Nothing was re-standardised, re-split or re-binarised; SMILES are as published",
    "upstream. The licence below is the licence of the DATA, not of the model code.",
    "",
]


def count(path: Path) -> tuple[int, int, set[str]]:
    """Rows, rows with value 1, and the distinct values of a ``smiles,value`` file."""
    n = pos = 0
    values: set[str] = set()
    with open(path, newline="") as f:
        rows = csv.reader(f)
        head = next(rows, [])
        vi = head.index("value") if "value" in head else None
        for row in rows:
            if not row:
                continue
            n += 1
            if vi is not None:
                v = row[vi].strip()
                if len(values) < 50:
                    values.add(v)
                pos += v in ("1", "1.0")
    return n, pos, values


def previous_counts(folder: Path) -> dict[str, tuple[str, str]]:
    """``n_rows`` and ``n_unparseable_smiles`` of files the last build already counted.

    Only files older than ``manifest.csv`` qualify, so a changed file is parsed again.
    Rebuilding after a new approval then takes seconds instead of re-parsing millions of
    SMILES.
    """
    man = folder / "manifest.csv"
    if not man.exists():
        return {}
    built = man.stat().st_mtime
    out = {}
    for r in read(man):
        p = folder / Path(r.get("file", "")).name
        if p.exists() and p.stat().st_mtime <= built and r.get("n_unparseable_smiles"):
            out[p.name] = (r.get("n_rows", ""), r["n_unparseable_smiles"])
    return out


def unparseable(path: Path, n_rows: int, cache: dict[str, tuple[str, str]]) -> str:
    """Count SMILES RDKit cannot parse; blank if RDKit is not installed."""
    if cache.get(path.name, ("", ""))[0] == str(n_rows):
        return cache[path.name][1]
    try:
        from rdkit import Chem, RDLogger
    except ImportError:
        return ""
    RDLogger.DisableLog("rdApp.*")
    with open(path, newline="") as f:
        return str(
            sum(1 for r in csv.DictReader(f) if Chem.MolFromSmiles(r["smiles"]) is None)
        )


def status_lines(spec: dict) -> list[str]:
    status = spec.get("status", "")
    out = ["## Status", "", f"- Status: `{status}`"]
    if status in RECORD_STATUS:
        out[-1] += f" ({RECORD_STATUS[status]})"
    if spec.get("status_reason"):
        out.append(f"- Reason: {spec['status_reason']}")
    return out


def label_type(values: set[str]) -> str:
    if values <= {"0", "1", "0.0", "1.0"}:
        return "binary"
    try:
        nums = {float(v) for v in values}
    except ValueError:
        return "multiclass"
    return (
        "multiclass"
        if all(x.is_integer() for x in nums) and len(nums) < 20
        else "continuous"
    )


def licence_lines(spdx: str, source: str, basis: str) -> list[str]:
    lines = [f"- Licence of the data: `{spdx or 'not recorded'}`"]
    if source:
        lines.append(f"- Where it was read: {source}")
    if basis:
        note = "; ".join(BASIS.get(b, b) for b in bases(basis))
        lines.append(f"- Basis: `{basis}` ({note})")
    if spdx and "NOASSERTION" in spdx:
        lines.append(
            "- `NOASSERTION` means no terms could be established either way. "
            "It is not a permission."
        )
    return lines


def approvals(spec: dict) -> list[str]:
    rows = spec.get("approvals") or []
    if not rows:
        return []
    out = ["## Approvals", "", "| step | decision | by | date |", "|---|---|---|---|"]
    for a in rows:
        decision = a.get("decision", "")
        if a.get("note"):
            decision += f" ({a['note']})"
        out.append(
            f"| {a.get('gate', '')} | {decision.replace('|', '/')} "
            f"| {a.get('by', '')} | {a.get('date', '')} |"
        )
    return [*out, ""]


def suggest(folder: Path, columns: list[str]) -> None:
    for p in data_files(folder):
        if p.stem in columns:
            print(f"{p.name}: ok")
            continue
        hit = [c for c in name_candidates(p.stem) if c in columns]
        print(f"{p.name}: rename to {hit[0]}.csv" if hit else f"{p.name}: no match")


def build_annotation(folder: Path, spec: dict, columns: list[str]) -> list[str]:
    m, slug = spec["eos_id"], spec.get("slug", "")
    lic = spec.get("licence", {})
    eps = spec.get("endpoints", {})
    files = {p.stem: p for p in data_files(folder)}
    cache = previous_counts(folder)
    problems = [f"{n}.csv is not an output column" for n in files if n not in columns]
    manifest, coverage = [], []
    for col in columns:
        e = eps.get(col, spec.get("other_outputs", {}))
        stem = e.get("file", col).removesuffix(".csv")
        if stem in files:
            n, pos, values = count(files[stem])
            row = {
                "eos_id": m,
                "endpoint": col,
                "file": f"{m}/{stem}.csv",
                "n_rows": n,
                "label_type": e.get("label_type") or label_type(values),
                "n_unparseable_smiles": unparseable(files[stem], n, cache),
                "source": e.get("source", spec.get("source", "")),
                "deposit_doi": spec.get("deposit_doi", ""),
                "source_note": e.get("source_note", ""),
                "notes": e.get("notes", ""),
            }
            row["n_positives"] = pos if row["label_type"] == "binary" else ""
            for k in (
                "n_unlabelled_excluded",
                "n_sentinel_dropped",
                "n_duplicates_dropped",
            ):
                row[k] = e.get(k, 0)
            for k in ("data_license", "data_license_source", "data_license_basis"):
                row[k] = e.get(k, lic.get(k, ""))
            manifest.append(row)
            status = "extracted" if stem == col else "renamed"
            coverage.append(
                {
                    "eos_id": m,
                    "slug": slug,
                    "endpoint": col,
                    "coverage_status": status,
                    "has_file": "yes",
                    "file": f"{m}/{stem}.csv",
                    "n_rows": n,
                    "coverage_reason": e.get("reason", ""),
                }
            )
        else:
            status = e.get("status", "")
            if status not in COVERAGE_STATUS or not e.get("reason"):
                problems.append(f"{col}: no file, and no status + reason in {SPEC}")
            coverage.append(
                {
                    "eos_id": m,
                    "slug": slug,
                    "endpoint": col,
                    "coverage_status": status,
                    "has_file": "no",
                    "file": "",
                    "n_rows": "",
                    "coverage_reason": e.get("reason", ""),
                }
            )
    if problems:
        return problems
    if manifest:
        write(folder / "manifest.csv", manifest, MANIFEST_ANNOTATION)
    write(folder / "coverage.csv", coverage, COVERAGE)

    out = [f"# Training data: {m} ({slug})", "", *HEADER, *status_lines(spec)]
    out += [f"- Task: {spec.get('task', 'Annotation')} / {spec.get('subtask', '')}", ""]
    urls = spec.get("source_url") or []
    if spec.get("data_source") or urls or spec.get("deposit_doi"):
        out += ["## Source", ""]
        if spec.get("data_source"):
            out.append(f"- Data source: {spec['data_source']}")
        out += [f"- Retrieved from: `{u}`" for u in urls]
        if spec.get("deposit_doi"):
            out.append(f"- Deposit: {spec['deposit_doi']}")
        out.append("")
    if any(lic.values()):
        out += ["## Licence", ""]
        out += licence_lines(
            lic.get("data_license", ""),
            lic.get("data_license_source", ""),
            lic.get("data_license_basis", ""),
        )
        out.append("")
    if manifest:
        out += ["## Files", ""]
        if spec.get("ml_task"):
            out.append(f"- ML task: {spec['ml_task']}")
        if spec.get("threshold"):
            out.append(f"- Threshold: {spec['threshold']}")
        out += [
            f"- {len(manifest)} files, {sum(r['n_rows'] for r in manifest)} rows",
            "",
            (
                "Each file has two columns: `smiles` and `value` (`0`/`1` for "
                "classification, a real number for regression)."
            ),
            "",
            "| file | rows | positives | label | licence |",
            "|---|---|---|---|---|",
        ]
        for r in manifest:
            out.append(
                f"| `{Path(r['file']).name}` | {r['n_rows']} | {r['n_positives']} "
                f"| {r['label_type']} | `{r['data_license']}` |"
            )
        out += ["", "Per-file source and licence trail: `manifest.csv`.", ""]
    gaps = [c for c in coverage if c["has_file"] != "yes"]
    if gaps:
        out += ["## Outputs without a file", "", "| output | status | reason |"]
        out.append("|---|---|---|")
        for g in gaps:
            reason = g["coverage_reason"].replace("|", "/")
            out.append(f"| `{g['endpoint']}` | {g['coverage_status']} | {reason} |")
        out += ["", "All outputs: `coverage.csv`.", ""]
    if spec.get("caveat"):
        out += ["## Caveats", "", spec["caveat"], ""]
    out += approvals(spec)
    (folder / "README.md").write_text("\n".join(out))
    return []


def build_representation(folder: Path, spec: dict) -> list[str]:
    m, slug = spec["eos_id"], spec.get("slug", "")
    deps = spec.get("dependencies") or []
    if not deps:
        return [f"{SPEC}: Representation/Sampling needs at least one dependency"]
    files = {p.name: p for p in data_files(folder)}
    cache = previous_counts(folder)
    prov, manifest, problems = [], [], []
    for d in deps:
        row = {k: d.get(k, "") for k in PROVENANCE}
        row.update(
            eos_id=m,
            slug=slug,
            task=spec.get("task", ""),
            subtask=spec.get("subtask", ""),
        )
        name = Path(d.get("file", "")).name
        if name:
            if name not in files:
                problems.append(f"{name}: named in {SPEC} but not in the folder")
                continue
            n, pos, _ = count(files[name])
            with open(files[name], newline="") as f:
                content = ",".join(next(csv.reader(f), []))
            row["materialised"] = f"{m}/{name}"
            manifest.append(
                {
                    "eos_id": m,
                    "file": f"{m}/{name}",
                    "n_rows": n,
                    "n_positives": pos if "value" in content else "",
                    "content": content,
                    "n_unparseable_smiles": (
                        unparseable(files[name], n, cache)
                        if "smiles" in content.split(",")
                        else ""
                    ),
                    "data_role": d.get("data_role", ""),
                    "dataset": d.get("dataset", ""),
                    "source": d.get("file_source") or d.get("source_url", ""),
                    "data_license": d.get("data_license", ""),
                    "data_license_source": d.get("data_license_source", ""),
                    "data_license_basis": d.get("data_license_basis", ""),
                    "notes": d.get("file_notes", ""),
                }
            )
        prov.append(row)
    stored = {Path(r["file"]).name for r in manifest}
    problems += [
        f"{n}: in the folder but no dependency names it"
        for n in files
        if n not in stored
    ]
    if problems:
        return problems
    if manifest:
        write(folder / "manifest.csv", manifest, MANIFEST_REPRESENTATION)
    write(folder / "provenance.csv", prov, PROVENANCE)

    out = [f"# Training data: {m} ({slug})", "", *HEADER]
    if spec.get("status"):
        out += status_lines(spec)
        out += [f"- Task: {spec.get('task', '')} / {spec.get('subtask', '')}", ""]
    else:
        out += [f"Task: {spec.get('task', '')} / {spec.get('subtask', '')}", ""]
    out += ["## Data dependencies", ""]
    for i, r in enumerate(prov, 1):
        out += [
            f"### {i}. `{r['data_role']}`"
            + (f": {r['dataset']}" if r["dataset"] else ""),
            "",
        ]
        for label, key in [
            ("Version", "dataset_version"),
            ("Size", "n_compounds"),
            ("Labels", "label_kind"),
            ("Source", "source_url"),
        ]:
            if r[key]:
                out.append(f"- {label}: {r[key]}")
        if r["data_license"] or r["data_license_basis"] not in ("", "not-applicable"):
            out += licence_lines(
                r["data_license"], r["data_license_source"], r["data_license_basis"]
            )
        if r["materialised"]:
            out.append(f"- Stored here: `{Path(r['materialised']).name}`")
        else:
            why = f" ({r['materialisable']})" if r["materialisable"] else ""
            out.append(f"- Stored here: no{why}")
        for label, key in [
            ("Why", "reason"),
            ("Notes", "notes"),
            ("Confidence", "confidence"),
        ]:
            if r[key]:
                out.append(f"- {label}: {r[key]}")
        out.append("")
    if manifest:
        out += [
            "## Files",
            "",
            "| file | rows | content | licence |",
            "|---|---|---|---|",
        ]
        for f in manifest:
            out.append(
                f"| `{Path(f['file']).name}` | {f['n_rows']} | `{f['content']}` "
                f"| `{f['data_license']}` |"
            )
        out += ["", "Per-file source and licence trail: `manifest.csv`.", ""]
    out += ["All dependencies: `provenance.csv`.", ""]
    if spec.get("caveat"):
        out += ["## Caveats", "", spec["caveat"], ""]
    out += approvals(spec)
    (folder / "README.md").write_text("\n".join(out))
    return []


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("target", help="model repo or training_data folder")
    ap.add_argument("--run-columns", help="run_columns.csv (Annotation)")
    ap.add_argument(
        "--suggest-names", action="store_true", help="print renames and stop"
    )
    a = ap.parse_args()
    t = Path(a.target)
    folder = t / FIT if (t / RUN_COLUMNS).exists() else t
    rc = Path(a.run_columns) if a.run_columns else t / RUN_COLUMNS
    columns = [r["name"] for r in read(rc)] if rc.exists() else []
    if a.suggest_names:
        suggest(folder, columns)
        return
    spec = json.loads((folder / SPEC).read_text())
    task = spec.get("task", "")
    if task == "Annotation":
        if not columns:
            sys.exit("Annotation needs run_columns.csv (--run-columns)")
        problems = build_annotation(folder, spec, columns)
    elif task in ("Representation", "Sampling"):
        problems = build_representation(folder, spec)
    else:
        sys.exit(f"{SPEC}: task must be Annotation, Representation or Sampling")
    if problems:
        print("Not written. Fix these first:")
        print("\n".join(f"  - {p}" for p in problems))
        sys.exit(1)
    flags = set()
    for k in ("manifest.csv", "provenance.csv"):
        if (folder / k).exists():
            for r in read(folder / k):
                flags.update(licence_flags(r["data_license"], r["data_license_basis"]))
    print(
        f"Written {folder} on {datetime.datetime.now(tz=datetime.UTC).date()}. Flags: {', '.join(sorted(flags)) or 'none'}"
    )


if __name__ == "__main__":
    main()

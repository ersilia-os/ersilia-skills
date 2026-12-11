"""Write ``training_data.json`` for a record from the October 2026 collection.

Records uploaded on 30 November 2026 have a README and tables but no
``training_data.json``, so ``build_training_data.py`` cannot rebuild them. This script
reads the README and the tables and writes the JSON the builder needs. It copies what
is there and decides nothing: statuses, licences and reasons are kept as recorded,
even when they are outside the current vocabulary. The check reports those.

Two things are added that the October records lack:

- ``status`` for Representation and Sampling records, derived from ``provenance.csv``
  by a fixed rule and marked in ``migration.status_rule``, so a reviewer can tell it
  apart from a confirmed status.
- ``migration``: what the builder does not use but should not be lost, such as the
  original file and endpoint names kept in ``original_file`` and
  ``original_endpoint``.

A record that already has ``training_data.json`` is never rewritten: its approvals and
confirmed facts stay. If that JSON has no ``status`` (Representation and Sampling
records built before 3 December 2026), only ``status`` and ``migration.status_rule``
are added, by the same rule.

Usage
-----
    python migrate_training_data.py <model-repo>
    python migrate_training_data.py <folder>
"""

import argparse
import json
import re
import sys
from pathlib import Path

from _training_data import PROVENANCE, SPEC, read

FIT = "model/framework/fit/training_data"
LICENCE_KEYS = ("data_license", "data_license_source", "data_license_basis")
ENDPOINT_KEYS = (
    "source",
    "source_note",
    "notes",
    "label_type",
    "n_unlabelled_excluded",
    "n_sentinel_dropped",
    "n_duplicates_dropped",
    *LICENCE_KEYS,
)


def sections(text: str) -> dict[str, str]:
    """README body split by ``## `` heading; the text before the first is ``""``."""
    out: dict[str, str] = {}
    name = ""
    for line in text.splitlines():
        if line.startswith("## "):
            name = line[3:].strip()
            out[name] = ""
        else:
            out[name] = out.get(name, "") + line + "\n"
    return out


def bullet(block: str, key: str) -> str:
    """Value of the first ``- key: value`` line, without backticks or a gloss."""
    for line in block.splitlines():
        if line.startswith(f"- {key}:"):
            value = line.split(":", 1)[1].strip()
            tick = re.fullmatch(r"`([^`]*)`(?: \(.*\))?", value)
            return tick.group(1) if tick else value
    return ""


def bullets(block: str, key: str) -> list[str]:
    return [
        line.split(":", 1)[1].strip().strip("`")
        for line in block.splitlines()
        if line.startswith(f"- {key}:")
    ]


def task_line(readme: str) -> tuple[str, str]:
    m = re.search(r"^-? ?Task: ([^/\n]+?) / (.+)$", readme, re.MULTILINE)
    return (m.group(1).strip(), m.group(2).strip()) if m else ("", "")


def representation_status(prov: list[dict]) -> tuple[str, str]:
    """Record status for a Representation/Sampling record, and the rule that gave it."""
    roles = [r for r in prov if r.get("data_role") != "none"]
    if not roles:
        return "no_training_set", "every dependency has data_role none"
    stored = [r for r in roles if r.get("materialised", "").strip()]
    if len(stored) == len(roles):
        return "extracted", "every data dependency is stored"
    if stored:
        return "partial", "some data dependencies are stored, others are not"
    pointers = [
        r for r in roles if r.get("materialisable", "").lower().startswith("yes")
    ]
    if len(pointers) == len(roles):
        return "pointers_only", "nothing stored; every dependency is a public pointer"
    return (
        "pointers_only",
        (
            "nothing stored; at least one dependency is marked not materialisable: "
            "check whether 'unreleased' or 'confidential' fits better"
        ),
    )


def migrate(folder: Path) -> dict:
    readme = (folder / "README.md").read_text()
    parts = sections(readme)
    title = re.match(r"# Training data: (\S+) \((.*)\)", readme)
    if not title:
        raise ValueError("README.md has no '# Training data: <id> (<slug>)' title")
    eos_id, slug = title.group(1), title.group(2)
    task, subtask = task_line(readme)
    spec: dict = {"eos_id": eos_id, "slug": slug, "task": task, "subtask": subtask}
    migration: dict = {"from": "October 2026 collection record (README and tables)"}
    collected = re.search(r"training-data collection \(([^)]+)\)", readme)
    if collected:
        migration["collected"] = collected.group(1)
    status = parts.get("Status", "")
    lic = parts.get("Licence", "")
    files = parts.get("Files", "")
    source = parts.get("Source", "")
    caveat = parts.get("Caveats", "").strip()

    if task == "Annotation":
        spec.update(
            status=bullet(status, "Status"),
            status_reason=bullet(status, "Reason"),
            data_source=bullet(source, "Data source"),
            source_url=bullets(source, "Retrieved from"),
            deposit_doi=bullet(source, "Deposit"),
            ml_task=bullet(files, "ML task"),
            threshold=bullet(files, "Threshold"),
            caveat=caveat,
            licence={
                "data_license": bullet(lic, "Licence of the data"),
                "data_license_source": bullet(lic, "Where it was read"),
                "data_license_basis": bullet(lic, "Basis"),
            },
        )
        manifest = (
            {r["endpoint"]: r for r in read(folder / "manifest.csv")}
            if (folder / "manifest.csv").exists()
            else {}
        )
        endpoints: dict = {}
        tables: dict = {}
        original: dict = {}
        for c in read(folder / "coverage.csv"):
            col = c["endpoint"]
            e: dict = {}
            if c.get("coverage_status") == "source_table":
                m = manifest.get(col, {})
                e.update({k: m[k] for k in ENDPOINT_KEYS if k in m})
                e["reason"] = c.get("coverage_reason", "")
                tables[col] = e
                continue
            if c.get("has_file") == "yes":
                stem = Path(c["file"]).stem
                if stem != col:
                    e["file"] = f"{stem}.csv"
                m = manifest.get(col, {})
                e.update({k: m[k] for k in ENDPOINT_KEYS if k in m})
                if not spec["deposit_doi"] and m.get("deposit_doi"):
                    spec["deposit_doi"] = m["deposit_doi"]
                if m.get("original_file"):
                    original.setdefault(col, {})["file"] = m["original_file"]
            else:
                e["status"] = c.get("coverage_status", "")
                if c.get("file"):
                    e["fit_file"] = Path(c["file"]).name
            if c.get("coverage_reason"):
                e["reason"] = c["coverage_reason"]
            if c.get("original_endpoint") and c["original_endpoint"] != col:
                original.setdefault(col, {})["endpoint"] = c["original_endpoint"]
            endpoints[col] = e
        spec["endpoints"] = endpoints
        if tables:
            spec["source_tables"] = tables
        if original:
            migration["original_names"] = original
    elif task in ("Representation", "Sampling"):
        prov = read(folder / "provenance.csv")
        manifest = (
            {Path(r["file"]).name: r for r in read(folder / "manifest.csv")}
            if (folder / "manifest.csv").exists()
            else {}
        )
        deps = []
        skip = {"eos_id", "slug", "task", "subtask", "materialised"}
        for r in prov:
            d = {k: r.get(k, "") for k in PROVENANCE if k not in skip}
            name = Path(r.get("materialised", "")).name
            if name:
                d["file"] = name
                m = manifest.get(name, {})
                if m.get("source") and m["source"] != d.get("source_url"):
                    d["file_source"] = m["source"]
                if m.get("notes"):
                    d["file_notes"] = m["notes"]
            deps.append(d)
        spec["dependencies"] = deps
        if bullet(status, "Status"):
            spec["status"] = bullet(status, "Status")
            spec["status_reason"] = bullet(status, "Reason")
        else:
            spec["status"], rule = representation_status(prov)
            migration["status_rule"] = rule
        spec["caveat"] = caveat
    else:
        raise ValueError(f"unknown task '{task}' in README.md")
    spec["migration"] = migration
    return spec


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "targets", nargs="+", help="model repo(s) or training_data folder(s)"
    )
    a = ap.parse_args()
    failed = 0
    for t in a.targets:
        folder = Path(t) / FIT if (Path(t) / FIT).is_dir() else Path(t)
        out = folder / SPEC
        if out.exists():
            spec = json.loads(out.read_text())
            if spec.get("status"):
                print(f"skip {t}: {SPEC} exists with status {spec['status']}")
                continue
            if spec.get("task") not in ("Representation", "Sampling"):
                print(f"FAIL {t}: {SPEC} has no status; set it by hand")
                failed += 1
                continue
            status, rule = representation_status(read(folder / "provenance.csv"))
            # Keep the key order readable: status before approvals, if any.
            approvals = spec.pop("approvals", None)
            spec["status"] = status
            if approvals is not None:
                spec["approvals"] = approvals
            spec.setdefault("migration", {})["status_rule"] = rule
            out.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
            print(f"ok {t}: status {status} added (derived: {rule})")
            continue
        try:
            spec = migrate(folder)
        except (ValueError, FileNotFoundError, KeyError) as e:
            print(f"FAIL {t}: {e}")
            failed += 1
            continue
        out.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
        rule = spec["migration"].get("status_rule")
        print(
            f"ok {t}: status {spec.get('status')}"
            + (f" (derived: {rule})" if rule else "")
        )
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

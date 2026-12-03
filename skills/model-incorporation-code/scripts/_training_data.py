"""Shared vocabulary and helpers for the training-data scripts.

The vocabularies here are the ones used by the 218 bundles written to eosvc on
30 November 2026. Change them only together with ``references/training-data.md``.
"""

import csv
import re
import sys
from pathlib import Path

csv.field_size_limit(sys.maxsize)

TABLES = ("manifest.csv", "coverage.csv", "provenance.csv")
SPEC = "training_data.json"

MANIFEST_ANNOTATION = [
    "eos_id",
    "endpoint",
    "file",
    "n_rows",
    "n_positives",
    "label_type",
    "n_unparseable_smiles",
    "n_unlabelled_excluded",
    "n_sentinel_dropped",
    "n_duplicates_dropped",
    "source",
    "data_license",
    "data_license_source",
    "data_license_basis",
    "deposit_doi",
    "source_note",
    "notes",
]
MANIFEST_REPRESENTATION = [
    "eos_id",
    "file",
    "n_rows",
    "n_positives",
    "content",
    "n_unparseable_smiles",
    "data_role",
    "dataset",
    "source",
    "data_license",
    "data_license_source",
    "data_license_basis",
    "notes",
]
COVERAGE = [
    "eos_id",
    "slug",
    "endpoint",
    "coverage_status",
    "has_file",
    "file",
    "n_rows",
    "coverage_reason",
]
PROVENANCE = [
    "eos_id",
    "slug",
    "task",
    "subtask",
    "data_role",
    "dataset",
    "dataset_version",
    "n_compounds",
    "label_kind",
    "source_url",
    "data_license",
    "data_license_source",
    "data_license_basis",
    "materialisable",
    "materialised",
    "reason",
    "confidence",
    "evidence",
    "notes",
]

BASIS = {
    "database-terms": "terms of use of the source database",
    "paper-license": "licence of the article whose supplement holds the data",
    "deposit-metadata": "licence field of the data deposit (Zenodo, figshare...)",
    "repo-license": (
        "LICENSE file of a GitHub repository hosting a copy of the data. This is "
        "a code licence, so it is a weak basis for the data licence"
    ),
    "inferred": "inferred, not stated by the data owner",
    "unrecorded": "no licence statement was found",
    "not-applicable": "no data dependency",
}

# Endpoint statuses in coverage.csv. Every one except extracted/renamed needs a reason.
COVERAGE_STATUS = {
    "extracted": "a file exists under exactly this name",
    "renamed": "a file exists under a different name (recorded in `file`)",
    "shared_fit": "several outputs are served by one training table already held",
    "auxiliary": "uncertainty, applicability or a second head of a fit already held",
    "derived": "computed at run time from other outputs; never fitted",
    "no_training_set": "rule-based or deterministic; nothing was fitted",
    "confidential": "the data owner withholds it",
    "unreleased": "fitted on data the authors never published",
    "shape_mismatch": "the model's task is not one value per molecule",
    "source_table": "a training table named after the source, serving declared outputs",
    "missing": "should exist and does not",
}

# Top-level ``status`` of training_data.json, shown in the README. Unknown values are
# flagged, not refused.
RECORD_STATUS = {
    "extracted": "training data stored here",
    "partial": "some outputs or dependencies stored, others recorded without a file",
    "pointers_only": "public data recorded as pointers; nothing stored",
    "no_training_set": "rule-based or deterministic; nothing was fitted",
    "unreleased": "fitted on data the authors never published",
    "confidential": "the data owner withholds it",
    "shape_mismatch": "the model's task is not one value per molecule",
}

DATA_ROLES = {
    "none": "nothing fitted; a deterministic calculation or string conversion",
    "self-supervised-pretraining": "learned from an unlabelled molecule corpus",
    "supervised-pretraining": "learned from labelled data",
    "reference-set": (
        "library a projection, imputer or landmark set was fitted on, or tables of "
        "statistics shipped with the model (valences, vocabularies)"
    ),
    "search-library": "database queried at run time",
    "generative-training": "corpus a generator learned from",
    "fragment-library": "fragment or building-block library the model draws from",
}

PROPRIETARY = re.compile(r"LicenseRef-Proprietary", re.IGNORECASE)
NON_COMMERCIAL = re.compile(r"-NC(-|\b)|NonCommercial|AuthorChoice-NC", re.IGNORECASE)
NO_DERIVATIVES = re.compile(r"-ND(-|\b)|NoDerivatives", re.IGNORECASE)
LOCAL_PATH = re.compile(r"(?<![\w.\-])(/Users/|/home/|[A-Z]:\\Users)")


def read(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def header(path: Path) -> list[str]:
    with open(path, newline="") as f:
        return next(csv.reader(f), [])


def write(path: Path, rows: list[dict], fields: list[str]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def data_files(folder: Path) -> list[Path]:
    return sorted(
        p for p in folder.glob("*.csv") if p.name not in TABLES and p.name != SPEC
    )


def bases(text: str) -> list[str]:
    return [b.strip() for b in re.split(r"[;,]", text or "") if b.strip()]


def licence_flags(licence: str, basis: str) -> list[str]:
    flags = []
    if PROPRIETARY.search(licence or ""):
        flags.append("proprietary")
    if NON_COMMERCIAL.search(licence or ""):
        flags.append("non-commercial")
    if NO_DERIVATIVES.search(licence or ""):
        flags.append("no-derivatives")
    if "NOASSERTION" in (licence or ""):
        flags.append("NOASSERTION")
    if "repo-license" in bases(basis):
        flags.append("repo-license basis (weak)")
    return flags


def name_candidates(name: str) -> list[str]:
    """Run-column names a source endpoint name may correspond to, best first."""
    low = name.lower()
    return [low, re.sub(r"_proba(bility)?(?=_|$)", "_rank", low), low + "_rank"]

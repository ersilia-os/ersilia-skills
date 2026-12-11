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

# Top-level ``status`` of training_data.json, shown in the README. The builder and the
# check refuse any other value.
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

# SPDX identifiers seen in Hub records or likely for data. A licence outside this list is
# flagged, not refused: check its spelling at https://spdx.org/licenses/ or name custom
# terms LicenseRef-<Source>-<Terms>.
SPDX_IDS = {
    "0BSD",
    "AFL-3.0",
    "AGPL-3.0-only",
    "AGPL-3.0-or-later",
    "Apache-2.0",
    "Artistic-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "BSD-4-Clause",
    "BSL-1.0",
    "CC-BY-1.0",
    "CC-BY-2.0",
    "CC-BY-2.5",
    "CC-BY-3.0",
    "CC-BY-4.0",
    "CC-BY-NC-2.0",
    "CC-BY-NC-2.5",
    "CC-BY-NC-3.0",
    "CC-BY-NC-4.0",
    "CC-BY-NC-ND-3.0",
    "CC-BY-NC-ND-4.0",
    "CC-BY-NC-SA-3.0",
    "CC-BY-NC-SA-4.0",
    "CC-BY-ND-3.0",
    "CC-BY-ND-4.0",
    "CC-BY-SA-2.0",
    "CC-BY-SA-2.5",
    "CC-BY-SA-3.0",
    "CC-BY-SA-4.0",
    "CC-PDDC",
    "CC0-1.0",
    "CDLA-Permissive-1.0",
    "CDLA-Permissive-2.0",
    "CDLA-Sharing-1.0",
    "EPL-2.0",
    "EUPL-1.2",
    "GPL-2.0-only",
    "GPL-2.0-or-later",
    "GPL-3.0-only",
    "GPL-3.0-or-later",
    "ISC",
    "LGPL-2.1-only",
    "LGPL-2.1-or-later",
    "LGPL-3.0-only",
    "LGPL-3.0-or-later",
    "MIT",
    "MPL-2.0",
    "ODbL-1.0",
    "ODC-By-1.0",
    "OGL-UK-3.0",
    "PDDL-1.0",
    "Unlicense",
    "Zlib",
}
SPDX_TOKEN = re.compile(r"\(|\)|[A-Za-z0-9.+:\-]+|\S")
LICENSE_REF = re.compile(r"(DocumentRef-[A-Za-z0-9.\-]+:)?LicenseRef-[A-Za-z0-9.\-]+")
SPDX_ID = re.compile(
    r"[A-Za-z0-9.+\-]+|(DocumentRef-[A-Za-z0-9.\-]+:)?LicenseRef-[A-Za-z0-9.\-]+"
)


def licence_problems(expr: str) -> tuple[list[str], list[str]]:
    """Syntax errors and unknown identifiers of an SPDX licence expression.

    Parameters
    ----------
    expr : str
        The licence as recorded, for example ``CC-BY-SA-3.0 AND NOASSERTION``.

    Returns
    -------
    tuple of list of str
        Errors (the expression does not parse: ``;`` or ``,`` instead of ``AND``,
        unbalanced brackets, a missing operator, an operator not in upper case) and
        licence identifiers that are neither in ``SPDX_IDS`` nor ``LicenseRef-…`` nor
        ``NOASSERTION``. Exception names after ``WITH`` are not reported as unknown.
    """
    errors: list[str] = []
    unknown: list[str] = []
    tokens = SPDX_TOKEN.findall(expr.strip())
    if not tokens:
        return ["empty licence"], []
    depth = 0
    # What the next token may be: a licence (or "("), an exception name after WITH,
    # or an operator (or ")") after a licence, an exception or a ")".
    expect = "licence"
    after_exception = False
    for tok in tokens:
        if tok in ("and", "or", "with"):
            errors.append(f"write the operator '{tok}' in upper case ({tok.upper()})")
            tok = tok.upper()
        if tok == "(":
            if expect != "licence":
                errors.append("'(' must follow AND, OR or another '('")
            depth += 1
            expect = "licence"
        elif tok == ")":
            depth -= 1
            if expect != "operator" or depth < 0:
                errors.append("misplaced ')'")
            expect = "operator"
            after_exception = False
        elif tok in ("AND", "OR"):
            if expect != "operator":
                errors.append(f"'{tok}' without a licence before it")
            expect = "licence"
            after_exception = False
        elif tok == "WITH":
            if expect != "operator" or after_exception:
                errors.append("'WITH' must follow a single licence identifier")
            expect = "exception"
        elif SPDX_ID.fullmatch(tok):
            if expect == "exception":
                expect, after_exception = "operator", True
                continue
            if expect != "licence":
                errors.append(f"'{tok}' follows a licence with no AND or OR")
            expect = "operator"
            if tok.startswith(
                ("LicenseRef-", "DocumentRef-")
            ) and not LICENSE_REF.fullmatch(tok):
                errors.append(f"'{tok}' is not a complete LicenseRef-<name>")
                continue
            if not (tok in SPDX_IDS or tok == "NOASSERTION" or "LicenseRef-" in tok):
                unknown.append(tok)
        else:
            errors.append(f"'{tok}' is not allowed; join licences with AND or OR")
            expect = "licence"
    if depth > 0:
        errors.append("unclosed '('")
    if expect != "operator" and not errors:
        errors.append("ends with an operator")
    return sorted(set(errors)), unknown


def readme_status(readme: str) -> str:
    """The record status shown in a README (``- Status: `x```), or ``""``."""
    m = re.search(r"^- Status: `([^`]*)`", readme, re.MULTILINE)
    return m.group(1) if m else ""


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

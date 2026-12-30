"""Shared helpers for the training-data scripts.

The record is ``model/framework/fit/training_data/training_data.json``, kept in git.
Its data files are in ``training_data/data/`` and a one-sentence ``README.md`` sits next
to it; both are stored with eosvc. The keys and values of the record are defined only
in ersilia's JSON Schema (``ersilia/hub/content/metadata/training_data.schema.json``),
which ``load_checker`` loads together with ersilia's checker. Nothing here repeats them.
"""

import csv
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
import urllib.request
from pathlib import Path
from types import ModuleType

csv.field_size_limit(sys.maxsize)

FIT = "model/framework/fit/training_data"
RUN_COLUMNS = "model/framework/columns/run_columns.csv"
SPEC = "training_data.json"
CHECKER_URL = (
    "https://raw.githubusercontent.com/ersilia-os/ersilia/master/ersilia/hub/content/"
)
# The decision of 30 December 2026: fit/ stays in eosvc except the record.
GITIGNORE_BLOCK = [
    "#eosvc managed",
    "model/framework/fit/*",
    "!model/framework/fit/training_data/",
    "model/framework/fit/training_data/*",
    "!model/framework/fit/training_data/training_data.json",
]
# Statuses whose entries must give n_rows, so the builder adds it when it is missing.
STORED = ("extracted", "renamed", "stored")

PROPRIETARY = re.compile(r"LicenseRef-Proprietary", re.IGNORECASE)
NON_COMMERCIAL = re.compile(r"-NC(-|\b)|NonCommercial|AuthorChoice-NC", re.IGNORECASE)
NO_DERIVATIVES = re.compile(r"-ND(-|\b)|NoDerivatives", re.IGNORECASE)
LOCAL_PATH = re.compile(r"(?<![\w.\-])(/Users/|/home/|[A-Z]:\\Users)")

# SPDX identifiers seen in Hub records or likely for data. The schema checks only the
# shape of data_license, so an identifier outside this list is flagged, not refused:
# check its spelling at https://spdx.org/licenses/.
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


def load_checker(path: str | Path | None = None) -> ModuleType:
    """Load ersilia's ``training_data`` module, which holds the schema and the rules.

    Parameters
    ----------
    path : str or Path, optional
        A local ``training_data.py``, with the schema in ``metadata/`` next to it, or an
        ersilia checkout that holds it. By default the module of the installed ersilia
        package is used, or else the one on ersilia's master branch on GitHub.

    Returns
    -------
    ModuleType
        The module; ``check_training_data(record)`` returns a list of problems.

    Raises
    ------
    SystemExit
        If the module is not installed and cannot be downloaded.
    """
    if path is not None and Path(path).is_dir():
        path = Path(path) / "ersilia" / "hub" / "content" / "training_data.py"
    if path is None:
        # find_spec locates the package without importing it: importing ersilia needs
        # all its dependencies and writes ~/eos.
        spec = importlib.util.find_spec("ersilia")
        if spec and spec.submodule_search_locations:
            local = Path(next(iter(spec.submodule_search_locations)))
            local = local / "hub" / "content" / "training_data.py"
            path = local if local.exists() else None
    if path is None:
        folder = Path(tempfile.mkdtemp(prefix="training_data_checker_"))
        (folder / "metadata").mkdir()
        for name in ("training_data.py", "metadata/training_data.schema.json"):
            try:
                with urllib.request.urlopen(CHECKER_URL + name, timeout=60) as r:
                    (folder / name).write_bytes(r.read())
            except OSError as e:
                sys.exit(
                    f"Could not get ersilia's checker from {CHECKER_URL + name} ({e}). "
                    "Install an ersilia release that has it, or pass --checker "
                    "<ersilia checkout>"
                )
        path = folder / "training_data.py"
    spec = importlib.util.spec_from_file_location("ersilia_training_data", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.LOADED_FROM = str(path)
    return module


def readme_text(eos_id: str) -> str:
    """Return the one-sentence ``README.md`` stored in eosvc next to the data files."""
    return (
        f"The training data record of {eos_id} is {FIT}/{SPEC} in its GitHub "
        f"repository, https://github.com/ersilia-os/{eos_id}.\n"
    )


def sha256(path: Path) -> str:
    """Return the lowercase hex sha256 of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def count(path: Path) -> tuple[list[str], int, int, int]:
    """Return the header, the data rows, and the rows whose ``value`` is 1 or not 0/1.

    Rows are records, not lines: a quoted field may hold a line break.
    """
    rows = positives = other = 0
    with open(path, newline="") as f:
        reader = csv.reader(f)
        head = next(reader, [])
        vi = head.index("value") if "value" in head else None
        for row in reader:
            if not row:
                continue
            rows += 1
            if vi is not None and vi < len(row):
                value = row[vi].strip()
                positives += value in ("1", "1.0")
                other += value not in ("0", "1", "0.0", "1.0")
    return head, rows, positives, other


def entries(record: dict) -> list[tuple[str, dict]]:
    """Return ``(where, entry)`` for every endpoint and library, named as the checker does."""
    out = []
    for key in ("endpoints", "libraries"):
        items = record.get(key)
        for i, e in enumerate(items if isinstance(items, list) else []):
            if isinstance(e, dict):
                out.append((f"{key}[{i}] ({e.get('name', '?')})", e))
    return out


def with_values(entry: dict, values: dict) -> dict:
    """Return the entry with ``values`` set, and ``sha256`` right after ``file``.

    Keys already in the entry keep their place. Other new keys follow ``sha256``.
    """
    out = {}
    for k, v in entry.items():
        if k == "sha256" and "sha256" in values:
            continue
        out[k] = values.get(k, v)
        if k == "file":
            for nk, nv in values.items():
                if nk == "sha256" or nk not in entry:
                    out[nk] = nv
    return out


def write_record(path: Path, record: dict) -> None:
    """Write the record as the Hub records are formatted (2 spaces, UTF-8)."""
    path.write_text(
        json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def add_sha256(folder: Path, record: dict) -> tuple[dict, list[str], list[str]]:
    """Return a copy of the record with the sha256 of each data file where it is missing.

    A recorded sha256 is never replaced: if it differs from the file, the file changed
    after the record was written and reviewed, so it is reported instead. An entry whose
    file is missing is left alone, for the check to report. Nothing is written.

    Returns
    -------
    tuple of (dict, list of str, list of str)
        The new record, the files whose sha256 was added, and the files that changed.
    """
    new = json.loads(json.dumps(record))  # a deep copy that keeps the key order
    added, changed = [], []
    for key in ("endpoints", "libraries"):
        items = new.get(key)
        for i, e in enumerate(items if isinstance(items, list) else []):
            f = e.get("file") if isinstance(e, dict) else None
            if not isinstance(f, str) or not (folder / f).is_file():
                continue
            where, digest = f"{key}[{i}] ({e.get('name', '?')})", sha256(folder / f)
            if "sha256" not in e:
                items[i] = with_values(e, {"sha256": digest})
                added.append(f"{where}: sha256 of {f}")
            elif e["sha256"] != digest:
                changed.append(
                    f"{where}: {f} changed after its sha256 was written (record "
                    f"{str(e['sha256'])[:12]}..., file {digest[:12]}...). Check the "
                    "file, run build_training_data.py and review the record again"
                )
    return new, added, changed


def licence_flags(licence: str, basis: str) -> list[str]:
    """Return the flags a reviewer must see for one licence; they are never errors."""
    flags = []
    if PROPRIETARY.search(licence or ""):
        flags.append("proprietary")
    if NON_COMMERCIAL.search(licence or ""):
        flags.append("non-commercial")
    if NO_DERIVATIVES.search(licence or ""):
        flags.append("no-derivatives")
    if "NOASSERTION" in (licence or ""):
        flags.append("NOASSERTION")
    if basis == "repo-license":
        flags.append("repo-license basis (weak)")
    tokens = [t for t in re.split(r"[\s()]+", licence or "") if t]
    for before, tok in zip(["", *tokens], tokens, strict=False):
        known = tok in SPDX_IDS or tok in ("AND", "OR", "WITH", "NOASSERTION")
        # A name after WITH is an exception, not a licence.
        if (
            not known
            and before != "WITH"
            and not tok.startswith(("LicenseRef-", "DocumentRef-"))
        ):
            flags.append(f"licence id '{tok}' is not a known SPDX id")
    return flags


def name_candidates(name: str) -> list[str]:
    """Return the run-column names a source endpoint name may match, best first."""
    low = name.lower()
    return [low, re.sub(r"_proba(bility)?(?=_|$)", "_rank", low), low + "_rank"]

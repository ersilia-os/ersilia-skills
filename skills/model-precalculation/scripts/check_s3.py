"""Check eosframes and eosquality outputs in S3 against the Airtable statuses.

Both tools keep one file per snapshot in the ``eosvc-public`` bucket, computed
on the reference library (``ersilia_reference_library_v0`` = reference_library_1M_v0):

* eosframes: ``eosframes/output/ersilia_reference_library_v0/<snapshot>_transformer.json``
* eosquality: ``eosquality/output/ersilia_reference_library_v0/<snapshot>_domain.zip``,
  the pre-fitted quantifier that ``eosquality fit`` writes (eosquality >= 0.2.2,
  ersilia-os/eosquality#35 and #39). Files under ``eosquality/data/examples/``
  are example runs, not precalculations, and are ignored.

The snapshot is in the file name, so a snapshot is complete when its file exists.
Findings per calculation:

* confirmed           - in S3, Done in Airtable
* untracked_complete  - in S3, Airtable not Done (proposes Done)
* done_but_missing    - Done in Airtable, nothing in S3: the output was there and
                        has been removed, so it proposes Deleted
* s3_without_row      - output for a snapshot with no Airtable row

A store that lists no files at all is skipped with a warning and gets no
proposals: an empty listing means a store not yet populated or a failed read,
never that every output was deleted. The script stops only if every store is empty.

Uses the AWS CLI (no Python dependencies). Read-only: writes nothing to S3 or
Airtable.

Usage:
    python check_s3.py --airtable precalc.json --profile default
    python check_s3.py --airtable precalc.json --snapshot eos3804_v1 --profile default
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

from _precalc import HUMAN_DECISIONS, add_source_args, load_records

BUCKET = "eosvc-public"
LIBRARY_ID = "ersilia_reference_library_v0"
# Store of each calculation: S3 prefix and the file-name suffix after <snapshot>.
STORES = {
    "eosframes": (f"eosframes/output/{LIBRARY_ID}/", "_transformer.json"),
    "eosquality": (f"eosquality/output/{LIBRARY_ID}/", "_domain.zip"),
}

SNAP = r"(eos[0-9][a-z0-9]{3}_v\d+)"


def aws(args: list[str], profile: str | None) -> str:
    """Run an AWS CLI command and return stdout, stopping with a clear error.

    ``aws s3 ls`` exits with 1 and no error message when a prefix holds no
    objects; that case returns an empty string so the caller can decide.
    """
    cmd = ["aws", *args] + (["--profile", profile] if profile else [])
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=300)
    if proc.returncode == 1 and not proc.stderr.strip() and args[:2] == ["s3", "ls"]:
        return ""
    if proc.returncode != 0:
        sys.exit(
            f"ERROR: {' '.join(cmd)} failed:\n{proc.stderr.strip()}\n"
            "Check the AWS profile with --profile (see `aws configure list-profiles`)."
        )
    return proc.stdout


def list_store(bucket: str, calc: str, profile: str | None) -> set[str]:
    """Return the snapshots that have an output file in the store of ``calc``."""
    prefix, suffix = STORES[calc]
    out = aws(["s3", "ls", f"s3://{bucket}/{prefix}"], profile)
    return set(
        re.findall(r"(?:^|\s)" + SNAP + re.escape(suffix) + r"$", out, re.MULTILINE)
    )


def check(records: list[dict], stores: dict[str, set], only: set | None) -> dict:
    """Compare S3 contents with Airtable for each calculation with a non-empty store.

    Parameters
    ----------
    records : list of dict
        Normalised Precalculations rows.
    stores : dict of str to set of str
        Calculation -> snapshots with an output file in S3. Calculations whose
        store is empty are left out of the comparison.
    only : set of str, optional
        Restrict the check to these snapshots.

    Returns
    -------
    dict
        ``{calc: {class: [finding, ...]}, "skipped": [calc, ...], "proposals": [...]}``.
    """
    classes = ("confirmed", "untracked_complete", "done_but_missing", "s3_without_row")
    checked = [c for c in STORES if stores.get(c)]
    result = {c: {k: [] for k in classes} for c in checked}
    result["skipped"] = [c for c in STORES if c not in checked]
    proposals = []
    seen = set()
    for row in records:
        snap = row["snapshot"]
        if only and snap not in only:
            continue
        seen.add(snap)
        for calc in checked:
            complete = snap in stores[calc]
            status = row.get(calc)
            item = {"snapshot": snap, "airtable": status}
            if complete and status == "Done":
                result[calc]["confirmed"].append(item)
            elif complete:
                result[calc]["untracked_complete"].append(item)
                if status not in HUMAN_DECISIONS:
                    proposals.append(
                        {
                            "record_id": row["record_id"],
                            "snapshot": snap,
                            "field": calc,
                            "from": status,
                            "to": "Done",
                            "reason": f"S3: {snap}{STORES[calc][1]} found",
                        }
                    )
            elif status == "Done":
                result[calc]["done_but_missing"].append(item)
                # Marked Done but nothing left in S3: removed on purpose.
                proposals.append(
                    {
                        "record_id": row["record_id"],
                        "snapshot": snap,
                        "field": calc,
                        "from": status,
                        "to": "Deleted",
                        "reason": f"marked Done, no {snap}{STORES[calc][1]} in S3",
                    }
                )
    if not only:
        for calc in checked:
            for snap in sorted(stores[calc] - seen):
                result[calc]["s3_without_row"].append({"snapshot": snap})
    result["proposals"] = proposals
    return result


def print_summary(result: dict) -> None:
    """Print counts per calculation and class, then every finding needing a decision."""
    labels = {
        "confirmed": "in S3, Done in Airtable",
        "untracked_complete": "in S3, Airtable not updated",
        "done_but_missing": "Done in Airtable, MISSING in S3 (-> Deleted)",
        "s3_without_row": "in S3, no Airtable row",
    }
    for calc in STORES:
        if calc in result["skipped"]:
            prefix = STORES[calc][0]
            print(f"{calc}: SKIPPED, nothing in {prefix} (store empty or not readable)")
            continue
        print(f"{calc}:")
        for key, label in labels.items():
            print(f"  {len(result[calc][key]):>5}  {label}")
        for key in ("done_but_missing", "s3_without_row"):
            for i in result[calc][key]:
                print(f"         {i['snapshot']:<14}{labels[key]}")
    if result["proposals"]:
        print(f"\nProposed Airtable updates ({len(result['proposals'])}):")
        for p in result["proposals"]:
            print(
                f"  {p['snapshot']:<14}{p['field']}: {p['from']} -> {p['to']}  ({p['reason']})"
            )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_source_args(ap)
    ap.add_argument(
        "--snapshot", action="append", help="Only check this snapshot (repeatable)"
    )
    ap.add_argument("--bucket", default=BUCKET)
    ap.add_argument(
        "--profile",
        default=os.environ.get("AWS_PROFILE"),
        help="AWS CLI profile (default: AWS_PROFILE, else the CLI default)",
    )
    ap.add_argument("--json", help="Also write the full result to this path")
    args = ap.parse_args()

    records = load_records(args)
    only = set(args.snapshot) if args.snapshot else None
    if only:
        unknown = only - {r["snapshot"] for r in records}
        if unknown:
            sys.exit(f"ERROR: not in Precalculations: {', '.join(sorted(unknown))}")
    stores = {calc: list_store(args.bucket, calc, args.profile) for calc in STORES}
    if not any(stores.values()):
        sys.exit(
            "ERROR: every S3 listing came back empty. That means the wrong bucket or "
            "profile, not that every output was deleted. Nothing is proposed."
        )
    result = check(records, stores, only)
    print_summary(result)
    if args.json:
        with open(args.json, "w") as fh:
            json.dump(result, fh, indent=2)
        print(f"\n[s3] wrote {args.json}", file=sys.stderr)


if __name__ == "__main__":
    main()

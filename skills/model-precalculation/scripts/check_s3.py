"""Check eosframes and eosquality outputs in S3 against the Airtable statuses.

Both tools write their outputs to the ``eosvc-public`` bucket, computed on the
reference library (``ersilia_reference_library_v0`` = reference_library_1M_v0):

* eosframes: ``eosframes/output/ersilia_reference_library_v0/<snapshot>_transformer.json``
* eosquality: ``eosquality/output/ersilia_reference_library_v0/<snapshot>_domain.zip``,
  one file per model version (eosquality 0.4 and later). The zip carries its own
  manifest, which eosquality checks when it loads the file.

Each calculation stores one file per snapshot, with the version in its name, so a
snapshot counts as complete when its file exists and is not empty. Findings per
calculation:

* confirmed           - complete in S3, Done in Airtable
* untracked_complete  - complete in S3, Airtable not Done (proposes Done)
* incomplete          - the file exists but is empty (an upload that failed)
* done_but_missing    - Done in Airtable, nothing in S3: the output was there and
                        has been removed, so it proposes Deleted
* s3_without_row      - output for a snapshot with no Airtable row

Uses the AWS CLI (no Python dependencies). Read-only: writes nothing to S3 or
Airtable.

Usage:
    python check_s3.py --airtable precalc.json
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
# Store layout per calculation: S3 prefix and the suffix after the snapshot name.
STORES = {
    "eosframes": (f"eosframes/output/{LIBRARY_ID}/", "_transformer.json"),
    "eosquality": (f"eosquality/output/{LIBRARY_ID}/", "_domain.zip"),
}

SNAP = r"(eos[0-9][a-z0-9]{3}_v\d+)"


def aws(args: list[str], profile: str | None) -> str:
    """Run an AWS CLI command and return stdout, stopping with a clear error."""
    cmd = ["aws", *args] + (["--profile", profile] if profile else [])
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        sys.exit(
            f"ERROR: {' '.join(cmd)} failed:\n{proc.stderr.strip()}\n"
            "Check the AWS profile with --profile (see `aws configure list-profiles`)."
        )
    return proc.stdout


def list_store(calc: str, bucket: str, profile: str | None) -> dict[str, int]:
    """Return the snapshots stored for ``calc`` in S3, with each file's size in bytes."""
    prefix, suffix = STORES[calc]
    out = aws(["s3", "ls", f"s3://{bucket}/{prefix}"], profile)
    pattern = r"^\S+\s+\S+\s+(\d+)\s+" + SNAP + re.escape(suffix) + r"$"
    return {
        snap: int(size) for size, snap in re.findall(pattern, out, flags=re.MULTILINE)
    }


def check(records: list[dict], stores: dict, only: set | None) -> dict:
    """Compare S3 contents with Airtable for eosframes and eosquality.

    Parameters
    ----------
    records : list of dict
        Normalised Precalculations rows.
    stores : dict
        Calculation -> {snapshot: file size in bytes} found in S3.
    only : set of str, optional
        Restrict the check to these snapshots.

    Returns
    -------
    dict
        ``{calc: {class: [finding, ...]}, "proposals": [...]}``.
    """
    classes = (
        "confirmed",
        "untracked_complete",
        "incomplete",
        "done_but_missing",
        "s3_without_row",
    )
    result = {c: {k: [] for k in classes} for c in ("eosframes", "eosquality")}
    proposals = []
    seen = set()
    for row in records:
        snap = row["snapshot"]
        if only and snap not in only:
            continue
        seen.add(snap)
        for calc in ("eosframes", "eosquality"):
            size = stores[calc].get(snap)
            complete = bool(size)
            partial = size == 0
            if size is None:
                why = "no file"
            elif size == 0:
                why = "empty file"
            else:
                why = f"file found ({size:,} bytes)"
            status = row.get(calc)
            item = {"snapshot": snap, "airtable": status, "detail": why}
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
                            "reason": f"S3: {why}",
                        }
                    )
            elif partial:
                result[calc]["incomplete"].append(item)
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
                        "reason": f"marked Done, nothing in S3 ({why})",
                    }
                )
    if not only:
        for calc in ("eosframes", "eosquality"):
            for snap in sorted(set(stores[calc]) - seen):
                result[calc]["s3_without_row"].append({"snapshot": snap})
    result["proposals"] = proposals
    return result


def print_summary(result: dict) -> None:
    """Print counts per calculation and class, then every finding needing a decision."""
    labels = {
        "confirmed": "complete in S3, Done in Airtable",
        "untracked_complete": "complete in S3, Airtable not updated",
        "incomplete": "INCOMPLETE in S3",
        "done_but_missing": "Done in Airtable, MISSING in S3 (-> Deleted)",
        "s3_without_row": "in S3, no Airtable row",
    }
    for calc in ("eosframes", "eosquality"):
        print(f"{calc}:")
        for key, label in labels.items():
            print(f"  {len(result[calc][key]):>5}  {label}")
        for key in ("incomplete", "done_but_missing", "s3_without_row"):
            for i in result[calc][key]:
                print(
                    f"         {i['snapshot']:<14}{labels[key]}  {i.get('detail', '')}"
                )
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
    stores = {calc: list_store(calc, args.bucket, args.profile) for calc in STORES}
    if not all(stores.values()):
        sys.exit(
            "ERROR: an S3 listing came back empty. That means the wrong bucket or "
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

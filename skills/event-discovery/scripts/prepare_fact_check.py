#!/usr/bin/env python3
"""Split the cleaned events into fact-check batches (SKILL.md Step 6b).

Each batch file holds only what the report will *assert* about an event: the fields a
reader acts on (dates, place, cost, bursary, deadlines, URL) and the free-text claims in
``why_ersilia``. The classification fields are left out on purpose — they are judgements,
not facts a web page can confirm, and handing them to the checker only gives it more to
anchor on.

The checker never sees the sweep agent's notes or the orchestrator's reasoning, only the
claims. That is the point of the step: an independent re-read, not a second opinion from
the same context.

Batch files left in ``--out-dir`` by an earlier run are deleted first, so a stale batch
can never send a checker to last month's events.

Usage:
    python prepare_fact_check.py --in /tmp/events_clean.json --out-dir /tmp/factcheck \
        [--batch-size 6]
"""

import argparse
import glob
import json
import os
import sys

from _common import read_json

# `country` is a claim too: it decides the continent section the event is filed under.
# `deadline` is the legacy flat field filter_and_sort still reads. `verified` and
# `shared_by` stay out: they are the sweep's own verdicts, and a checker that sees
# "verified: true" has been told what to conclude.
CLAIM_FIELDS = ("name", "start_date", "end_date", "location", "country", "url", "format",
                "cost", "bursary", "deadlines", "deadline", "why_ersilia")


def batches(events, size):
    """Split ``events`` into the fewest batches of at most ``size``, as even as possible.

    Even sizes keep the checkers finishing together: 25 events at size 6 become
    5/5/5/5/5, not 6/6/6/6/1.
    """
    if not events:
        return
    count = -(-len(events) // size)
    base, extra = divmod(len(events), count)
    start = 0
    for i in range(count):
        end = start + base + (1 if i < extra else 0)
        yield events[start:end]
        start = end


def main(argv=None):
    parser = argparse.ArgumentParser(description="Split events into fact-check batches.")
    parser.add_argument("--in", dest="infile", required=True, help="cleaned event JSON")
    parser.add_argument("--out-dir", dest="out_dir", required=True)
    parser.add_argument("--batch-size", dest="batch_size", type=int, default=6,
                        help="events per checker agent (default 6: about 2-3 minutes each)")
    args = parser.parse_args(argv)

    events = read_json(args.infile)
    if not isinstance(events, list):
        print("ERROR: input JSON must be an array of event objects", file=sys.stderr)
        return 1
    os.makedirs(args.out_dir, exist_ok=True)
    for stale in glob.glob(os.path.join(args.out_dir, "factcheck_batch*.json")):
        os.remove(stale)

    claims = [{k: e.get(k) for k in CLAIM_FIELDS if k in e} for e in events]
    paths = []
    for i, chunk in enumerate(batches(claims, max(1, args.batch_size)), start=1):
        path = os.path.join(args.out_dir, f"factcheck_batch{i}.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(chunk, handle, ensure_ascii=False, indent=1)
        paths.append(path)
        print(f"{path}\t{len(chunk)} events")
    print(f"{len(claims)} events in {len(paths)} batch(es)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

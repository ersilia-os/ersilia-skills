#!/usr/bin/env python3
"""selftest_render.py — check what the digest renders, without network or fixtures on disk.

    python selftest_render.py

Everything a reader sees comes out of `render_report.py`, and its riskiest behaviours are
invisible in a normal run: `--public` quietly changing the document it only names a file
for, the task grouping putting a model under the wrong heading, a licence nobody needed appearing on
every row, or an unfinished digest rendering clean because a summary was quietly skipped.

So this drives the renderer over a synthetic month covering the cases that have actually
gone wrong, and asserts on the markdown it produces. Hermetic and deterministic: the
context is built here rather than read from `reports/`, so the test does not break when a
real month is re-rendered.

Exits 0 if every check passes, 1 on the first failure, naming it.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def model(identifier, task, subtask, *, title=None, licence="MIT", summary="A fixture model.",
          authors=None, institutions=None, journal="Journal of Tests", year=2026,
          source_code="https://example.invalid/code", doi="10.0000/test",
          raw_publication=None):
    return {
        "identifier": identifier,
        "model": {
            "slug": identifier, "title": title or f"{identifier} model", "task": task,
            "subtask": subtask, "license": licence, "source_code": source_code,
            "github": f"https://github.com/ersilia-os/{identifier}",
        },
        "publication": {
            "doi": doi,
            "doi_url": f"https://doi.org/{doi}" if doi else None,
            "raw_publication_field": raw_publication,
            "journal": journal, "year": year, "type": "Peer reviewed",
        },
        "credit": {
            "authors": [{"name": n} for n in (authors or ["Ada Lovelace"])],
            "lead_institutions": institutions if institutions is not None else ["Somewhere"],
        },
        "summary": summary,
        "fact_check": {"date": "2026-09-01", "verdict": "confirmed"},
    }


CONTEXT = {
    "month": "2026-08", "month_label": "August 2026", "catalog_size": 999,
    "hub_size_at_month_end": 248, "month_last_day": "2026-08-31",
    "n_models": 7, "by_task": {"Representation": 4, "Annotation": 2, "Sampling": 1},
    "by_status": {"Ready": 5}, "n_global_south": 0,
    "models": [
        # deliberately out of order, and Sampling first, to prove the renderer sorts
        model("eosSAMP", "Sampling", "Generation", licence="Apache-2.0"),
        model("eosANN2", "Annotation", "Property calculation or prediction",
              licence="GPL-3.0-or-later"),
        model("eosREP1", "Representation", "Featurization",
              authors=["Núria Duran-Frigola", "Second Author"],
              institutions=["Denovo Sciences Inc (Yerevan)"]),
        model("eosANN1", "Annotation", "Activity prediction", authors=["Solo Author"]),
        model("eosREP2", "Representation", "Projection", journal=None, year=2025,
              institutions=[]),
        # no paper at all: Publication is the code repo, written slightly differently
        model("eosCODE", "Representation", "Featurization", doi=None, journal=None,
              source_code="https://github.com/ersilia-os/lazy-sim",
              raw_publication="http://www.github.com/ersilia-os/lazy-sim.git/"),
        # no DOI, only a raw Publication field — the eos5mnx / OpenReview case
        model("eosNODOI", "Representation", "Featurization", doi=None,
              raw_publication="https://openreview.net/forum?id=ABC123"),
    ],
}

failures: list[str] = []


def check(label, condition, detail=""):
    print(f"  {'ok  ' if condition else 'FAIL'}  {label}" + (f"  — {detail}" if detail and not condition else ""))
    if not condition:
        failures.append(label)


def render(ctx, out, *, public=False):
    args = [sys.executable, str(HERE / "render_report.py"), str(ctx), "--out", str(out)]
    if public:
        args.append("--public")
    return subprocess.run(args, capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ctx = tmp / "context.json"
        ctx.write_text(json.dumps(CONTEXT))
        plain, public = tmp / "plain.md", tmp / "public.md"

        print("renderer self-test (synthetic month, no network)")

        r1 = render(ctx, plain)
        r2 = render(ctx, public, public=True)
        check("render exits 0", r1.returncode == 0, r1.stderr.strip())
        check("--public render exits 0", r2.returncode == 0, r2.stderr.strip())
        text, pub = plain.read_text(), public.read_text()

        # --- --public only names the file ---------------------------------
        check("the digest has no defects section", "Metadata to fix" not in text)
        check("--public renders the same document", pub.strip() == text.strip())
        check("--public prints the canonical filename",
              "26-08-31-models-digest.md" in r2.stderr, r2.stderr.strip())

        # --- task grouping and order ---------------------------------------
        order = [ln for ln in text.splitlines() if ln.startswith("### ")]
        check("groups are Annotation, Representation, Sampling",
              order == ["### Annotation — 2 models", "### Representation — 4 models",
                        "### Sampling — 1 model"], str(order))
        check("singular for a one-model group", "1 model\n" in text + "\n")
        ann = text.split("### Annotation")[1].split("### Representation")[0]
        check("models sit under their own task", "eosANN1" in ann and "eosANN2" in ann
              and "eosREP1" not in ann)

        # --- the licence rule ----------------------------------------------
        # The digest names no licence at all, restrictive ones included. The row links to
        # the model and its page carries the terms. Asserted rather than assumed because
        # dropping it was a deliberate call with a real cost, and a silent re-introduction
        # would put "MIT" back on every row.
        check("no licence is named, permissive or not",
              not any(t in text for t in ("MIT", "Apache-2.0", "GPL-3.0-or-later")))

        # --- cells -----------------------------------------------------------
        check("et al. when the list continues", "Núria Duran-Frigola et al." in text)
        check("no et al. for a single author", "Solo Author et al." not in text
              and "Solo Author" in text)
        check("diacritics survive", "Núria" in text)
        check("institution is trimmed", "Denovo Sciences<" in text.replace("<br>", "<")
              and "(Yerevan)" not in text)
        check("no journal renders as a preprint", "preprint 2025" in text)
        check("the Hub total is the month's, not the catalogue's",
              "248 models incorporated by 2026-08-31" in text and "999" not in text)
        check("tag column carries the task emoji", "🎯 Activity prediction" in text)
        check("a record with no DOI still gets a paper link",
              "[Paper](https://openreview.net/forum?id=ABC123)" in text)

        code_row = next(ln for ln in text.splitlines() if "eosCODE" in ln)
        check("a code-repo Publication is not a paper, despite URL spelling",
              "[Paper]" not in code_row and "preprint" not in code_row, code_row)

        # --- the guard against an unfinished digest -------------------------
        half = dict(CONTEXT)
        half["models"] = [dict(m) for m in CONTEXT["models"]]
        half["models"][0] = {**half["models"][0], "summary": ""}
        bad = tmp / "bad.json"
        bad.write_text(json.dumps(half))
        r3 = render(bad, tmp / "bad.md")
        check("a missing summary exits non-zero", r3.returncode != 0, f"rc={r3.returncode}")
        check("a missing summary leaves a visible TODO", "TODO" in (tmp / "bad.md").read_text())

        # --- the guard against an unchecked digest (Step 3a) -----------------
        raw = dict(CONTEXT)
        raw["models"] = [{k: v for k, v in m.items() if k != "fact_check"}
                         for m in CONTEXT["models"]]
        unchecked = tmp / "unchecked.json"
        unchecked.write_text(json.dumps(raw))
        r5 = render(unchecked, tmp / "unchecked.md")
        draft = (tmp / "unchecked.md").read_text()
        check("an unchecked digest exits non-zero", r5.returncode != 0, f"rc={r5.returncode}")
        check("an unchecked digest carries the DRAFT banner", "DRAFT — not fact-checked" in draft)
        check("a checked digest carries no banner", "DRAFT" not in text)
        check("a fully confirmed digest carries no † footnote", "†" not in text)
        doubtful = dict(CONTEXT)
        doubtful["models"] = [dict(m) for m in CONTEXT["models"]]
        doubtful["models"][0] = {**doubtful["models"][0],
                                 "fact_check": {"date": "2026-09-01", "verdict": "unverifiable"}}
        doubtful_path = tmp / "doubtful.json"
        doubtful_path.write_text(json.dumps(doubtful))
        r8 = render(doubtful_path, tmp / "doubtful.md")
        flagged = (tmp / "doubtful.md").read_text()
        flagged_row = next(ln for ln in flagged.splitlines() if "eosSAMP" in ln)
        check("an unverifiable stamp still renders", r8.returncode == 0, r8.stderr.strip())
        check("an unverifiable row carries †", "†" in flagged_row, flagged_row)
        check("only the unverifiable row carries †",
              sum("†" in ln for ln in flagged.splitlines() if ln.startswith("| [")) == 1)
        check("the † is explained in a footnote", "† Not every claim" in flagged)
        bogus = dict(CONTEXT)
        bogus["models"] = [{**m, "fact_check": {"date": "2026-09-01", "verdict": "looks fine"}}
                           for m in CONTEXT["models"]]
        bogus_path = tmp / "bogus.json"
        bogus_path.write_text(json.dumps(bogus))
        r6 = render(bogus_path, tmp / "bogus.md")
        check("an unknown verdict is not a stamp", r6.returncode != 0, f"rc={r6.returncode}")
        impossible = dict(CONTEXT)
        impossible["models"] = [{**m, "fact_check": {"date": "2026-02-30", "verdict": "confirmed"}}
                                for m in CONTEXT["models"]]
        impossible_path = tmp / "impossible.json"
        impossible_path.write_text(json.dumps(impossible))
        r7 = render(impossible_path, tmp / "impossible.md")
        check("an impossible stamp date is not a stamp", r7.returncode != 0, f"rc={r7.returncode}")

        # --- an empty month is a valid digest -------------------------------
        empty = dict(CONTEXT)
        empty["models"], empty["n_models"], empty["by_task"] = [], 0, {}
        none = tmp / "empty.json"
        none.write_text(json.dumps(empty))
        r4 = render(none, tmp / "empty.md")
        check("an empty month renders and exits 0", r4.returncode == 0, r4.stderr.strip())
        check("an empty month says so",
              "No models were incorporated" in (tmp / "empty.md").read_text())

    print()
    if failures:
        print(f"{len(failures)} check(s) failed: {', '.join(failures)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

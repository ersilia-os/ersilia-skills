#!/usr/bin/env python3
"""Self-test for the Step 6b fact-check gate — synthetic events, no network, no files kept.

Covers what a later edit could quietly break:

- ``render_report.py`` refuses an event with no stamp, a stamp with no real date, or an
  unknown verdict, and renders a fully stamped set;
- ``--skip-fact-check`` renders the unstamped set with a header warning that counts only
  the unchecked events;
- ``unverifiable`` + ``verified: true`` is refused even with ``--skip-fact-check``;
- ``prepare_fact_check.py`` splits evenly, keeps the claim fields and drops the sweep's
  own verdicts, and clears stale batch files.

Run it after touching either script:

    python scripts/selftest_fact_check.py
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from prepare_fact_check import batches  # noqa: E402

CONTINENTS = "Africa,Europe,Asia,South America,North America,Oceania"
AXES = "TB,Malaria,Leishmania/Chagas,Schistosomiasis,AMR,ML methods,Spain,Open deadlines"
STAMP = {"date": "2026-12-03", "verdict": "confirmed"}

failures = []


def check(label, condition, detail=""):
    print(f"  {'ok  ' if condition else 'FAIL'}  {label}" + (f"  — {detail}" if detail and not condition else ""))
    if not condition:
        failures.append(label)


def event(i, **extra):
    base = {
        "name": f"Fixture Symposium {i}", "start_date": f"2027-0{i}-10", "end_date": None,
        "location": "Barcelona, Spain", "country": "Spain", "url": f"https://example.invalid/{i}",
        "source": "fixture", "cost": "Free", "bursary": "None", "format": "In-person",
        "type": "Symposium", "theme": "Science", "scope": "Local", "priority": "Medium",
        "markers": "", "deadlines": {}, "priorities": [1], "action": "attend",
        "engagement": "—", "why_ersilia": "Priority 1: a fixture.", "verified": True,
        "fact_check": dict(STAMP),
    }
    base.update(extra)
    return base


def render(events, tmp, *flags):
    src = tmp / "events.json"
    src.write_text(json.dumps(events))
    out = tmp / "report.md"
    if out.exists():
        out.unlink()
    result = subprocess.run(
        [sys.executable, str(HERE / "render_report.py"), "--in", str(src), "--out", str(out),
         "--from", "2026-12-03", "--to", "2027-12-03", "--today", "2026-12-03",
         "--continents-searched", CONTINENTS, "--axes-searched", AXES, *flags],
        capture_output=True, text=True)
    return result, (out.read_text() if out.exists() else "")


def main():
    print("fact-check gate self-test (synthetic events, no network)")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stamped = [event(i) for i in range(1, 4)]

        r, text = render(stamped, tmp)
        check("a fully stamped set renders", r.returncode == 0, r.stderr.strip())
        check("a stamped report carries no warning", "Not fact-checked" not in text)

        unstamped = stamped[:2] + [{k: v for k, v in stamped[2].items() if k != "fact_check"}]
        r, text = render(unstamped, tmp)
        check("an unstamped event is refused", r.returncode != 0 and not text,
              f"rc={r.returncode}")

        bad_date = stamped[:2] + [event(3, fact_check={"date": "2026-02-30", "verdict": "confirmed"})]
        r, _ = render(bad_date, tmp)
        check("an impossible stamp date is refused", r.returncode != 0, f"rc={r.returncode}")

        bad_verdict = stamped[:2] + [event(3, fact_check={"date": "2026-12-03", "verdict": "CORRECT"})]
        r, _ = render(bad_verdict, tmp)
        check("a checker's word is not a verdict", r.returncode != 0, f"rc={r.returncode}")

        r, text = render(unstamped, tmp, "--skip-fact-check")
        check("--skip-fact-check renders the unstamped set", r.returncode == 0, r.stderr.strip())
        check("the header counts only the unchecked event", "1 of 3 events not re-read" in text)

        contradiction = stamped[:2] + [event(3, fact_check={"date": "2026-12-03",
                                                            "verdict": "unverifiable"})]
        r, text = render(contradiction, tmp, "--skip-fact-check")
        check("unverifiable + verified is refused, even with --skip-fact-check",
              r.returncode != 0 and not text, f"rc={r.returncode}")

        honest = stamped[:2] + [event(3, verified=False, fact_check={"date": "2026-12-03",
                                                                     "verdict": "unverifiable"})]
        r, text = render(honest, tmp)
        check("unverifiable + verified false renders", r.returncode == 0, r.stderr.strip())
        check("an unverifiable event carries †", "Fixture Symposium 3" in text and "†" in text)

        # --- batching --------------------------------------------------------
        sizes = [len(b) for b in batches(list(range(25)), 6)]
        check("25 events at size 6 split 5/5/5/5/5", sizes == [5, 5, 5, 5, 5], str(sizes))
        check("no batches for no events", list(batches([], 6)) == [])

        clean = tmp / "clean.json"
        clean.write_text(json.dumps(stamped))
        out_dir = tmp / "batches"
        out_dir.mkdir()
        (out_dir / "factcheck_batch9.json").write_text("[]")
        p = subprocess.run([sys.executable, str(HERE / "prepare_fact_check.py"), "--in", str(clean),
                            "--out-dir", str(out_dir)], capture_output=True, text=True)
        names = sorted(f.name for f in out_dir.iterdir())
        check("prepare_fact_check exits 0", p.returncode == 0, p.stderr.strip())
        check("stale batch files are cleared", names == ["factcheck_batch1.json"], str(names))
        claim = json.loads((out_dir / "factcheck_batch1.json").read_text())[0]
        check("claims keep country and why_ersilia", "country" in claim and "why_ersilia" in claim)
        check("claims drop the sweep's own verdicts",
              not {"verified", "shared_by", "fact_check", "priority"} & set(claim), str(sorted(claim)))

    print()
    if failures:
        print(f"{len(failures)} check(s) failed: {', '.join(failures)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

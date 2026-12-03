#!/usr/bin/env python3
"""Render the cleaned event JSON into the markdown report.

Deterministic: same input always yields the same layout, so the report format is
never re-invented by the model. Groups events by Theme (fixed order), one table per
group, then a Deadlines callout for events whose deadline falls within the window.

Usage:
  python scripts/render_report.py --in clean.json --out report.md \
      --from 2026-07-11 --to 2027-04-11 --today 2026-07-11 \
      --continents-searched "Africa,Europe,Asia,South America,North America,Oceania" \
      --axes-searched "TB,Malaria,Leishmania/Chagas,Schistosomiasis,AMR,ML methods,Spain,Open deadlines" \
      [--focus "AI drug discovery"] [--swept 18] [--connectors "web:ok,slack:ok"]

--continents-searched and --axes-searched are effectively REQUIRED: the script refuses to
render unless every continent and every axis is claimed, so a partial sweep cannot ship as
a complete report. Pass --allow-incomplete-sweep to override; the report is then stamped
with a visible warning.

Every event must also carry a ``fact_check`` stamp from SKILL.md Step 6b (the independent
re-read against the official page). The script refuses to render without one; pass
--skip-fact-check to override, which stamps the header with a warning.

Prints the output path to stdout.
"""

import argparse
import re
import sys

from _common import continent_of, focus_continent_of, parse_date, read_json, warn

# Fixed theme order; only non-empty groups render.
THEME_ORDER = ["Science", "Training", "Community", "Philanthropy"]
# Continent order for --group-by continent (mission-first: Africa, then reachable Europe).
# Virtual/online events are NOT a continent — they get their own section at the end.
CONTINENT_ORDER = ["Africa", "Europe", "Asia", "South America", "North America", "Oceania"]

# The mission axes Step 2's second pass must query, independently of the source map.
#
# These exist because the priority organisms and method areas were previously used only
# to *screen* candidates at Step 4, never to *search* at Step 2 — so a pathogen's own
# congress circuit went unqueried and the 2026-08-04 report carried a single TB event and
# no AMR-specific venue. Rendering them swept/not-swept makes an unqueried axis a visible
# gap rather than an invisible one, exactly as the region footer does for continents.
#
# Deliberately NOT counted per axis: nothing in the event schema records which axis found
# an event, and adding such a field would mean Step 5 tagging every event with an axis it
# cannot reliably know. Presence/absence is honest; a fabricated count is not.
AXIS_ORDER = [
    "TB", "Malaria", "Leishmania/Chagas", "Schistosomiasis", "AMR",
    "ML methods", "Spain", "Open deadlines",
]


def is_virtual(event):
    """True for an online/virtual event (no physical continent)."""
    if str(event.get("format", "")).strip().lower() == "virtual":
        return True
    return continent_of(event) == "Global / Virtual"
# Human-readable labels for the typed deadlines in the Deadlines callout.
DEADLINE_LABELS = {
    "abstract": "abstract / CFP",
    "early_bird": "early-bird registration",
    "registration": "registration",
    "bursary": "bursary",
}
MARKER_LEGEND = (
    "**Markers:** ⭐ High-priority fit · 🌍 Global-South · 🎓 Training · "
    "💻 Open-source / AI methods · 💰 Bursary / travel support · 🗓️ Deadline in window · "
    "💬 Shared by the team"
)

# Connector labels for the `**Connectors:**` header line, in fixed display order.
# Status comes from --connectors "web:ok,slack:down"; anything not "ok" renders 🔴.
CONNECTOR_LABELS = {"web": "Web hunt", "slack": "Slack"}
CONNECTOR_ORDER = ("web", "slack")


def render_connectors(spec):
    """Build the `**Connectors:**` line from a "web:ok,slack:down" spec.

    Returns None when no spec was passed, so the line is omitted entirely rather
    than rendering a misleading all-green row for connectors nobody reported on.
    """
    if not spec:
        return None
    statuses = {}
    for chunk in str(spec).split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        name, _, state = chunk.partition(":")
        statuses[name.strip().lower()] = state.strip().lower()
    if not statuses:
        return None
    bits = []
    for key in CONNECTOR_ORDER:
        if key in statuses:
            label = CONNECTOR_LABELS.get(key, key)
            bits.append(f"{label} {'🟢' if statuses[key] == 'ok' else '🔴'}")
    # Anything unrecognised still renders, so a new connector isn't silently dropped.
    for key, state in statuses.items():
        if key not in CONNECTOR_ORDER:
            bits.append(f"{key} {'🟢' if state == 'ok' else '🔴'}")
    return "**Connectors:** " + " · ".join(bits) if bits else None


def fmt_dates(event):
    start = event.get("start_date", "")
    end = event.get("end_date")
    if end and end != start:
        return f"{start} → {end}"
    return start or "—"


def esc(text):
    """Escape pipe characters so free text can't break a markdown table row."""
    return str(text or "").replace("|", "\\|").strip()


def event_row(event):
    name = esc(event.get("name"))
    url = event.get("url", "")
    link = f"[{name}]({url})" if url else name
    if not event.get("verified", True):
        link = f"{link} †"  # unverified — flagged in the footnote
    if event.get("seen_before"):
        link = f"{link} _(seen)_"  # surfaced in a prior run (from the ledger)
    markers = event.get("markers", "") or "—"
    dates = fmt_dates(event)
    location = esc(event.get("location"))
    # When an event is *about* a different region than the one it is *held* in, show
    # both: "London, United Kingdom → Africa". The arrow is the cue that focus and
    # location diverge. Deliberately not an emoji marker — the ribbon is already seven
    # glyphs deep, and this belongs next to the place it qualifies.
    focus_continent = focus_continent_of(event)
    if focus_continent and focus_continent != continent_of(event):
        location = f"{location} → {esc(event.get('focus_region')) or focus_continent}"
    fmt_type = f"{esc(event.get('format'))} · {esc(event.get('type'))}"
    cost = esc(event.get("cost")) or "—"
    bursary = esc(event.get("bursary")) or "—"
    priority = esc(event.get("priority"))
    engagement = esc(event.get("engagement")) or "—"
    why = esc(event.get("why_ersilia"))
    return (
        f"| {link} | {markers} | {dates} | {location} | {fmt_type} | "
        f"{cost} | {bursary} | {priority} | {engagement} | {why} |"
    )


# Deadlines this many days out (or nearer) count as "imminent" in the Act-now block.
IMMINENT_DAYS = 30


def countdown(deadline_date, today):
    """Human phrase for how far off a deadline is (e.g. 'in 9 days'). None if past."""
    days = (deadline_date - today).days
    if days < 0:
        return None
    if days == 0:
        return "today"
    if days == 1:
        return "tomorrow"
    return f"in {days} days"


def build_act_now(events, today):
    """The exec-summary block: imminent deadlines (with countdown) + top ⭐ picks."""
    lines = ["## ⏱️ Act now", ""]

    # Imminent deadlines — every in-window deadline within IMMINENT_DAYS of `today`.
    imminent = []
    for event in events:
        name = esc(event.get("name"))
        url = event.get("url", "")
        link = f"[{name}]({url})" if url else name
        for d in event.get("deadlines_in_window", []):
            parsed = parse_date(d["date"])
            if today is None or parsed is None:
                continue
            phrase = countdown(parsed, today)
            if phrase is None or (parsed - today).days > IMMINENT_DAYS:
                continue
            label = DEADLINE_LABELS.get(d["type"], d["type"])
            imminent.append((d["date"], f"- **{phrase}** ({d['date']}) — {link} · {label}"))
    if imminent:
        imminent.sort(key=lambda row: row[0])
        lines.append(f"**Deadlines in the next {IMMINENT_DAYS} days**")
        lines.extend(row for _, row in imminent)
        lines.append("")
    else:
        lines.append(f"_No deadlines in the next {IMMINENT_DAYS} days._")
        lines.append("")

    # Top picks — ⭐ high-priority events, soonest first, capped at 5.
    picks = [e for e in events if str(e.get("priority", "")).lower() == "high"]
    picks.sort(key=lambda e: str(e.get("start_date") or "9999"))
    if picks:
        lines.append("**Top picks**")
        for event in picks[:5]:
            name = esc(event.get("name"))
            url = event.get("url", "")
            link = f"[{name}]({url})" if url else name
            action = esc(event.get("action"))
            action_bit = f" · {action}" if action else ""
            lines.append(f"- ⭐ {link} — {fmt_dates(event)}, {esc(event.get('location'))}{action_bit}")
        if len(picks) > 5:
            lines.append(f"- …and {len(picks) - 5} more high-priority events below.")
        lines.append("")

    return lines


def render_theme_tables(lines, events, table_header, heading="##"):
    """Append one table per theme (fixed order, non-empty only) at the given heading level."""
    grouped = {theme: [] for theme in THEME_ORDER}
    other = []
    for event in events:
        theme = event.get("theme")
        (grouped[theme] if theme in grouped else other).append(event)
    for theme in THEME_ORDER + ["Other"]:
        bucket = other if theme == "Other" else grouped[theme]
        if not bucket:
            continue
        lines.append(f"{heading} {theme}")
        lines.append("")
        lines.append(table_header)
        for event in bucket:
            lines.append(event_row(event))
        lines.append("")


def registration_closed(event, today):
    """True for a still-upcoming event whose final registration deadline has passed."""
    if today is None:
        return False
    start = parse_date(event.get("start_date"))
    if start is None or start < today:
        return False  # only flag events that haven't happened yet
    reg = parse_date((event.get("deadlines") or {}).get("registration"))
    return reg is not None and reg < today


def _tokens(text):
    """Lowercased alphanumeric tokens, so `Leishmania/Chagas` -> {leishmania, chagas}."""
    return {tok for tok in re.split(r"[^a-z0-9]+", str(text).lower()) if tok}


def axis_swept(axis, searched):
    """Was this canonical axis covered by the comma-separated `--axes-searched` value?

    Tolerant, because the flag is hand-typed: ``chagas`` must satisfy
    ``Leishmania/Chagas`` and ``methods`` must satisfy ``ML methods``. But tolerant on
    **whole tokens**, never raw substrings.

    Raw substring matching was the first implementation and it was too loose in the one
    direction that matters: ``TBD`` contains ``TB``, so a typo silently satisfied the TB
    axis and the completeness gate passed a sweep that had not run. Since this function
    *is* the gate, a permissive match is worse than a strict one — a value matching
    nothing already produces a loud WARNING naming the known axes, so the operator is told
    exactly what to fix.

    A claim matches when its tokens are a subset of the axis's (``chagas`` ⊆
    {leishmania, chagas}) or the axis's are a subset of the claim's (``TB axis`` ⊇ {tb}).
    """
    want = _tokens(axis)
    if not want:
        return False
    for s in searched:
        got = _tokens(s)
        if got and (got <= want or want <= got):
            return True
    return False


def sweep_gaps(continents_searched, axes_searched):
    """Which canonical continents / axes were NOT claimed as searched.

    Returns (missing_continents, missing_axes). A missing flag counts as everything
    missing: omitting it makes no coverage claim at all, which is worse than an
    explicit gap because the report then reads as complete.
    """
    claimed_c = {s.strip().lower() for s in (continents_searched or "").split(",") if s.strip()}
    missing_c = [c for c in CONTINENT_ORDER if c.lower() not in claimed_c]
    claimed_a = {s.strip().lower() for s in (axes_searched or "").split(",") if s.strip()}
    missing_a = [a for a in AXIS_ORDER if not axis_swept(a, claimed_a)]
    return missing_c, missing_a


FACT_CHECK_VERDICTS = ("confirmed", "corrected", "unverifiable")


def fact_check_problems(events):
    """Return ``(unchecked, inconsistent)``: messages for events whose stamp is missing or
    malformed, and for events stamped ``unverifiable`` that still claim ``verified``.

    SKILL.md Step 6b re-reads every event against its official page with an agent that did
    not find it. On 2026-12-03 that re-read changed 17 of 25 events that Step 3 had
    already marked verified, so it is enforced here rather than trusted to prose.
    """
    unchecked, inconsistent = [], []
    for event in events:
        name = event.get("name") or "<unnamed>"
        stamp = event.get("fact_check")
        if not isinstance(stamp, dict) or not parse_date(stamp.get("date")):
            unchecked.append(f"{name}: no fact_check stamp with a date")
            continue
        verdict = stamp.get("verdict")
        if verdict not in FACT_CHECK_VERDICTS:
            unchecked.append(f"{name}: fact_check verdict {verdict!r} is not one of "
                             + ", ".join(FACT_CHECK_VERDICTS))
        elif verdict == "unverifiable" and event.get("verified", True):
            inconsistent.append(f"{name}: fact_check says unverifiable but verified is true "
                                "(set verified: false so it renders with †)")
    return unchecked, inconsistent


def render(events, focus, date_from, date_to, swept, today=None, group_by="theme",
           continents_searched=None, connectors=None, axes_searched=None,
           incomplete_sweep=None, unchecked=None):
    lines = []
    # Title mirrors the sibling digests' `# Ersilia X Digest — <date>` form. The focus
    # moves into the Scope line: it is a run parameter, not part of the digest's identity.
    lines.append(f"# Ersilia Event Digest — {today or date_from or '—'}")
    lines.append("")

    # Scope / Connectors / Markers, each a bold line with `·` separators.
    #
    # NEVER build this from pipe-delimited text. The previous
    # `*Generated: … | Window: … | Events: …*` single line was parsed by kramdown as a
    # one-row TABLE on the published page, and the italic asterisks leaked through as
    # literal `*Generated:` / `37*`. Pipes in a lone line are a table waiting to happen.
    #
    # The event count is a DELTA, not a standing total: Step 6 drops already-seen
    # events, so `len(events)` is what is new since the last digest. No "tracked in
    # window" figure is carried — it would mean computing a pre-suppression count here
    # and threading it through the Slack template as a second number to keep consistent.
    n = len(events)
    scope_bits = [f"{n} new event{'s' if n != 1 else ''}"]
    if date_from and date_to:
        scope_bits.append(f"window {date_from} → {date_to}")
    if swept is not None:
        scope_bits.append(f"{swept} source{'s' if swept != 1 else ''} swept")
    if focus and focus.strip():
        scope_bits.append(f"focus: {focus.strip()}")
    # These lines form ONE markdown paragraph, so every line but the last needs a
    # two-space hard break or they render as a single run-on line. This is the idiom
    # `literature-digest` uses; `github-digest` omits it and its Connectors and Markers
    # lines are visibly joined on the published page. Trailing whitespace here is
    # load-bearing — do not let an editor or linter strip it.
    header_lines = ["**Scope:** " + " · ".join(scope_bits)]
    connector_line = render_connectors(connectors)
    if connector_line:
        header_lines.append(connector_line)
    if incomplete_sweep:
        # Loud and in the header, not buried in a footer: a report produced from a
        # partial sweep must never be mistaken for a complete one.
        header_lines.append("**⚠️ Incomplete sweep — rendered with "
                            "`--allow-incomplete-sweep`:** " + incomplete_sweep)
    if unchecked:
        header_lines.append(f"**⚠️ Not fact-checked — rendered with "
                            f"`--skip-fact-check`:** {unchecked} of {n} event"
                            f"{'s' if n != 1 else ''} not re-read against the official page")
    header_lines.append(MARKER_LEGEND)
    lines.extend(line + "  " for line in header_lines[:-1])
    lines.append(header_lines[-1])
    lines.append("")

    if not events:
        # Under the monthly cadence this is a normal outcome, not a failure: everything
        # in the window was already reported in an earlier digest. Say so, so an empty
        # report is not mistaken for a broken sweep. Whether to publish it at all is the
        # user's call at Step 7a.
        lines.append("_No new events this cycle — everything found in the window was "
                     "already covered by an earlier digest. Reported honestly rather than "
                     "padded._")
        lines.append("")
        return "\n".join(lines)

    today_date = parse_date(today) if today else parse_date(date_from)
    closed = {id(e): registration_closed(e, today_date) for e in events}
    actionable = [e for e in events if not closed[id(e)]]

    lines.extend(build_act_now(actionable, today_date))

    table_header = (
        "| Event | Markers | Dates | Location | Format · Type | Cost | Bursary | Priority | "
        "Engagement | Why it matters (priority · action) |\n"
        "|---|---|---|---|---|---|---|---|---|---|"
    )

    # Events whose date is beyond the window (kept only for an in-window deadline) and
    # events whose registration has closed each render in their own section, not mixed
    # into the grouped tables.
    undated_events = [e for e in events if e.get("undated")]
    dated = [e for e in events if not e.get("undated")]
    in_window_events = [e for e in dated if not e.get("beyond_window") and not closed[id(e)]]
    beyond_events = [e for e in dated if e.get("beyond_window") and not closed[id(e)]]
    closed_events = [e for e in dated if closed[id(e)]]

    # Virtual/online events are pulled out into their own section at the end (not a place).
    virtual_events = [e for e in in_window_events if is_virtual(e)]
    located_events = [e for e in in_window_events if not is_virtual(e)]

    if group_by == "continent":
        # Two-level: continent (##) → theme (###) within each continent.
        cont_buckets = {c: [] for c in CONTINENT_ORDER}
        cont_other = []
        for event in located_events:
            c = continent_of(event)
            (cont_buckets[c] if c in cont_buckets else cont_other).append(event)
        for cont in CONTINENT_ORDER:
            if not cont_buckets[cont]:
                continue
            lines.append(f"## {cont}")
            lines.append("")
            render_theme_tables(lines, cont_buckets[cont], table_header, heading="###")
        if cont_other:
            lines.append("## Other")
            lines.append("")
            render_theme_tables(lines, cont_other, table_header, heading="###")
    else:
        # Single level: theme.
        render_theme_tables(lines, located_events, table_header, heading="##")

    # Beyond-window events, soonest in-window deadline first.
    if beyond_events:
        beyond_events.sort(key=lambda e: (e.get("deadlines_in_window") or [{"date": "9999-99-99"}])[0]["date"])
        lines.append("## Beyond the window — event is later, but a deadline is open now")
        lines.append("")
        lines.append(table_header)
        for event in beyond_events:
            lines.append(event_row(event))
        lines.append("")

    # Registration-closed events: still upcoming, but the door has shut.
    if closed_events:
        closed_events.sort(key=lambda e: str(e.get("start_date") or "9999"))
        lines.append("## Registration closed — event still upcoming, but you can no longer register")
        lines.append("")
        lines.append(table_header)
        for event in closed_events:
            lines.append(event_row(event))
        lines.append("")

    # Team-shared events whose official page has not announced dates yet. They cannot be
    # date-sorted or window-filtered, so they get their own section rather than being
    # dropped (SKILL.md Step 2a) or given an invented date.
    if undated_events:
        undated_events.sort(key=lambda e: str(e.get("name", "")).lower())
        lines.append("## Shared by the team — dates not yet announced")
        lines.append("")
        lines.append("_Shared by a colleague in Slack and kept on their recommendation; the "
                     "official page has no dates yet, so these are unverified by "
                     "construction. Watch rather than plan around._")
        lines.append("")
        lines.append(table_header)
        for event in undated_events:
            lines.append(event_row(event))
        lines.append("")

    # Virtual / online events — no physical location, so a single section at the end.
    if virtual_events:
        virtual_events.sort(key=lambda e: str(e.get("start_date") or "9999"))
        lines.append("## Virtual / online")
        lines.append("")
        lines.append(table_header)
        for event in virtual_events:
            lines.append(event_row(event))
        lines.append("")

    # Deadlines callout — every typed deadline inside the window, soonest first.
    # (Closed-registration events are excluded; their deadlines are no longer actionable.)
    deadline_rows = []
    for event in actionable:
        name = esc(event.get("name"))
        url = event.get("url", "")
        link = f"[{name}]({url})" if url else name
        for d in event.get("deadlines_in_window", []):
            label = DEADLINE_LABELS.get(d["type"], d["type"])
            deadline_rows.append((d["date"], f"- **{d['date']}** — {link} · {label}"))
    if deadline_rows:
        deadline_rows.sort(key=lambda row: row[0])
        lines.append("## Deadlines (within the window)")
        lines.extend(row for _, row in deadline_rows)
        lines.append("")

    # Coverage footer — makes it explicit which regions were searched, so an empty
    # region reads as "searched, nothing in report" rather than "forgotten".
    #
    # These counts are by REGION FOCUS, not by physical location, so they intentionally
    # will NOT match the continent section counts above: an Africa-focused event held in
    # Berlin sits in the Europe section but counts toward Africa here. The heading and
    # the note below exist so that divergence reads as designed rather than as a bug.
    if continents_searched is not None:
        counts = {}
        for event in events:
            c = focus_continent_of(event)
            counts[c] = counts.get(c, 0) + 1
        searched = {s.strip() for s in continents_searched.split(",") if s.strip()}
        lines.append("## Coverage by region focus")
        lines.append("")
        lines.append("_Counted by what each event is **about**, not where it is held — so "
                     "these totals can differ from the continent sections above._")
        lines.append("")
        for c in CONTINENT_ORDER:
            n = counts.get(c, 0)
            if n:
                note = f"{n} event{'s' if n != 1 else ''}"
            elif c in searched:
                note = "0 — searched, none in report"
            else:
                note = "0 — not searched"
            lines.append(f"- **{c}**: {note}")
        lines.append("")

    # Sweep axes — the same "make the gap visible" contract as the region footer, for the
    # mission axes rather than for geography. Answers "what did this run hunt for?",
    # which is a different question from "what did it find?".
    if axes_searched is not None:
        searched = {s.strip().lower() for s in axes_searched.split(",") if s.strip()}
        unmatched = [s for s in sorted(searched)
                     if not any(axis_swept(a, {s}) for a in AXIS_ORDER)]
        if unmatched:
            # Almost always a typo in the flag. Silence here would render a real axis as
            # "not swept" while the operator believes they passed it.
            warn("--axes-searched values matched no known axis: "
                 + ", ".join(unmatched)
                 + f" (known axes: {', '.join(AXIS_ORDER)})")
        lines.append("## Sweep axes")
        lines.append("")
        lines.append("_What this run **queried**, not what it found. An axis marked not "
                     "swept is a known gap in this run rather than an empty field._")
        lines.append("")
        for a in AXIS_ORDER:
            lines.append(f"- **{a}**: {'swept' if axis_swept(a, searched) else 'not swept'}")
        lines.append("")

    # Footer notes. Both are content-gated, so a clean report ends without a rule.
    #
    # Attribution lives here rather than in the table: the row is already ten columns
    # wide, and crediting a colleague is a footnote-shaped fact, not a sortable field.
    footer = []
    if any(not e.get("verified", True) for e in events):
        footer.append("† Not confirmed on the official page — details come from secondary "
                      "sources, or, for a team-shared event, could not be verified at all. "
                      "Verify before acting.")
    shared = [e for e in events if e.get("shared_by")]
    if shared:
        if footer:
            footer.append("")
        footer.append("💬 Shared by the team rather than found by the automated sweep:")
        for event in sorted(shared, key=lambda e: str(e.get("start_date") or "9999")):
            # No `@` prefix: shared_by is the sharer's display name (fetch_slack.py
            # prefers user_real_name), so "@Jane Doe" would render as a broken mention
            # on a public page rather than a Slack handle.
            footer.append(f"- {esc(event.get('name'))} — {esc(event.get('shared_by'))}")
    if footer:
        lines.append("---")
        lines.extend(footer)
        lines.append("")

    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Render the event report markdown.")
    parser.add_argument("--in", dest="infile", required=True, help="cleaned event JSON")
    parser.add_argument("--out", dest="outfile", required=True, help="output markdown path")
    parser.add_argument("--focus", default="", help="focus string for the title")
    parser.add_argument("--from", dest="date_from", default="", help="window start YYYY-MM-DD")
    parser.add_argument("--to", dest="date_to", default="", help="window end YYYY-MM-DD")
    parser.add_argument("--swept", type=int, default=None, help="number of sources swept")
    parser.add_argument("--today", default="", help="reference date for the Act-now countdown "
                        "(YYYY-MM-DD); defaults to --from")
    parser.add_argument("--group-by", dest="group_by", choices=["theme", "continent"],
                        default="continent", help="section the report by continent (default) or by theme")
    parser.add_argument("--continents-searched", dest="continents_searched", default=None,
                        help="comma-separated continents you actually queried; adds a "
                             "'Coverage by region focus' footer so empty regions read as "
                             "searched-but-empty, not forgotten")
    parser.add_argument("--axes-searched", dest="axes_searched", default=None,
                        help="comma-separated mission axes you actually queried in Step 2's "
                             "axis pass; adds a 'Sweep axes' section so an unqueried "
                             f"pathogen or method reads as a gap. Known: {', '.join(AXIS_ORDER)}")
    parser.add_argument("--connectors", default=None,
                        help='connector status for the header line, e.g. "web:ok,slack:down". '
                             "Omit to leave the Connectors line out entirely rather than "
                             "implying every connector was healthy.")
    parser.add_argument("--allow-incomplete-sweep", dest="allow_incomplete",
                        action="store_true",
                        help="render even though some continents/axes were not queried. "
                             "Use only when a sweep genuinely could not be completed; the "
                             "report is stamped with a visible incomplete-sweep warning.")
    parser.add_argument("--skip-fact-check", dest="skip_fact_check", action="store_true",
                        help="render even though some events carry no fact_check stamp "
                             "(SKILL.md Step 6b). The report is stamped with a visible "
                             "warning; never publish it without saying why.")
    args = parser.parse_args(argv)

    # Every continent and every axis is a FLOOR, enforced here rather than trusted to
    # prose. Step 2 said so twice and a run skipped ML methods, Asia and Oceania anyway;
    # the footers then reported the gap honestly, which only helps someone who reads
    # them. Refusing to render is what actually prevents a partial sweep shipping as a
    # complete report. "Swept" means queried, not found — an axis that returned nothing
    # is still swept, so completeness costs a query, never a fabricated event.
    missing_c, missing_a = sweep_gaps(args.continents_searched, args.axes_searched)
    incomplete_note = None
    if missing_c or missing_a:
        bits = []
        if missing_a:
            bits.append("axes not queried: " + ", ".join(missing_a))
        if missing_c:
            bits.append("continents not searched: " + ", ".join(missing_c))
        incomplete_note = " · ".join(bits)
        if not args.allow_incomplete:
            print("ERROR: incomplete sweep — refusing to render.", file=sys.stderr)
            for bit in bits:
                print(f"  - {bit}", file=sys.stderr)
            print("Go run those queries. An axis or continent that returns nothing is "
                  "still 'swept' — say so and pass it.", file=sys.stderr)
            print("If the sweep genuinely could not be completed, re-run with "
                  "--allow-incomplete-sweep; the report will carry a visible warning.",
                  file=sys.stderr)
            sys.exit(1)
        warn("rendering an INCOMPLETE sweep (--allow-incomplete-sweep): " + incomplete_note)

    events = read_json(args.infile)
    if not isinstance(events, list):
        print("ERROR: input JSON must be an array of event objects", file=sys.stderr)
        sys.exit(1)

    # Guard: a caller passing a still-dirty pool would produce a misleading report.
    # Events flagged `undated` are the one legitimate exception — team-shared entries
    # whose official page has published no dates yet (SKILL.md Step 2a). filter_and_sort
    # sets that flag deliberately, so it means "checked and genuinely dateless", not
    # "unprocessed".
    for event in events:
        if event.get("undated"):
            continue
        if parse_date(event.get("start_date")) is None:
            print(f"ERROR: event {event.get('name')!r} has no valid start_date; "
                  "run filter_and_sort.py first", file=sys.stderr)
            sys.exit(1)

    # Step 6b's independent re-read, enforced like the sweep floors above: a report whose
    # events were never re-read against their official pages must not pass for one that was.
    unchecked, inconsistent = fact_check_problems(events)
    # A checked-and-unverifiable event that still claims `verified` would render without
    # its †. That is a data error, not a skipped check, so --skip-fact-check never covers it.
    if inconsistent:
        print("ERROR: fact_check and verified disagree — refusing to render.", file=sys.stderr)
        for problem in inconsistent:
            print(f"  - {problem}", file=sys.stderr)
        sys.exit(1)
    if unchecked:
        if not args.skip_fact_check:
            print("ERROR: events not fact-checked — refusing to render "
                  "(SKILL.md Step 6b).", file=sys.stderr)
            for problem in unchecked:
                print(f"  - {problem}", file=sys.stderr)
            print("Run the fact-check, apply its corrections to the pool, stamp each event "
                  "and re-run filter_and_sort.py. To render anyway, pass --skip-fact-check; "
                  "the report will carry a visible warning.", file=sys.stderr)
            sys.exit(1)
        warn(f"rendering {len(unchecked)} event(s) WITHOUT a valid fact_check stamp "
             "(--skip-fact-check)")

    markdown = render(events, args.focus, args.date_from, args.date_to, args.swept,
                      today=args.today or args.date_from, group_by=args.group_by,
                      continents_searched=args.continents_searched,
                      axes_searched=args.axes_searched,
                      connectors=args.connectors,
                      incomplete_sweep=incomplete_note if args.allow_incomplete else None,
                      unchecked=len(unchecked) if unchecked else None)
    with open(args.outfile, "w", encoding="utf-8") as handle:
        handle.write(markdown)
    print(args.outfile)
    return 0


if __name__ == "__main__":
    sys.exit(main())

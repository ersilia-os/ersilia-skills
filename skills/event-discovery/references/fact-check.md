# Fact-check — the independent re-read before review (Step 6b)

Every event in the report is re-read against its official page by an agent that did not
find it, after Step 6 and before rendering. `render_report.py` refuses to render an event
that carries no `fact_check` stamp, so the step cannot be skipped silently.

## Why this exists

Step 3 already says to verify every event, and on 2026-12-03 every event had passed it:
fetched by the sweep agent and either confirmed or flagged †. An independent re-read of the 25 events in that run
still changed **17** of them before publication: 16 corrected, and one left unverifiable
with a missing deadline added. Start dates all held; one end date did not. What was
wrong is mostly what Step 3's checklist does not look at closely:

| Error class | Examples from 2026-12-03 |
|---|---|
| Claims in `why_ersilia` the page does not make | "no drug-discovery track" (IUBMB and APBJC both have one); "50 años" subtitle; "largest tropical-medicine meeting"; "residential"; "bolted onto the congress" |
| `Unknown` or `{}` where the page publishes the value | fees for SEQT, IMARI, IUBMB and DMCCB; deadlines for SEQT, DMCCB and the antimicrobial-peptides GRC (3 Jan) |
| A wrong deadline | APBJC abstracts 4 June, not 3 May |
| An aggregator contradicting the organiser | EuroChemBio ends 8 Oct on its own site, 10 Oct on the federation's listing |
| A support offer that has already closed | EMBO fee waivers and travel grants, closed with the abstract call |
| A deadline under the wrong label | the OpenADMET final submission recorded as "registration" |
| A weak URL | society homepage, past-meetings list, series page, a site with a broken certificate |

The common cause is that the sweep agent writes the prose while it searches, from search
snippets and memory as much as from the page. A checker that reads only the page, and
reads it before it sees the claim, catches what the author cannot.

## How to run it

1. **Split** the cleaned events: `python scripts/prepare_fact_check.py --in
   /tmp/events_clean.json --out-dir /tmp/factcheck`. Six events per batch.
2. **One fresh agent per batch, in parallel**, each given the brief below with its batch
   path. Use a general-purpose agent: it needs `WebFetch` and a little `WebSearch` for
   blocked sites. Never a fork — a fork inherits the sweep's context and with it the
   same assumptions.
3. **Budget**: at most 8 `WebSearch` calls per checker. The session shares about 200 with
   the sweep, which typically uses 140.
4. **Apply** each correction to the **pool** (`/tmp/events_pool.json`), never to the
   rendered markdown, and stamp every event (below). Then re-run Step 6 and Step 6a.
5. **Report** the result at Step 7a: how many events were confirmed, corrected and left
   unverifiable, and the corrections that changed what a reader would do.

## The stamp

Every event that was sent to a checker — the cleaned set, which is what will be published —
gets the stamp below, in its pool entry. Events that Step 6 dropped (out of the window,
already seen) were never re-read, so they get no stamp: if a later change brings one back
into the cleaned set, the renderer then refuses it until it has been checked.

```json
"fact_check": {"date": "2026-12-03", "verdict": "corrected", "note": "APBJC abstract deadline 3 May → 4 June"}
```

- `verdict` is one of `confirmed` (nothing changed), `corrected` (one or more fields
  fixed), `unverifiable` (no readable source confirms the event's core facts).
- The checker reports in its own words; map them as follows. **CORRECT** → `confirmed`.
  **ERRORS** → `corrected`, once you have applied the fixes (if a fix leaves the core facts
  unconfirmed, `unverifiable`). **UNVERIFIABLE** → `unverifiable`. Never copy the checker's
  word into the stamp: the renderer accepts only the three stamp values.
- An `unverifiable` event must have `verified: false`, so it renders with †. The renderer
  refuses the combination `unverifiable` + `verified: true`.
- `note` is for the reviewer at Step 7a, not for the report. It never renders.
- A checker's "unsupported" finding is a correction: drop or soften the claim. Never keep
  a claim because it is probably true.

## The checker brief

Give it verbatim, with the batch path filled in.

```text
You are fact-checking an event digest before it is published publicly. Read <BATCH PATH> —
each entry is an event as the draft states it.

For EACH event:
1. WebFetch its `url`. First, without looking at the draft's values, note what the page
   itself states: official name, edition/year, exact dates, city/country/venue, format
   (in-person/hybrid/virtual), cost, bursaries/travel support, and every deadline
   (abstract, early-bird, registration, bursary/application). Confirm the page is for the
   claimed year/edition, not a series homepage or a past edition. Follow the page's own
   links to registration, fees, important-dates and programme pages: fees and deadlines
   are usually there, not on the landing page.
2. Then compare against the draft entry, field by field: name, start_date, end_date,
   location, country, format, cost, bursary, deadlines, and every factual claim inside
   `why_ersilia` (speakers, organisers, topics, tracks, numbers, "free", "first", "no X
   track", etc.). A negative claim ("no drug-discovery track") needs the programme page,
   not the landing page.
3. Flag any field marked Unknown or empty that the official site actually publishes, any
   support offer or deadline that has already closed but reads as open, and any deadline
   whose label (abstract / early-bird / registration / bursary) does not match what the
   page calls it.
4. If the page cannot be fetched (403/404/timeout/certificate error), try another official
   page of the same organiser, then at most 2 WebSearch queries per event. Hard cap: 8
   WebSearch calls in total. Never infer a fact that no source states.

Report, per event: a verdict (CORRECT / ERRORS / UNVERIFIABLE), and for each wrong,
unsupported, missing or unverifiable field: the draft's value, what the source says
(quote it briefly), and the source URL. Keep correct fields to a single "all other fields
confirmed" line. Note if the URL itself is a poor choice (aggregator, generic homepage,
wrong edition, broken certificate) and give a better official URL if you find one.
```

The brief lists claims to check, not conclusions to confirm. Do not add "we think X is
wrong" to it: a checker handed a hypothesis tends to return it confirmed.

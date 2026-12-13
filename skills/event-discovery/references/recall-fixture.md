# Recall fixture — events the sweep must keep finding

A regression net for **discovery**, not a measure of recall. Every improvement to
`event-sources.md` or to Step 2's axis pass is unverifiable without it: a sweep that
quietly gets worse produces a thin report, and a thin report is indistinguishable from a
quiet month.

Graded by `scripts/check_recall.py` (SKILL.md Step 6a). It **warns, it never blocks** —
unlike the sweep-completeness gate in `render_report.py`. A missing query is always the
operator's fault and always fixable by running it; a fixture miss may just mean the event
moved, was renamed, or stopped existing. A check that blocks on legitimate misses is a
check people learn to bypass.

**Matching is by event name**, normalised and year-stripped via
`filter_and_sort.normalise_series_key` so the fixture cannot drift from the skill's own
notion of event identity — then compared as a **token subset**, not for equality. Rows here
abbreviate ("EMBO Workshop — mycobacterial infections" for a title that runs to fifteen
words), and demanding the full title would produce false misses and force this file to be
re-copied verbatim whenever an organiser rewords a subtitle. Keep every row to **two or
more distinctive words**; a one-word entry is rejected as unsafe to match.

**Every word in a row must appear in the event's own name**, so leave out what the sweep
may not record there: edition numbers ("21st"), meeting codes ("J2-2028"), acronyms in
parentheses ("ECA"), the city, and the year (which is stripped anyway). One stray word
makes a row unmatchable, which for a "must exclude" row means a cut event can return to the
report without the check noticing.

Location is reported on mismatch but never causes a miss: the question is "did the sweep
find this event", not "did it word the venue identically".

## Maintenance — this file rots if left alone

- **Entries expire on their event date.** `check_recall.py` reports expired rows as
  *needs replacing*, never as misses. An expired entry left in place is a false alarm, and
  false alarms are how a check gets ignored.
- **Cap it at ~20 rows.** Prefer an entry that exercises a *specific* axis or rule over one
  that merely happened to be found. This is not a copy of the back catalogue.
- **Replace, don't just delete.** When an entry expires, add the next edition of the same
  series, or another event that exercises the same lever.

## Must find

Graded against the **candidate pool** (`/tmp/events_pool.json`) — what the sweep found,
before the window filter and before the ledger suppresses already-seen editions. Grading
the finished report instead would make every entry start failing the month after it first
appeared.

| Event | Location | Event date | Should be found by | Note |
|---|---|---|---|---|
| EDCTP Forum 2027 | Madrid, Spain | 2027-04-05 | news feeds · deadline axis · EDCTP3 row | The original miss that prompted all of §7. If this ever goes missing again, the recall work has regressed. |
| Tuberculosis Drug Discovery and Development (Gordon Research Conference 2027) | Castelldefels, Barcelona, Spain | 2027-07-18 | TB axis · Spain axis · grc.org row | Found by the TB axis, not by Pass A's Gordon row — exercises the axis pass specifically. |
| 9th Pan-African Malaria Conference (PAMC 9, MIM Society) | Kigali, Rwanda | 2027-04-26 | malaria axis | Only Africa entry in the 2026-08-19 run; also the only test of the malaria axis. |
| ESCMID Global 2027 | Stockholm, Sweden | 2027-04-09 | AMR axis | The AMR venue whose absence proved the pathogen list was a filter and never a search axis. |
| 2nd Theodor Bilharz Conference | Leiden, Netherlands | 2027-06-09 | schistosomiasis axis | S. mansoni had no venue in any earlier report. |
| BSP Trypanosomiasis & Leishmaniasis Seminar 2027 | Antwerp, Belgium | 2027-09-14 | Leishmania/Chagas axis | Replaced FLAP 2026 on 2026-11-02. Found only by the kinetoplastid query, not by any source row. |
| AI4DD — AI for Drug Discovery (NeurIPS 2026 workshop) | Sydney, Australia | 2026-12-11 | ML methods axis | Only Oceania entry, and the proof the rewritten ML-methods hint finds workshops rather than arXiv papers. |
| Barcelona Health Innovation Week 2027 | Barcelona, Spain | 2027-02-15 | Spain axis · Biocat row | Replaced MozFest 2026 on 2026-11-02: the same lever, a priority-4-only event kept on Spanish reachability, and confirmed as a keep at review. |
| ECTMIH 2027 — European Congress on Tropical Medicine and International Health | Barcelona, Spain | 2027-10-25 | Spain axis · FESTMIH / ISGlobal rows | The top pick of 2026-11-02, found by two independent slices. Was a must-exclude while it sat beyond the window. |
| Tuberculosis Basic Science Addressing Clinical Needs | London, United Kingdom | 2027-03-01 | TB axis · Keystone row | Replaced the 2026 EMBO mycobacterial-infections workshop on 2026-12-03, as the TB-in-Europe test; found by the pathogen slice. |
| Mechanisms of drug resistance and tolerance | Heidelberg, Germany | 2027-03-09 | EMBO row · AMR axis | Replaced the same EMBO workshop's other lever on 2026-12-03: no EMBO TB meeting was announced for 2027. |
| Digital chemistry discovery Faraday Discussion | Edinburgh, United Kingdom | 2027-09-08 | ML methods axis · open-deadlines axis | Replaced AI4Sci 2026 on 2026-12-03 (no 2027 edition announced yet); found by two slices, with an abstract deadline months ahead. |

## Must exclude — and the rule that should exclude it

Graded against the **cleaned set** (`/tmp/events_clean.json`), because these test the
window and filter rules that run *after* the pool is written.

| Event | Location | Event date | Rule | Note |
|---|---|---|---|---|
| Symposium on Frontiers in Molecular Science | Barcelona, Spain | 2027-09-14 | review call — MDPI / Sciforum | Cut at the 2026-11-02 review. In Barcelona and on-topic, so it tests that the MDPI call outranks reachability. |
| Electronic Conference on Antibiotics | Virtual | 2027-06-23 | review call — MDPI / Sciforum | Cut at the 2026-11-02 review. |
| Keystone Biosecurity Infectious Diseases | Hanoi, Vietnam | 2027-09-20 | review call — viral / biosecurity | Cut at the 2026-11-02 review. In an LMIC, so it tests that 🌍 does not rescue an off-mission topic. |
| CUGH Global Health | Lima, Peru | 2027-02-25 | review call — global-health consortium, no drug discovery | Cut at the 2026-11-02 review. |
| EFMC Short Course Medicinal Chemistry | Oegstgeest, Netherlands | 2027-04-11 | review call — wet-lab med-chem short course | Cut at the 2026-12-03 review. |

## Must never become an event

Graded against the **candidate pool**. These are drawn from the Slack path, where the
input is deterministic: `#general`'s history is stable, so the same links recur every run.
A negative drawn from the web sweep would be vacuous — it only bites if the sweep happens
to encounter that exact item.

| Link or title | Shared by | Rule | Note |
|---|---|---|---|
| medium.com/blog/write-for-humans-not-algorithms | Arnau Comajuncosa | participation test — blog post | The case that proved §2.2's unconditional bypass was unsafe on a mixed channel. |
| devpolicy.org/a-not-for-profit-medicine-development-model | Gemma Turon | participation test — article | Relevant reading, not a convening. |
| pubs.acs.org/jmcmar — Bridging the AI Divide in Drug Discovery | Inés Vicente Navarro | participation test — paper | Ersilia's own publication. |
| incubator.ersilia.io | Inés Vicente Navarro | our own programme, not an event to attend | Passes the participation test as a cohort programme, but we do not apply to ourselves. Judgement call, surfaced at Step 7a rather than silently dropped. |
| AI Congress Barcelona | — | Not in scope — general tech conference | In Barcelona, so it tests that geography alone never admits an event. |

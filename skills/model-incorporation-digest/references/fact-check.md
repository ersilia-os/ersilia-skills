# Fact-check — the independent re-read before review (Step 3a)

Every model's row is re-read against its sources by an agent that did not write it, after
the paragraphs are written and before the digest is shown to anyone. `render_report.py`
puts a DRAFT banner on any digest with an unstamped model and exits non-zero, and
`upload_digest.py` refuses a file with that banner, so the step cannot be skipped by
accident.

## Why this exists

A paragraph is written by the same agent that resolved the authors and read the abstract,
and it checks its own work against the same sources it wrote from. That catches typos, not
misreadings.

The case that prompted this, on 2026-12-03, was `eos9bll` (pKasso). Reading only the paper
PDF, the run concluded that the model's `Description` misattributed its 0.61 mean
absolute error, and told the user so. The incorporation PR, which nobody had opened, held a
six-benchmark table showing that the authors' own fold-2 predictions average 0.611 and
Ersilia's CPU run 0.619. The claim was wrong, and so was half the paragraph built on it.
The same day, an independent re-read of the event digest changed 17 of 25 entries that
had already been marked verified.

## What gets checked

For each model, the checker reads the row's claims and confirms each one against a source:

| Claim | Sources, in order |
|---|---|
| The byline: first author's name (spelling, diacritics, order), institution | the paper's author block; OpenAlex/Crossref are not enough on their own (see `author-lookup.md`) |
| Venue and year, "preprint" | the DOI landing page |
| What the model does, its inputs and outputs | the model repo's `metadata.yml` and code; the paper |
| What it was trained on, and at what scale | the paper; for `Replicated` / `Internal`, the repo's `model/framework/fit/` and the PR |
| Every number (metrics, dataset sizes, benchmark counts) | the paper, its supplement or data deposit, and the incorporation PR's reproduction notes — say which source the number is from |
| What the served configuration is, and anything Ersilia changed | the model repo's `main.py` and the incorporation PR body |
| The credit wording | `attribution-rules.md`: authors get the science verbs, Ersilia the packaging verbs; a `Replicated` / `Internal` model must say Ersilia trained it |
| Links | the Paper and Code links resolve, and to the right record |

Where to find the sources:

- **The paper**: `publication.doi_url`. The PDF is in the `ersilia_models_articles` Drive
  folder as `<id>.pdf` (or a joined name such as `eosA_eosB.pdf`), deposited by
  `/model-incorporation-release`. Prefer it when the publisher page blocks automated
  reading.
- **The incorporation PR**: `gh pr list -R ersilia-os/<id> --state merged`, then
  `gh pr view <n> -R ersilia-os/<id>`. It records what was run, what was reproduced and what
  Ersilia changed.
- **The model repo**: `gh api repos/ersilia-os/<id>/contents/metadata.yml` and the code
  under `model/framework/`.

## How to run it

1. Group the month's models, about four per checker. A month of one model is one checker.
2. Launch one **fresh general-purpose agent per group, in parallel**, with the brief below.
   Not a fork: it would inherit the run's own reading of the sources. The brief caps each
   checker at 6 `WebSearch` calls, because the session shares about 200.
3. Apply corrections to the **context JSON**, never to the rendered markdown, then stamp
   each record:

   ```json
   "fact_check": {"date": "2026-12-03", "verdict": "corrected", "note": "0.61 is the five-fold ensemble; fold 2 is 0.611 per PR #1"}
   ```

   `verdict` is `confirmed`, `corrected` or `unverifiable`. The checker reports in its own
   words; map them: **CORRECT** → `confirmed`, **ERRORS** → `corrected` once you have applied
   the fixes, **UNVERIFIABLE** → `unverifiable`. Never copy the checker's word into the
   stamp: the renderer accepts only the three stamp values. `note` is for the reviewer and
   never renders. An unsupported claim is removed or softened, not kept because it is
   probably true. An `unverifiable` stamp means a source could not be read; say which at
   Step 6. The row then renders with † and a footnote saying its claims are unconfirmed,
   as the event digest does, so it never reads as a checked one.
4. Re-render. Report the result at Step 6.

## The checker brief

Give it verbatim, with the three placeholders filled in: `<CONTEXT PATH>`, `<IDS>`, and
`<SKILL DIR>`, the absolute path of this skill's folder in the checkout running it (the
folder holding `SKILL.md`).

```text
You are fact-checking rows of Ersilia's monthly model-incorporation digest before it is
published publicly. Read <CONTEXT PATH> and check the models <IDS>. For each model, the
row asserts: the `summary` paragraph, the byline (first author in `credit.authors[0]`,
`credit.lead_institutions`), the venue (`publication.journal`, `publication.year`), the
title, and the links (`publication.doi_url`, `model.source_code`).

Also read <SKILL DIR>/references/fact-check.md ("What gets checked" and "Where to find
the sources") and <SKILL DIR>/references/attribution-rules.md.

For EACH model:
1. Before reading the summary, read the sources: the paper (DOI page, or <id>.pdf in the
   ersilia_models_articles Drive folder, ID 1_3ZY6-sFZnW0gWanxn9uHOHgkyfgmBHU), the
   incorporation PR on ersilia-os/<id> (gh pr list / gh pr view), and the repo's
   metadata.yml and model/framework code. Note what they say about: who wrote the paper
   and where, what the model does, its training data, its reported results, the exact
   configuration Ersilia serves, and anything Ersilia reproduced or changed.
2. Then compare against the row, claim by claim, including every number. For each number
   say which source states it (paper text, supplement/data deposit, or the PR's
   reproduction) and whether it is for the configuration Ersilia serves.
3. Check the credit wording against attribution-rules.md, and the Source Type handling.

Report, per model: a verdict (CORRECT / ERRORS / UNVERIFIABLE), and for each wrong,
unsupported or unverifiable claim: what the row says, what the source says (quote it
briefly), and where. Keep correct claims to a single "all other claims confirmed" line.
Never infer a fact no source states. Hard cap: 6 WebSearch calls in total; prefer the
Drive PDF, gh and the DOI page, which need none.
```

The brief lists claims to check, not conclusions to confirm. Do not add "we think X is
wrong" to it: a checker handed a hypothesis tends to return it confirmed.

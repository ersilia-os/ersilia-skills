---
name: literature-digest
description: >
  Produce the weekly Ersilia literature digest. Primary mission: surface every model
  and dataset that could plausibly join the Ersilia Model Hub — across all six Hub
  task families (Property prediction, Activity prediction, Featurization, Projection,
  Similarity search, Generation), with antimicrobial / antipathogen drug discovery as
  the most-prioritised disease lens. Secondary mission: keep the team current on
  agentic AI for science, automation in chemistry, open-source drug discovery, and
  global health. Apply an explicit LMIC and decolonisation lens throughout. Use this
  skill whenever the user asks to prepare, run, or refresh the literature digest.
  Triggers include: "weekly literature digest", "literature digest for Ersilia",
  "/literature-digest", "lit digest this week", "what did we miss last week", "digest
  the literature". Always use this skill for digest requests even if the ask seems
  simple.
---

# Ersilia Literature Digest

You produce the weekly literature digest for **Ersilia Open Source Initiative** — a
curated markdown file whose primary job is to **hunt for models and datasets the
Ersilia Model Hub could incorporate**, and whose secondary job is to give the team
contextual reading on antimicrobial / antipathogen drug discovery, agentic AI for
science, automation in chemistry, open-source drug discovery, and global health.

The digest is read by the whole Ersilia team. Assume shared internal context (Hub,
H3D, GC-ADDA, Chemical Checker, Boltz-2, etc.) but write so a new team scientist can
follow.

The relevance bar has **two missions**, both required reading every week:

- **Mission A — Hub candidates.** Find every paper, preprint, repo, or release in the
  window that could become an Ersilia Model Hub entry: an open small-molecule-input
  model (Property / Activity / Featurization / Projection / Similarity / Generation),
  or an openly-released large dataset that the Hub could train or benchmark on.
  Antimicrobial / antipathogen / AMR / NTD work earns an editorial bump but is *not*
  required — generic chemistry foundation models, ADMET predictors, generative
  systems, and chemical-space tools belong here too.
- **Mission B — Context.** Cover the week's signal on antimicrobial / antipathogen
  drug discovery (disease biology, AMR policy, target work), agentic AI for science
  (multi-agent research systems, scientific copilots, AI Scientist lineage),
  automation in chemistry (self-driving labs, autonomous synthesis, robotic
  chemistry), open-source drug discovery (DNDi, MMV, OSM, GC-ADDA, H3D outputs), and
  global health.

Apply an equity lens cross-cutting both missions — LMIC-led work (per
`references/lmic-countries.md`) gets the 🌍 marker and a ranking bonus.

---

## Inputs

The user will invoke this skill with:

- (optional) a date range, e.g. `--from 2026-05-13 --to 2026-05-20`. Default: the last 7
  days ending today.
- (optional) `--out <path>` to override the local staging path. Default:
  `digests/YY-MM-DD-literature-digest.md` (end date of the window, 2-digit year)
  relative to this skill folder. For 2026-05-21 the file is
  `26-05-21-literature-digest.md`. The local file is a working copy; the canonical
  home is the remote repo `ersilia-os/digests` at
  `literature/YY-MM-DD-literature-digest.md` (Step 8).
- (optional) `--force` to override the recent-digest guards in Step 0.
- (optional) `--dry-run` to fetch and rank but not write the digest file (used for testing).

If anything is unclear, ask one focused question before proceeding. Never invent missing
inputs.

---

## Workflow

Run the steps in order. Track progress with `TaskCreate` / `TaskUpdate` if the run is
non-trivial.

### Step 0 — Pre-flight checks (two hard gates)

**Gate A — required MCPs.** The Slack MCP (workspace `ersilia-workspace`) and the
Gmail MCP must both be available in this session. These are the two highest-signal
sources for the digest, and the spec explicitly forbids generating a digest without
them. To verify, attempt one cheap read against each:

- Slack: `slack_search_channels` with `query="literature"`. If it errors with
  "MCP not available" / "tool not found" / similar, treat it as missing.
- Gmail: `search_threads` with `query="newer_than:1d"` (any small query). Same
  failure modes.

If **either** check fails, **STOP**. Tell the user which MCP is unavailable and
refuse to proceed. Do not fetch from any other source either — a digest without
Slack and Gmail is not a digest we ship. The user can re-invoke once the MCPs are
connected.

**Known Gmail failure (2026-11-02).** `Incompatible auth server: does not support dynamic
client registration` means the `claude-for-nonprofits` plugin's Gmail server is active. It
shares a URL with the claude.ai Gmail connector, so Claude Code hides the connector
(`/mcp` → "Show unused connectors" lists it as hidden). Tell the user to disable that plugin in
`/plugins`, run `/reload-plugins`, and re-invoke. The working tools are named
`mcp__claude_ai_Gmail__*`. The same plugin shadows the Google Calendar connector.

**Gate B — references not stale.** Check whether the skill's reference files are
overdue for their quarterly refresh:

```bash
python scripts/check_references_freshness.py
```

- If the script prints `OK`, continue.
- If the script prints `DUE`, the references are past their 90-day refresh
  cadence. **Pause** the run and tell the user. Offer two choices: (a) run the
  refresh procedure documented in `references/refresh-procedure.md` now (it
  re-derives the topic / author / journal / Hub priors from the Hub catalogue,
  Slack `#literature`, Google Drive grants, and Gmail Scholar alerts), or
  (b) explicitly defer and proceed with stale references — record the deferral
  in `references/_state.json`'s `refresh_log` with an explanatory note. Never
  refresh silently; the changes are editorial.
- The freshness check is non-fatal (exit 0 in both `OK` and `DUE`) so an
  emergency digest can still ship if the user defers. Exit 1 means the state
  file itself is broken — STOP and fix that before continuing.

**Gate C — no recent digest (remote first, then local).** The digest is weekly, not
redundant — and the canonical home is the remote `ersilia-os/digests` repo, so the
remote is the authoritative check. Run both, **remote first**:

```bash
python scripts/check_remote_digest.py --days 6
python scripts/check_recent_digest.py --days 6
```

`--days 6`, not 7: the guard blocks a digest dated `d >= today - days`, so on a weekly
same-weekday cadence `--days 7` always trips on last week's digest and forces a manual
override. This matches the unattended run (see Scheduling). The remote check still
refuses to overwrite an existing file, so the narrower window does not risk clobbering.

- If `check_remote_digest.py` exits non-zero, the remote was unreachable. **STOP** —
  do not silently fall through to the local check, because a successful local run
  could clobber published work on retry. Surface the error to the user.
- If `check_remote_digest.py` prints a path on stdout, **STOP**. A digest already
  exists in the remote repo for this window. The default is **never** to run again
  — tell the user the remote path (and the html URL from stderr) and explicitly ask
  whether they want to override with `--force`. Do not assume yes.
- If `check_recent_digest.py` prints a path, **STOP** the same way (a local working
  copy exists; offer to upload the existing one instead of regenerating).
- Only if **both** checks come back empty, continue to Step 1.

The cutoff is the date encoded in the filename (`YY-MM-DD-literature-digest.md`,
or the legacy `YY-MM-DD-digest.md`), not the filesystem mtime. A digest dated within
the last 6 days blocks a new run.

### Step 1 — Load context

Read these reference files into context before fetching anything:

- `references/search-landscape.md` — topics, keywords, authors, journals, task taxonomy,
  and the ranking weights.
- `references/lmic-countries.md` — World Bank low/lower-middle income countries (the 🌍
  rule).
- `references/source-catalogue.md` — which sources are in v1 vs. deferred, and the schema
  for normalised items.
- `references/output-template.md` — exact structure of the digest file.

Do not paraphrase these — quote them when relevant.

### Step 2 — Build the seen-items set (from the remote repo)

```bash
python scripts/parse_prior_digests.py --last 8 --out /tmp/seen.txt
```

This pulls the last 8 published digests from `ersilia-os/digests/literature/` via
`gh`, downloads their bodies, and emits a flat list of DOIs, arXiv IDs, and URLs
to exclude. The **remote** repo is the source of truth — local `digests/` files
are just working copies and may be stale.

- If the remote `literature/` directory does not exist yet (first-ever run), the
  script emits an empty file and exits 0 — fine.
- On any other remote error the script exits 1. Treat that as a hard failure
  (same posture as Step 0 Gate B): without a valid seen-set, the digest could
  duplicate items already published.
- The `--also-local` flag is available for development; production runs do not
  use it.

### Step 3 — Fetch from sources (v1)

Four MVP connectors, two patterns. Run the API-based ones (bioRxiv, Europe PMC) in
parallel; the MCP-based ones (Slack, Gmail) need a two-step collection because the
MCP is not callable from Python subprocesses.

Track per-connector status (success / failure + reason) as you go — it feeds the
digest's connector semaphore (Step 7). Per-connector item counts and failure
reasons are NOT included in the digest itself; the semaphore is the only
connector signal that ships.

**API-based** — straight subprocess calls (standard library only, so any `python` works):

```bash
python scripts/fetch_biorxiv.py    --from {start} --to {end} --out /tmp/bx.json
python scripts/fetch_europepmc.py  --from {start} --to {end} --out /tmp/epmc.json
```

**Slack** — workspace handle is `ersilia-workspace`:

1. Use the Slack MCP yourself:
   - `slack_search_channels` to locate `#literature` (or the closest match — log
     the channel name).
   - `slack_read_channel` to read messages in the date range.
   - For each unique message author, optionally call `slack_read_user_profile` for
     a real name to use as attribution.
2. Save the collected messages as a JSON list to `/tmp/slack_raw.json`. Each
   message needs `text` and `ts`; include `user_real_name` (or `user_name`),
   `permalink`, and `channel_name` whenever available.

```bash
python scripts/fetch_slack.py --raw /tmp/slack_raw.json --out /tmp/slack.json
```

**Gmail** — high-signal source: Google Scholar alerts, curated newsletters,
publisher table-of-contents emails, and collaborator threads sharing links.
**Do not include the user's email address anywhere in the digest** — label the
connector by what it covers, never by the inbox it reads.

1. Use the Gmail MCP yourself, scoped to the user's inbox (the harness already knows
   which account). **The single highest-recall query is the user-maintained
   `Research-Updates` Gmail label** — they tag everything literature-relevant under
   it. Pull from it exhaustively first, then top up with the per-sender buckets if
   anything looks missing:
   - **Whole `Research-Updates` label**:
     `label:Research-Updates after:YYYY/MM/DD` (use the window start date). This
     subsumes the Scholar alerts, journal ToC ealerts (Nature/NMI/Nat Comms/Comm
     Chem/Comm Med/Comm Bio, Cell Press, eLife, Wiley/ChemMedChem, ACS journal
     alerts for JCIM/J Med Chem/ACS Med Chem Lett/ACS Infect Dis/ACS Omega,
     Lancet, BMJ, npj Digital Medicine), and the curated weekly digests
     (Semantic Scholar, The Academic Digest, *Nature Briefing*).
   - **Scholar alert fallback**: `from:scholaralerts-noreply@google.com
     newer_than:7d` (also `scholarcitations-noreply@google.com`) — use only if
     the label query returns nothing or is unavailable.
   - **Collaborator mentions**: any other thread in the window where a paper or
     code link was shared. Be conservative — only include threads whose body
     contains a DOI, arXiv ID, bioRxiv/chemRxiv URL, GitHub repo URL, or
     Hugging Face URL.

   **ToC alerts are dense.** A single NMI/JCIM/Nat Comms email contains 10–30
   paper links and may bust the MCP's per-thread output limit. When that happens
   the `get_thread` tool error message gives you the path to the on-disk dump —
   parse it with `python3` + a regex on the HTML, then verify the resulting
   DOIs/first-authors via Crossref (see step 6 below).
2. For each thread, call `get_thread` to get the body text. Assemble a JSON list
   `/tmp/gmail_raw.json` with one object per thread:
   ```json
   {"id": "...", "subject": "...", "sender": "scholaralerts-noreply@google.com",
    "sender_name": "Google Scholar Alerts", "date": "YYYY-MM-DD",
    "body_text": "...", "snippet": "...", "thread_url": "https://mail.google.com/..."}
   ```
   **Write `body_text` as one line per paper**: `Title | authors | venue | URL`. Scholar
   alerts, journal ToC emails and curated digests list many papers per thread. A line per
   paper lets `fetch_gmail.py` give each item its own title, authors and DOI. Free-form text
   makes every link inherit the thread subject. Keep the full article URL or DOI; tracking
   redirects (Springer Nature, Wiley, Mailchimp) cannot be resolved later, so decode them if
   the email shows the target. For a long ToC email that overflows the tool output, fetch the
   thread with `messageFormat=PLAIN_TEXT` and parse the on-disk dump. Reading the threads in
   parallel subagents keeps the main context small; each subagent writes its own raw JSON and
   you merge them. **Spawn those subagents on Sonnet** (`model: sonnet`). On 2026-11-30 an
   Opus extraction subagent died with `API Error: ... safeguards flagged this message ...
   [reasoning_extraction]` — the pathogen and antimicrobial vocabulary in a week of alerts
   trips the safeguards, exactly as the Scheduling section records for headless runs. That is
   not a tool error: retrying on Opus fails again, and doing the work in the main session
   fails too, because the safeguards cover it as well. Surface the error text to the user and
   re-run the step on Sonnet.
3. Then normalise:

```bash
python scripts/fetch_gmail.py --raw /tmp/gmail_raw.json --out /tmp/gmail.json
```

The normaliser deliberately drops the raw `sender` (email address) from output so
that downstream digests cannot leak it; only the human-friendly display name
survives.

**Regression self-test.** `python scripts/selftest.py` reproduces past normaliser failures
(truncated DOIs, links inheriting another paper's DOI or the thread subject). Run it after any
change to `_common.py`, `fetch_gmail.py` or `fetch_slack.py`. When a run exposes a new
normaliser bug, add a case there with the date.

**Graceful degradation for API sources only.** The two MCP sources (Slack and Gmail)
are *required* (Step 0 already gated on this); if either becomes unreachable
mid-run, that is a hard failure — abort with the same message as Gate A. The two
API sources (bioRxiv, Europe PMC) can degrade: if one errors, mark it 🔴 in the
connector semaphore and continue with the remaining three.

**Phase B / C sources** (arXiv, chemRxiv, Semantic Scholar, journal RSS, GitHub,
Hugging Face): not in MVP. If you see scripts for these in `scripts/`, run them
too; otherwise skip silently. They do not get a row in the connector semaphore
unless they actually exist as MVP connectors.

### Step 4a — Fill in missing abstracts

Gmail alert items and Slack links arrive without abstracts, and Slack titles are generic.
Resolve them from arXiv, Crossref and Europe PMC before ranking:

```bash
python scripts/enrich_abstracts.py --in /tmp/gmail.json --in /tmp/slack.json --out /tmp/enriched.json
```

Use `/tmp/enriched.json` in place of the two files in Step 4. About a third of items
resolve (the rest have no DOI or arXiv ID in the email), in about a minute. Lookups are
cached in `/tmp/abstract_cache.json`. A failed lookup leaves the item unchanged, so
this step never blocks a run.

### Step 4 — Deduplicate and rank

```bash
python scripts/dedup_and_rank.py \
  --in /tmp/bx.json --in /tmp/epmc.json --in /tmp/enriched.json \
  --seen /tmp/seen.txt \
  --landscape references/search-landscape.md \
  --lmic references/lmic-countries.md \
  --out /tmp/pool.json
```

This produces a top-~80 pool with score breakdowns. The pool is what you triage in Step 5.

The pool is not a plain top-80. Abstract-rich preprints out-score title-only items, so
the script adds every Slack item (`--pin-source slack`) and reserves 25 slots for the best
Gmail items (`--reserve gmail=25`). The score favours small-molecule fit: landscape keywords count double in the title,
generic ones ("model", "learning") are ignored, a small-molecule term in the title adds up
to +4, and an RNA / single-cell / clinical title takes -3. Even so, the score is a rough guide to Hub
fit. Before Step 5, scan the titles of the full ranked set (`--top-n 2000` writes it) for
SMILES-input models, ADMET/activity predictors and large datasets, and add what you find
to the pool. On 2026-11-10 nearly all Hub candidates sat outside the top 80.

### Step 4.5 — Supplementary web hunt (only if the pool is thin on Hub candidates)

This step is the safety net for Mission A. After `dedup_and_rank.py` writes
`/tmp/pool.json`, scan the pool and count items that look like 🤖 candidates (open
small-molecule model with code or weights, fits a Hub task) and 🗃️ candidates
(openly-released dataset, ≥10k rows, Hub-relevant endpoint). Use the
model-release-verb and dataset-release-verb signals already added by
`dedup_and_rank.py` as the cheap proxy.

If the pool has **fewer than 8 🤖 candidates** OR **fewer than 2 🗃️ candidates**,
run a bounded supplementary search using the `WebSearch` and `WebFetch` tools the
harness provides. Targets, in priority order:

1. **HuggingFace recent uploads** — `WebSearch` queries scoped to
   `site:huggingface.co/models` with tags `molecule`, `cheminformatics`,
   `chemistry`, `drug-discovery`, `protein-language-model`,
   `molecular-property-prediction`. Look for upload dates inside the digest window.
2. **GitHub trending in the last 7 days** — `WebSearch` for
   `site:github.com` + `trending` + (`cheminformatics` OR `drug-discovery` OR
   `qsar` OR `molecular-property-prediction` OR `de-novo-design` OR
   `antimicrobial`). Confirm the repo's most-recent commit is inside the window.
3. **arXiv recent submissions** — `WebSearch` for `arxiv.org` recent in
   `cs.LG` / `q-bio.BM` / `q-bio.QM` / `cs.AI` with chemistry / drug-discovery
   keywords from `search-landscape.md`'s Methods × Diseases axes.
4. **Targeted DOI / arXiv ID lookups** — if a Slack or Gmail message in the window
   mentioned a paper but the connector dropped the metadata, search the
   title/snippet via WebSearch to recover the DOI or arXiv ID, then `WebFetch` the
   abstract.

Hard caps:

- **At most 10 supplementary items** added to the pool. The web hunt is a top-up,
  not a primary source.
- **At most 6 minutes** of wall time across all web hunt queries. Budget aggressively.
- Each supplementary item must carry a verifiable URL (paper, preprint, model card,
  or repo) before being added.

For each kept item, normalise into the standard schema (`title`, `authors`, `venue`,
`date`, `doi` or `arxiv_id` or `url`, `abstract`, `source: "web_hunt"`,
`source_subtype: "huggingface" | "github" | "arxiv" | "doi_lookup"`) and append to
the pool. Then re-run the ranking pass:

```bash
python scripts/dedup_and_rank.py \
  --in /tmp/pool.json --in /tmp/web_hunt.json \
  --seen /tmp/seen.txt \
  --landscape references/search-landscape.md \
  --lmic references/lmic-countries.md \
  --out /tmp/pool.json
```

Record the outcome for the connector semaphore (Step 7):

- `Web hunt ⚪` — not triggered (pool already had ≥8 🤖 and ≥2 🗃️).
- `Web hunt 🟢` — triggered and added at least one new item.
- `Web hunt 🔴` — triggered, all sub-searches failed or returned nothing usable.

If the web hunt fails entirely, that is **not a hard failure** — proceed to Step 5
with whatever the pool contains. The empty-chapter rule in
`references/output-template.md` handles thin weeks gracefully.

### Step 5 — LLM triage to the final 25–40

Read `/tmp/pool.json`. **Your default posture is "find more models and datasets",
not fewer.** Aim for **≥8 🤖 candidates and ≥2 🗃️ datasets in the final digest**.
If the pool yields fewer, do not pad with off-mission items — instead loop back to
Step 4.5 (web hunt) once more, then accept the lower count and render the
empty-chapter placeholder rather than promoting weak candidates.

Triage in three passes: (5a) Mission A — Hub candidates, (5b) Mission B — context,
(5c) chapter assignment + ordering.

#### Step 5a — Mission A: identify Hub candidates

For every item in the pool, evaluate against the **Hub-incorporability checklist
for models** below. Take notes (mental or scratch) on each row — the body sentence
in Step 6 must speak to these answers.

**Hub-incorporability checklist (🤖)**:

| # | Question | Pass criterion | If fail |
|---|---|---|---|
| 1 | **Input modality** | Accepts SMILES / InChI / molfile / SDF as the primary input. CPI (compound–protein interaction) models pass — the molecule is the primary input. | No 🤖. Surface as context with `(input: {modality})` annotation, in chapter 3 (methods) or wherever topical. |
| 1b | **Generator input** (Generation only) | Runs from one seed SMILES, from property conditions, or unconditionally with an encoder or a way to start from a given molecule. Apply the generator-input rule in `references/hub-incorporation-criteria.md`. | Target-conditioned → 🤖❓ C8. Unconditional with no encoder and no seed start → 🤖❓ C9. Sets, several molecules, closed loops or non-small-molecule inputs → no 🤖. |
| 2 | **Output** | Produces a numeric score, vector, label, or molecule(s) — i.e. something the Hub `predict` / `featurize` / `generate` interface can return. | No 🤖. |
| 3 | **Task fit** | Slots into one of: Property prediction, Activity prediction, Featurization, Projection, Similarity search, Generation. | No 🤖; mention task mismatch. |
| 4 | **Code availability** | A public repo URL (GitHub / GitLab / Codeberg / HuggingFace Space) is named in the paper or in the model/dataset release page. | No 🤖. (Independent of 💻 — see below.) |
| 5 | **Weights availability** | Trained weights are released (HuggingFace, Zenodo, repo release, or supplementary). | 🤖 with `(weights: pending)` qualifier; flag for follow-up. |
| 6 | **License** | Permissive enough for Ersilia redistribution — MIT, Apache-2.0, BSD-2/3-Clause, CC-BY, CC-BY-SA, MPL-2.0. CC-NC, GPL/AGPL-only, "research-only" or "non-commercial" all fail. **Read the licence off the repo, not the paper** (see below). | No 🤖. Note the license blocker in the body sentence and surface as context. |
| 7 | **Inference reproducibility** | Dependencies are tractable — no proprietary library, no hardware lock-in beyond a single GPU, no cloud-API call required for inference — i.e. plausibly runnable inside an Ersilia model container. | 🤖 with `(infra: heavy)` qualifier; flag for follow-up. |

**Check row 6 against the repository, in one call.** Papers say "open-source" about
repositories that carry no LICENSE file, and a missing licence is not a permissive
licence — it reserves all rights and blocks redistribution. For every candidate with a
named repo, batch the lookup:

```bash
for r in owner/repo owner/repo2; do
  printf '%-50s ' "$r"
  gh api repos/$r --jq '[.license.spdx_id // "none", .pushed_at[0:10]] | join("  ")'
done
```

`none` and `NOASSERTION` both fail row 6. On 2026-11-30 this settled four of seven
candidates in a single call and changed the verdict on each: three repos the papers
called open-source had no LICENSE file at all. A model with a public repo but no
licence is still worth surfacing as context in chapter 3 — name the licence as the
blocker — and may qualify as 🤖❓ when the paper also releases usable data.

Decision:

- **Before running the checklist:** ask the nine conditional-route trigger
  questions (C1–C9) from `references/hub-incorporation-criteria.md` for any
  item that looks gated out by criteria 1–3. If a trigger fires, assign 🤖❓
  and write the conditional body sentence (template in that reference file)
  rather than the standard one below — then skip the checklist for that item.
- Items passing **1–4 and 6** unconditionally get 🤖.
- Items passing **1–4 + 6** but failing 5 or 7 still get 🤖 (still a candidate),
  and the body sentence must say so concretely
  (e.g. "weights not yet released" or "requires a 4×A100 inference budget").
- Items failing any of 1–3 or 6 and not matching any C1–C9 trigger do **not**
  get 🤖 or 🤖❓. They may still appear as context in chapter 3 (methods) with
  the failing dimension named.
- A paper carries **either** 🤖 or 🤖❓, never both. Within a chapter, 🤖
  entries sort first, then 🤖❓, then unannotated.
- 💻 is **independent** of 🤖 / 🤖❓. 💻 applies only when the abstract or paper
  page explicitly names a public repo URL — Crossref/EuropePMC abstracts often
  omit code mentions; do not infer code presence from "this work is open" or
  "code available upon request". Default-off when uncertain. An item can carry
  🤖 without 💻 (e.g. weights on HuggingFace, no repo) and vice versa.

**Body-sentence pattern for 🤖 entries.** Replace generic "could be a drop-in
featurizer" with a structured one-liner naming **(input → output / task / license /
hook)**:

```
Open-source {task} model taking {input modality} → {output type};
released with {weights/code} under {license}. Plausible Hub addition because {hook}.
```

Worked example:

> Open-source activity-prediction model taking SMILES → IC50 (regression);
> released with weights and inference code on GitHub under Apache-2.0.
> Plausible Hub addition because it covers *M. tuberculosis* H37Rv whole-cell,
> a Hub gap.

Generator-input examples (from published digests, 2026):

- **ChemBang** (SMILES → SMILES via matched molecular pairs) — one seed
  SMILES → 🤖.
- **M-GoRT** (property objectives such as DRD2, JNK3 → SMILES) — property
  conditions → 🤖; the body sentence names how the seed sets the conditions.
- **PyMolGen** (learns rules from a user-supplied database) — needs a set of
  molecules → no 🤖; context in chapter 3.

**Dataset-incorporability checklist (🗃️)**:

| # | Question | Pass criterion |
|---|---|---|
| 1 | **Scale** | ≥10,000 compounds (or rows in a Hub-relevant table). Smaller per-paper training sets do **not** warrant 🗃️. |
| 2 | **Endpoint** | Bioactivity (IC50/MIC/Ki/EC50), ADMET property, toxicity, generative target distribution, or embedding/representation benchmark. |
| 3 | **Public download** | A direct download URL is named in the paper (Zenodo / HF / repo / journal supplementary). |
| 4 | **License** | CC-BY, CC-BY-SA, CC0, ODC-By, ODbL, MIT / Apache-2.0 (for code-shipped datasets), or equivalent. CC-NC / academic-only fail. |
| 5 | **Format** | SMILES (or convertible from InChI / SDF / molfile / 2D structure file) is in the file. Images-only or figures-only datasets fail. |

Items passing all five rows get 🗃️. Borderline cases (e.g. 5,000 compounds but on
a Hub-priority endpoint with no equivalent existing) may be promoted at editorial
discretion — note the size in the body sentence.

**Body-sentence pattern for 🗃️ entries**:

```
{N} compounds / rows · {endpoint} · {license} · {download host}.
Plausible Hub input because {hook}.
```

**Gated-out but interesting (no 🤖, surface as context).** Some models are too
interesting to drop but fail the small-molecule input gate or the license gate.
Surface them in **chapter 3** (AI/ML methods) without 🤖, with the gating
dimension named:

- Docking, cofolding and protein-design models (DiffDock-Pocket,
  RFdiffusion-AA). Small-molecule generators conditioned on a protein or
  pocket (Pocket2Mol, TargetDiff, ShEPhERD) are not gated out: they are 🤖❓
  via C8.
- Protein-sequence-only / structure-only models (Boltz-2, Chai-1, ESM-style).
- Multi-omics or transcriptomics-input models.
- Image-input phenotypic models.
- Commercial-license-only releases (note the license in the body).

These do not block the 🤖 quota — they are *additive* context.

#### Step 5b — Mission B: context items

For items that are *not* Hub candidates, decide whether they belong in chapters
3–6 (the context chapters). Acceptance criteria:

- **Chapter 3 (AI/ML methods for drug discovery)** — methodology papers,
  benchmarks, reviews, perspectives, gated-out models from 5a, AI-for-chemistry
  surveys, retrosynthesis advances, virtual-screening protocol papers. Lean
  inclusive on representation / projection / similarity papers — these task
  families are under-represented in the Hub (3–6 % each) and the user explicitly
  wants them surfaced even when modest.
- **Chapter 4 (Antibiotic and antimicrobial discovery)** — disease biology of
  bacterial / mycobacterial / fungal / parasitic / viral pathogens, AMR
  surveillance, AMR policy, target-structure papers on pathogen proteins,
  medicinal-chemistry SAR campaigns. Antimicrobial / antipathogen items get an
  editorial bump: rank them above same-tier non-antimicrobial items inside any
  context chapter.
- **Chapter 5 (AI agents and foundation models for science)** — multi-agent
  research systems (Sakana AI Scientist, Co-Scientist, FutureHouse, ChemCrow,
  PaperQA, BioPlanner), scientific copilots, self-driving labs, autonomous
  synthesis, robotic chemistry, closed-loop optimisation, autonomous drug
  discovery papers. Surface even when not antimicrobial-specific — the user
  explicitly wants these.
- **Chapter 6 (Global health and open science)** — LMIC-led work, NTDs,
  capacity-building, AMR/NTD funding/policy, open-science infrastructure
  releases, decolonisation pieces, DNDi / MMV / GHIT / GARDP / CARB-X /
  Schmidt / AI2050 / EDCTP3 outputs.

Discard items you cannot link to a primary source, items where you cannot write
a credible "why it matters for Ersilia" one-liner, and disease-specific cancer /
cardiology / diabetes / RNA-only papers unless they are *highly* relevant (e.g.
a generic chemistry-foundation model exemplified on oncology). Default to
omitting borderline items rather than padding the digest.

#### Step 5c — Chapter assignment and ordering

**De-duplication rule (important):** every 🤖 item lives **only** in chapter 1
("Models that could join the Hub"). Every 🗃️ item lives **only** in chapter 2
("Datasets that could join the Hub"). Do **not** also place them in chapters 3–6.
This guarantees the reader sees Hub candidates in one place, and context items in
one place.

Within chapter 1, group by task family using `###` subheadings (Activity →
Property → Featurization → Generation → Similarity → Projection — descending Hub
share). Within each subheading, sort by venue tier (NMI / JCIM / J Cheminform /
Nat Comms / NAR before bioRxiv / chemRxiv / arXiv), then by recency.

Within chapter 2, group by endpoint family using `###` subheadings (Bioactivity →
ADMET / Property → Generative training corpora → Featurization / multi-task
benchmarks → Other).

Within chapters 3–6, no subheadings. Sort by venue tier then recency; rank
antimicrobial / antipathogen items above same-tier non-antimicrobial items.

Apply the equity lens last: check that LMIC-led work is surfaced where it exists
(🌍 marker per `references/lmic-countries.md`). If a paper about LMIC pathogens
has no LMIC authorship, note the gap rather than promoting it.

Target total item count: **25–40 across all chapters**, with at least 8 🤖 and 2
🗃️ as the minimum healthy week. Density is the goal; the format is one bullet per
item.

### Step 6 — Compose each entry

For every chosen item, write the entry following `references/output-template.md` exactly.
Specifically:

- **Verify the first-author surname and the publication date via Crossref before
  composing.** Gmail Scholar alerts and publisher ToC HTML often truncate or
  reorder author lists, and inferring "First et al." from a snippet is how the
  v1/v2 of this digest leaked fabricated names like "Smith et al." into entries
  that should have read "Augustine et al." Run a quick
  `https://api.crossref.org/works/<doi>` lookup (or
  `https://api.crossref.org/works?query.title=...&filter=container-title:<journal>`
  when only the title is known) and use `message.author[0].family` and
  `message.published.date-parts[0]`. Same rule for arXiv IDs (resolve via
  Crossref or arXiv's own API). If lookup fails, omit the author rather than
  guessing.
- Entries are **one bullet line each** in the format defined by
  `references/output-template.md`: `[Author et al., *Venue*, YYYY](url) {ribbon}
  — **Title.** Combined why-matters + TL;DR.`
- Inline curation markers (`⭐ 🌍 🤖 🗃️ 💻`) in fixed display order, only when
  load-bearing. See `output-template.md` for criteria.
- **Body language**: impersonal. Never name a team member, never name an internal
  Slack channel, never use first-person plural. The digest is publicly hosted on
  `ersilia-os/digests`.
- `Authors` line — name the lead institution.
- `Venue` line — preprint server or journal, plus the publication date.
- `TL;DR` — 1–2 sentences. Plain language. Write fresh. Never paste the abstract verbatim.
- `Why it matters for Ersilia` — required, one sentence, specific. Name the Hub model, NTD
  pipeline, partner institution, or open-source release that ties it to Ersilia.
- `Links` — paper URL, DOI, code, model/dataset if present.
- For Slack items, include `**Shared by**: @{sharer}` above the `Links` line.

### Step 7 — Render the digest file

Write to the default local staging path unless `--out` was provided:

`skills/literature-digest/digests/{YY}-{MM}-{DD}-literature-digest.md`

(2-digit year, end date of the window — e.g. `26-05-21-literature-digest.md`).
This is the working copy; the canonical home is the remote repo published in Step 8.
Include:

- The minimal header (just the H1 title line from `references/output-template.md`).
- The connector semaphore line.
- Chapter headings, in order, each followed *directly* by its bulleted entries.
  No framing sentences under chapter headings — go straight to the bullets.
- The file ends with the last bullet of the last chapter. **No** methodology
  notes, **no** suggested follow-ups, **no** trailing horizontal rule, **no**
  per-item sharer attribution. The digest sits in a public repo; internal
  channels and team-member names never appear.

The `digests/` folder is `.gitignored` — the file lives locally but is not committed by
default.

### Step 8 — Upload to the canonical remote and hand off

The local file in `digests/` is a working copy. The canonical home is
`github.com/ersilia-os/digests` at `literature/{YY}-{MM}-{DD}-literature-digest.md`.
Upload via:

```bash
python scripts/upload_digest.py --digest digests/{YY}-{MM}-{DD}-literature-digest.md
```

- The script uses `gh` (which must be authenticated; `gh auth status` checks this).
- It **refuses to overwrite** an existing remote file unless `--force` is passed.
  This is belt-and-braces with Step 0 Gate B — if you somehow got past the
  pre-flight, the upload still won't clobber.
- After uploading the digest file, the script also updates the repo's
  `README.md` under the `## Literature digests` heading with a line like
  `- [YYYY-MM-DD](literature/YY-MM-DD-literature-digest.md)`. Entries are kept
  in date-descending order; the operation is idempotent. Pass `--no-readme` to
  skip this step (rarely useful in production).
- On success it prints URLs on stdout, one per line: **line 1 is the canonical GitHub
  Pages URL** (`https://ersilia-os.github.io/digests/literature/{YY-MM-DD}-literature-digest.html`),
  line 2 the github.com source blob, then download/README URLs. Hand the **Pages URL** to
  the user and use it in the Slack alert. Do **not** present the local path as the primary
  artefact — the remote is canonical.
- On exit code 2 (remote file already exists), surface the message to the user and
  ask whether to re-run with `--force`. Do not retry silently.

If the upload fails for a recoverable reason (network blip, gh auth lapsed), keep
the local file intact and tell the user how to re-run just the upload step. Never
delete the local file before a successful upload.

### Step 9 — Post the rich Slack alert (only on successful push)

After (and **only** after) `upload_digest.py` exits 0, post a single rich,
multi-section notification to `#literature` so the team sees what is in the digest
without having to click through. The Slack alert is **not** a pointer — it is the
preview that earns the click.

Use the Slack MCP directly:

```text
slack_send_message(
    channel_id = "C010067BP2Q",  # #literature on ersilia-workspace
    message = <rendered template from references/slack-alert-template.md>
)
```

**Composition.** Re-read the digest you just uploaded. Render the template at
`references/slack-alert-template.md` by extracting:

- Top ~5 entries from **chapter 1** (🤖 models) in venue-tier + recency order.
  Preserve each entry's structured "input → output / task / license + code" body
  framing — condense to one Slack line each but do not lose the key facts.
- Top ~3 entries from **chapter 2** (🗃️ datasets) using the structured `N ·
  endpoint · license · host` framing.
- Top ~3 ⭐-marked entries from anywhere in the digest (big-picture / must-reads,
  typically agentic AI or major reviews).
- Top ~3 🌍-marked entries (LMIC-led) from anywhere in the digest.
- Total counts strip (N items / 🤖 / 🗃️ / 🌍 / ⭐).

See `references/slack-alert-template.md` for the exact section order, field rules,
and Slack-markdown conventions. The template requires the *bold title* of each
selected bullet to match the digest verbatim — no fresh paraphrase — so a clicking
reader sees the same headline twice.

**Posting rules**:

- **Do not** post if the upload failed (any non-zero exit from `upload_digest.py`),
  if `--dry-run` was set, or if the digest was generated but not actually pushed.
- **Do not** mention team members by name. **Do not** name internal channels
  beyond what Slack itself routes.
- The 📚 prefix on the header is the only allowed extra emoji beyond the digest's
  curation markers (⭐ 🌍 🤖 🗃️ 💻 + the six task emojis).
- Post once per push. If the upload was a `--force` overwrite, still post once —
  the team should know the digest has been updated.

---

## Things to avoid

- Do not include items you cannot link to a primary source.
- Do not summarise abstracts verbatim — write a fresh TL;DR.
- Do not include items just because they are popular if they are off-scope.
- Do not invent or guess DOIs, authors, or dates. If a field is uncertain, omit it.
- Do not use emojis other than the six allowed markers: ⭐ (very-high-impact venue),
  🌍 (LMIC-led work), 🤖 (Hub-incorporable model/tool), 🗃️ (dataset for training or
  evaluation), 💻 (open code linked from the paper), and 🟢 / 🔴 in the connector
  semaphore. They appear inline in the entry's emoji ribbon, in fixed order
  ⭐🌍🤖🗃️💻. See `references/output-template.md` for when to apply each.
- Do not promote work *about* LMICs without LMIC authorship into the equity section. Note
  the gap instead.
- Do not commit the digest to git unless the user explicitly asks. `digests/` is gitignored
  by default for a reason.

---

## Scheduling

This skill is invoked manually by default. For a weekly run, use a **local macOS launchd job**
(same pattern as `github-digest`'s Scheduling section). The run needs the claude.ai Slack and
Gmail connectors plus the machine's `gh` auth for the upload, and all of these are available
to a headless `claude -p` on the user's Mac.

- **Wrapper** `~/.claude/scheduled/literature-digest.sh`: sets `PATH` (launchd's default lacks
  `claude`, `gh` and the conda `python`), `cd`s into this skill folder and runs
  `claude --model sonnet -p "/literature-digest $* — unattended weekly scheduled run …"` with
  an `--allowedTools` allowlist: `Bash(gh:*)`, `Bash(python:*)`, Read/Write/Edit, `WebSearch`
  and `WebFetch` (supplementary search, Crossref author checks), the Gmail **read** tools
  (`mcp__claude_ai_Gmail__search_threads` and `mcp__claude_ai_Gmail__get_thread`; the old
  `mcp__plugin_claude-for-nonprofits_gmail__*` names no longer exist once that plugin is
  disabled, see Gate A), the Slack read tools and `slack_send_message`. Output is appended to
  `~/Library/Logs/literature-digest/{date}.log`.
- **Model: Sonnet.** On 2026-10-05, Opus 5.5's safeguards flagged a headless run as
  biology-related (`[bio]`) and refused it. The pathogen and antimicrobial literature trips
  them. Sonnet ran the same pipeline cleanly. `claude -p` still exits 0 on such an `API Error`,
  so the wrapper greps its output for `API Error` and logs the run as failed.
- **No shortcuts.** The prompt tells the run to read every Research-Updates thread in full with
  `get_thread`, not search snippets. On snippets alone, `fetch_gmail.py` finds no DOI or URL and
  drops every Gmail item. The prompt also requires the Step 4.5 web hunt whenever it triggers.
- **Job** `~/Library/LaunchAgents/io.ersilia.literature-digest.plist`: `StartCalendarInterval`
  `{Weekday 2, Hour 7, Minute 0}` (Tuesday 07:00 local time). Activate it with
  `launchctl bootstrap gui/$(id -u) <plist>` and remove it with
  `launchctl bootout gui/$(id -u)/io.ersilia.literature-digest`.

Two rules for the unattended prompt:

- **Gate C uses `--days 6`**, as Step 0 now does for every run — the guard counts a digest dated
  exactly N days ago (`d >= cutoff`), so with `--days 7` last Tuesday's digest would block this
  Tuesday's run.
- **Stop at any gate that would ask a question** (stale references, a digest already exists,
  a missing MCP) and log the reason. Never pass `--force` unattended.

Test with `literature-digest.sh --dry-run` before activating. If the Mac is asleep at 07:00,
the job runs when it wakes. If it is powered off, that week is skipped.

---

## Future work (documented, not implemented)

- **Phase B sources**: arXiv, Gmail Scholar alerts.
- **Phase C sources**: chemRxiv, Semantic Scholar (citation-aware ranking), named-journal
  RSS, Gmail-delivered newsletters (Decoding Bio, Asimov Press, Pat Walters, Owl Posting),
  GitHub topic search, Hugging Face Hub.
- **LinkedIn**: deferred until Claude in Chrome is wired up.
- **Handoff to `newsletter-drafting`**: a future flag could re-package the digest's high-
  impact items as a newsletter block. Today this is manual.
- **Affiliation parsing**: v1 takes the first listed affiliation per author. v2 should
  handle multi-affiliation senior authors and use ROR / Crossref for country resolution.

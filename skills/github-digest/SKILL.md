---
name: github-digest
description: >
  Produce the periodic Ersilia GitHub digest — a curated, publicly-hosted markdown report
  of issue and pull-request activity across the ersilia-os organisation, the items that need
  attention (stale PRs, long-open issues), a health check of the Airtable Repositories
  registry, and housekeeping (stale branches, org-owned and idle personal forks). With
  `--act`, it also opens or updates one housekeeping issue per repo, only for the IDs the
  user approves. Use this skill whenever the user asks to prepare, run, or refresh the GitHub
  digest, the repo/issue/PR digest, or the "what happened on GitHub this week" report.
  Triggers include: "github digest", "weekly github digest", "/github-digest",
  "issue tracking digest", "what changed in the repos this week", "check the repositories
  Airtable is up to date", "stale branches", "clean up branches", "which forks can go". Always use this skill for GitHub-digest requests even if the ask
  seems simple.
---

# Ersilia GitHub Digest

You produce the periodic GitHub digest for **Ersilia Open Source Initiative** — a curated
markdown file covering issue / PR activity across the `ersilia-os` org, items that need
attention, and the health of the Airtable Repositories registry. The skill is **read-only with
respect to Airtable** — it never writes to the base.

The digest is read by the Ersilia engineering team and is **publicly hosted** on
`ersilia-os/digests` (it auto-builds a GitHub Pages site at `ersilia-os.github.io/digests`).
Write factually. GitHub usernames are already public on the repos, so attributing activity
to a handle is fine; never paste anything not already visible on GitHub and never name an
internal Slack channel in the digest body. **Private repos appear as counts only**: no names,
titles or links (see `references/scope.md`, *Private repos*).

This skill is the sibling of `literature-digest` and follows the same shape: deterministic
scripts do the fetch / reconcile / upload; the reference files carry the format and rules;
the LLM does triage and composition. When in doubt about a convention, mirror
`literature-digest`.

---

## Inputs

The user will invoke this skill with:

- (optional) a date range, e.g. `--from 2026-06-09 --to 2026-06-16`. Default: the last 7
  days ending today.
- (optional) `--out <path>` to override the local staging path. Default:
  `digests/YY-MM-DD-github-digest.md` (end date of the window, 2-digit year) relative to this
  skill folder. The local file is a working copy; the canonical home is the remote repo
  `ersilia-os/digests` at `github/YY-MM-DD-github-digest.md` (Step 7).
- (optional) `--force` to override the recent-digest guards in Step 0.
- (optional) `--dry-run` to fetch and reconcile but **not** write or upload the digest file.
- (optional) `--act` to propose housekeeping issues and Slack nudges after the upload, and
  act on the ones the user approves (Steps 10–11). Without it, both are report-only.

If anything is unclear, ask one focused question before proceeding. Never invent missing
inputs.

---

## Workflow

Run the steps in order. Track progress with `TaskCreate` / `TaskUpdate` if the run is
non-trivial.

### Step 0 — Pre-flight checks (three gates)

**Gate A — required tools.** Both must be available:

- `gh` CLI, authenticated. Verify with `gh auth status`. If it fails, **STOP** — the entire
  fetch and the upload depend on it.
- The **Airtable MCP**. Verify with a cheap read: `search_bases "Ersilia Content"`. If it
  errors with "MCP not available" / "tool not found", **STOP** and tell the user the registry
  health check cannot run. (Do not silently skip the Registry alignment chapter — it is a
  core deliverable.)

**Gate B — references not stale (non-fatal).**

```bash
python scripts/check_references_freshness.py
```

- `OK` → continue. `DUE` → the references are past their 90-day cadence (the Airtable
  base/table IDs or the repo taxonomy may have drifted). **Pause** and tell the user; offer to
  (a) re-verify `references/airtable-schema.md` and `references/scope.md` against the live
  Airtable + org now, or (b) defer and proceed, recording the deferral in
  `references/_state.json`'s `refresh_log`. Never refresh silently. Exit 1 means the state
  file is broken — fix it before continuing.

**Gate C — no recent digest (remote first, then local).** The canonical home is the remote
`ersilia-os/digests` repo, so the remote is authoritative. Run both, **remote first**:

```bash
python scripts/check_remote_digest.py --days 7
python scripts/check_recent_digest.py --days 7
```

- If `check_remote_digest.py` exits non-zero, the remote was unreachable. **STOP** — do not
  fall through to the local check (a local run could clobber published work on retry).
- If either prints a path, **STOP**. A digest already exists for this window. Tell the user
  the path (and html URL on stderr from the remote check) and ask whether to override with
  `--force`. Do not assume yes.
- Only if **both** come back empty, continue.

### Step 1 — Load context

Read these reference files into context before fetching. Quote them; do not paraphrase:

- `references/scope.md` — model vs non-model split, exclusions, activity windows, label hints.
- `references/airtable-schema.md` — base/table/field IDs, auto-vs-curated fields, the exact
  normalised JSON shape to dump, and what each finding means.
- `references/output-template.md` — exact digest structure (chapters, semaphore, legend,
  per-item lines, caps, footer).

### Step 2 — Fetch GitHub

```bash
python scripts/fetch_github.py --from {start} --to {end} --out /tmp/github.json
```

This lists every `ersilia-os` repo (tagging `eosXXXX` model repos), pulls issue/PR activity
in the window via `gh search`, and snapshots open PRs/issues with staleness annotations.
Model-repo activity is aggregated into `model_summary`; non-model activity is itemised.
It also reads the org **custom properties** (`status`/`type`, mirrored from Airtable),
attaching `gh_status`/`gh_type` to each repo and computing `repos.by_type` / `repos.by_status`
(the Repository overview) and a `highlights` payload. Open issues are pre-flagged as easy-win
candidates (`easy_candidate` + `easy_reasons`).
Items from private repos carry `private: true`, `private_counts` says how many there are per
bucket, and `repos.private_list` holds the names to keep out of the digest.
Note the printed `connector_status` — it drives the GitHub semaphore. If a search bucket or
the custom-property read fails the status is `partial`; render 🔴 and disclose the impact in
the digest only if it materially affects coverage (e.g. the Registry alignment is thin).

### Step 2b — Fetch housekeeping

```bash
python scripts/fetch_housekeeping.py --out /tmp/housekeeping.json
```

Stale branches (merged, closed or idle), org-owned forks and idle personal forks of org
members, across every non-archived repo. Rules and thresholds are in `references/scope.md`
under *Housekeeping*. It takes about a minute (batched GraphQL). A `partial` status does
not stop the run: say in the Housekeeping chapter what was not checked. Exit 1 (the sweep
itself failed) → write *Housekeeping could not run this week.* in that chapter and continue.

### Step 2c — Fetch nudges

```bash
python scripts/fetch_nudges.py --housekeeping /tmp/housekeeping.json --out /tmp/nudges.json
```

Classifies every open issue in non-archived repos (model repos included) and finds its
owner: `needs_reply` (last word from outside the team, 7+ days), `stale_assigned` (30+
days idle), `quiet_own` (opened by a member, unassigned, 90+ days idle) and
`housekeeping`. Rules are in `references/scope.md` (*Nudges*). It then bundles each
person's issues, stale branches and idle forks. Needs Step 2b's output.

### Step 3 — Read the Airtable registry (you, via the MCP)

The Airtable MCP cannot be called from a Python subprocess, so **you** read the table and
dump normalised records for the reconcile script:

1. Resolve the base and table at run time (don't trust hard-coded IDs blindly):
   `search_bases "Ersilia Content"` → base `app1iYv78K6xbHkmL`; `list_tables_for_base` →
   confirm the **Repositories** table `tbluZtI3W9pseCSPH`.
2. Read **all** records with `list_records_for_table`, requesting the fields in
   `references/airtable-schema.md`: Name, Title, Status, Type, Projects, Visibility,
   Creation Date. The full table is too large for one MCP response, so the harness saves the
   raw result to a `tool-results/…txt` file and returns its path — this is expected (see
   `airtable-schema.md` for the field-ID map).
3. Transform the saved raw file into the flat JSON shape in `airtable-schema.md` (plain
   strings, not select objects; `type`/`projects` as lists) and write the list to
   `/tmp/airtable_repos.json` — a short Python script reading the saved file is the reliable
   path. **Include each record's `id`** (the top-level `rec…` id) so findings can be traced
   back to a row. `Status` is a **multipleSelects** field — join multiple values with `", "`.

If the MCP read fails mid-way, that is an Airtable-connector failure: render the Airtable
semaphore 🔴 and have the Registry alignment chapter say the registry check could not run —
do not show partial findings.

### Step 4 — Reconcile

```bash
python scripts/reconcile_airtable.py \
  --airtable /tmp/airtable_repos.json \
  --github /tmp/github.json \
  --out /tmp/health.json
```

This is **report-only** — it never writes to Airtable. Read `/tmp/health.json`: it carries
the missing / stale / **status_mismatch / type_mismatch** / needs-curation / active-but-parked
findings that become the Registry alignment chapter. The mismatch findings
compare Airtable Status and Type against the GitHub custom properties (strict compare; both
values reported). Airtable and GitHub share the same vocabulary, so mismatches are real drift
and normally few (see `airtable-schema.md`).

### Step 5 — Compose the digest

Read `/tmp/github.json`, `/tmp/health.json` and `/tmp/housekeeping.json`. Compose the
file following `references/output-template.md` exactly. **Keep it succinct, scannable,
high-signal** — a 30-second read. **Action-needed items come before completed activity**, and
emoji section headers are used for readability. Order:

- H1 + connector semaphore + marker legend.
- **✨ Highlights** — 2–4 sentences from the `highlights` payload: busiest repos, the single
  most important change, and one registry-health clause.
- **⚠️ Needs attention** (ACTION, first) — now also *Waiting for an answer*: the
  `needs_reply` issues from `/tmp/nudges.json`, grouped by owner handle. — capped lists of stale PRs (most stale first),
  long-open issues (oldest first), and **💡 Easy wins**. For easy wins, judge the
  `easy_candidate` set: keep genuinely small work, drop false positives (model requests, vague
  discussions), cap at 5, with a short stand-behind reason each.
- **🔧 Registry alignment** (ACTION) — verdict line + finding subsections (missing / ghost /
  status·type mismatches / needs curation / possibly out of date), capped.
- **🧹 Housekeeping** (ACTION) — verdict line, stale branches one line per repo, org forks,
  idle personal forks; capped. Never list branch names here; they belong in the issues.
- **📊 Repository overview** (context) — totals · by type · by status from the stratification.
- **✅ Recent activity** (completed) — itemise non-model issues/PRs (merged/opened/closed),
  then the model-repo summary line from `model_summary`.

Composition rules:
- Apply a work-type emoji only when the label/title makes it obvious; otherwise omit.
- Respect the caps (top 10 attention items, 5 easy wins, ~15 alignment lines) and always state
  the totals for what was truncated. Silent truncation is forbidden.
- Private repos: one line per list with the count (`- Private repos — 30 PRs`), never a name,
  title or link. This covers every chapter, including Highlights, Registry alignment and
  Housekeeping, whose inputs (`health.json`, `housekeeping.json`, `nudges.json`) are not
  tagged: check their repos against `repos.private_list`.
- Be factual and neutral. No internal channel names, no invented labels, no padding.

### Step 6 — Render

Write to the default local staging path unless `--out` was given:

`skills/github-digest/digests/{YY}-{MM}-{DD}-github-digest.md`

(2-digit year, end date of the window.) The `digests/` folder is `.gitignored` — the file
lives locally and is not committed by default. **If `--dry-run`, stop here** and show the
user the local path and the key counts; do not upload or post to Slack.

### Step 7 — Upload to the canonical remote

```bash
python scripts/upload_digest.py --digest digests/{YY}-{MM}-{DD}-github-digest.md
```

- Uses `gh`; uploads to `ersilia-os/digests` at `github/{YY}-{MM}-{DD}-github-digest.md` and
  updates the repo `README.md` under `## GitHub digests` (idempotent, date-descending).
- **Refuses to overwrite** an existing remote file unless `--force` (belt-and-braces with
  Gate C). On exit code 2 (already exists), surface the message and ask before `--force`.
- **Refuses to publish a digest that names a private repo** (exit code 3), and prints the
  lines. Replace the names with counts and run it again; `--force` does not skip this check.
- On success it prints URLs on stdout, one per line: **line 1 is the canonical GitHub Pages
  URL** (`https://ersilia-os.github.io/digests/github/{YY-MM-DD}-github-digest.html`), line 2
  the github.com source blob, then download/README URLs. Hand the **Pages URL** to the user and
  use it in the Slack alert — the **remote is canonical**, not the local path.
- If upload fails for a recoverable reason (network, gh auth lapsed), keep the local file and
  tell the user how to re-run just the upload. Never delete the local file before success.

**One-time setup (first GitHub digest only):** the Jekyll site needs the `github/` category
registered once in `ersilia-os/digests` `website/_config.yml`:

```yaml
defaults:
  - scope: { path: "literature" }
    values: { layout: digest }
  - scope: { path: "github" }        # add this block once
    values: { layout: digest }
```

The Pages workflow already copies every top-level category folder into the site, so no
workflow change is needed. Until this scope block exists the page still uploads and renders,
just without the shared digest layout. Make this change via a small PR to the digests repo.

### Step 8 — Post the Slack alert (only on successful push)

After (and **only** after) `upload_digest.py` exits 0, post a single notification using
`references/slack-alert-template.md`:

```text
slack_send_message(channel_id = "C0100L3DRCM", message = <rendered template>)
```

- Post to **`#technology`** (`C0100L3DRCM`) — see `references/slack-alert-template.md` for the
  message format and field rules. (The old `#coding` channel was archived on 2026-08-13.)
- Do **not** post on `--dry-run`, on any non-zero upload exit, or if the digest was generated
  but not pushed. Post exactly once per push (including `--force` re-pushes).

### Step 9 — Remove the local staging copy

The canonical home is the remote `ersilia-os/digests` repo; the local file is only a staging
area and is **not** kept. **Only after** the upload succeeded (Step 7 exit 0) *and* the Slack
alert was posted, delete the local digest file:

```bash
rm -f digests/{YY}-{MM}-{DD}-github-digest.md
```

- Do this **only** on a confirmed successful push — never on `--dry-run`, never if the upload
  failed (in that case keep the file so the user can re-run just the upload), and never before
  the Slack post. The remote URL from Step 7 is the digest's location to hand back to the user.

### Step 10 — Housekeeping issues (only with `--act`, never unattended)

Opening issues is outward-facing, so it needs the user's approval **in this run**.

1. List the proposals:

   ```bash
   python scripts/open_housekeeping_issues.py --input /tmp/housekeeping.json --plan
   ```

   Each line is `ID  repo  summary  assign: … (why)` (H1, H2, …). Assignees follow the
   rules in `references/scope.md` (*Who is assigned*); assignment is what notifies people. Add `--show-body` to print the bodies, and
   `--org-forks-repo <owner/repo>` if the user wants a roll-up issue for the org forks.
2. Show the list to the user and ask which IDs to act on. Point out the repos with the
   most merged branches: the lasting fix there is the repo setting *Automatically delete
   head branches*, which the user can turn on.
3. Run only the approved IDs, on the **same** input file (IDs are stable per file):

   ```bash
   python scripts/open_housekeeping_issues.py --input /tmp/housekeeping.json --apply --ids H1,H4
   ```

   An open issue with the same hidden marker is updated, not duplicated. The script creates
   the `housekeeping` label in a repo if missing. It never deletes branches or forks and
   never closes issues; neither do you.
4. Report what was opened or updated, one line each with the URL and assignees. List the
   unowned ones separately so the user can pick an owner.

### Step 11 — Slack nudges (only with `--act`, never unattended)

Each person gets one direct message, sent **from the user's own Slack account** through the
Slack connector, listing their issues, stale branches and idle forks. The GitHub → Slack map
is `~/.config/ersilia/slack-people.json` (format in `references/scope.md`, *Nudges*); it
lives outside the repo because the repo is public.

1. Re-run `fetch_nudges.py` if Step 10 opened issues, so new assignees are included.
2. Preview: `python scripts/send_nudges.py --input /tmp/nudges.json --plan --show`.
   Show the user who gets what, any `NO SLACK ID` or `SKIP` line (not `@ersilia.io`; never
   messaged) and the `UNOWNED` issues.
3. Render only the people the user approves, named one by one:

   ```bash
   python scripts/send_nudges.py --input /tmp/nudges.json --render --to GemmaTuron,TiagoJanela --out /tmp/nudges_to_send.json
   ```

4. For each entry in that file: `slack_read_user_profile(user_id = <slack>)` and confirm the
   email ends in `@ersilia.io` (skip and report otherwise), then
   `slack_send_message(channel_id = <slack>, message = <text>)`. Send the text unchanged.
   There is no send-to-all, and the user is not messaged on anyone else's behalf.

Model-repo roll-ups go to `ersilia-os/ersilia-maintenance`. Before the first one is opened,
check with the user that this fits how that repo is used.

---

## Things to avoid

- Do not itemise model-repo (`eosXXXX`) issues/PRs — summarise them in one line.
- Do not delete branches or forks, close issues, or open any issue without IDs the user
  approved in this run. There is no approve-all.
- Do not write to Airtable at all. The registry check is **report-only** — the digest reports
  drift for a human to fix; it never updates records.
- Do not silently truncate the attention or health lists — always state the totals.
- Keep Highlights to ≤4 sentences and Easy wins to ≤5 items. The digest is a fast read, not a report.
- Do not list every easy_candidate verbatim — judge them; drop model requests and vague items.
- Do not invent labels, work-types, dates, or authors. If a field is unknown, omit it.
- Do not name private repos, or quote their PR and issue titles, in the digest.
- Do not name internal Slack channels in the digest body. GitHub handles are fine (public).
- Do not commit the digest to this repo's git — `digests/` is gitignored; the canonical home
  is the remote `ersilia-os/digests`.
- Keep emojis purposeful: chapter-heading emojis (per `output-template.md`), the work-type
  markers (🐛 ✨ 📄 🔧 🕒), and 🟢/🔴 in the semaphore — never sprinkled mid-prose.

---

## Scheduling

Invoked manually by default. For a weekly run, use a **local macOS launchd job**, not a cloud
routine: the run needs the machine's `gh` auth (to push to `ersilia-os/digests`) plus the
claude.ai Airtable and Slack connectors, and all of these are available to a headless
`claude -p` on the user's Mac.

- **Wrapper** `~/.claude/scheduled/github-digest.sh`: sets `PATH` (launchd's default lacks
  `claude`, `gh` and the conda `python`), `cd`s into this skill folder and runs
  `claude -p "/github-digest $* — unattended weekly scheduled run …"` with an
  `--allowedTools` allowlist: `Bash(gh:*)`, `Bash(python:*)`, `Bash(rm -f digests/*)`,
  Read/Write/Edit, the Airtable **read** tools and `slack_send_message`. No Airtable write tool
  is allowed, and the run never uses `--dangerously-skip-permissions`. Output is appended to
  `~/Library/Logs/github-digest/{date}.log`. `claude -p` exits 0 even when the API refuses
  the request, so the wrapper greps its output for `API Error` and logs the run as failed
  (`exit 1`).
- **Job** `~/Library/LaunchAgents/io.ersilia.github-digest.plist`: `StartCalendarInterval`
  `{Weekday 1, Hour 7, Minute 0}` (Monday 07:00 local time). Activate it with
  `launchctl bootstrap gui/$(id -u) <plist>` and remove it with
  `launchctl bootout gui/$(id -u)/io.ersilia.github-digest`.

Two rules for the unattended prompt:

- **Gate C uses `--days 6`.** The guard counts a digest dated exactly N days ago (`d >= cutoff`),
  so with `--days 7` last Monday's digest would block this Monday's run, and the job would only
  publish every other week.
- **Stop at any gate that would ask a question** (stale references, a digest already exists,
  a missing tool) and log the reason. Never pass `--force` unattended.
- **Never pass `--act` unattended.** Housekeeping and nudges stay report-only in the
  scheduled run; the user runs `/github-digest --act` (or Steps 10–11 alone) by hand.

Test with `github-digest.sh --dry-run` before activating. If the Mac is asleep at 07:00, the
job runs when it wakes. If it is powered off, that week is skipped
(`sudo pmset repeat wake M 06:55:00` makes the Mac wake itself for the run).

---

## Future work (documented, not implemented)

- **Per-author or per-project rollups** as an optional chapter.
- **PR review latency** metrics (time-to-first-review) for the attention chapter.
- **Trend deltas** vs the previous digest (activity up/down, registry drift closing or
  growing) by parsing the last published github digest.
- **Airtable write-back** (Status/Type) behind an explicit `--fix` flag. Removed 2026-08-13:
  the metric columns (Stars, Forks, Open Issues, Subscribers, Total Commits, Contributors,
  Contributor Names) no longer exist on the Repositories table, so the metric sync that used to
  run here was dropped. The skill is now read-only against Airtable.

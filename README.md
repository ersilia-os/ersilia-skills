# Claude Code Skills for Ersilia

A curated collection of Claude Code skills to help the Ersilia team work more effectively at three levels: technically, scientifically and operationally.

At a technical level we are using Claude to have a better maintenance of the Ersilia Model Hub, incorporating new models, fixing them, and tracking issues. At a scientific level it allows us to improve scientific literacy, helping us find relevant papers and summarizing them. At an organizational level it helps us improve our visibility and measure our impact on social media and also it is a support for finding new collaboration opportunities, and better tracking our partner collaborators and funders

---

## Skill Catalogue

At Ersilia, we have divided the skills we are developing according to three goals we want to achieve:
1. Better public reach
2. Ersilia Model Hub Growth
3. Improve scientific literacy

Each set of skills is designed to help us achieve one of these three goals. Some skills are still being developed and tested internally by the Ersilia team; once they are ready, their code will be made public in this repository. Each skill follows the same layout: a `SKILL.md` file containing the workflow definition, and a `references/` folder for any supporting documents the skill reads at runtime (e.g., brand guidelines, metadata vocabularies, knowledge bases).

### 1. Better public reach

| Name | Skill |
|------|-------|
| stylia-plotting | Documents how to create Python plots using the `stylia` package — Ersilia's matplotlib wrapper for publication-ready figures. |
| event-discovery | Discover interesting events for Ersilia and write a summarised report. Classify between categories: local/global, science/philanthropy, etc. |
| html-formatting | Style any HTML into the recognisable Ersilia look and feel, and improve its UX at the same time.|
| org-context | Keeps the agent-context files short, true and consistent. |

### 2. Ersilia Model Hub Growth

Several of these skills are designed to be chained together as part of a larger workflow rather than run in isolation:

- **Model incorporation pipeline** — `model-incorporation-request`, `model-incorporation-metadata`, `model-incorporation-code`, the optional `model-incorporation-reproduce` and `model-optimization`, `model-incorporation-pr`, and `model-incorporation-release` cover the full lifecycle of bringing a new model into the Hub, from opening the initial request, through verifying it reproduces the original paper's results, optionally making it smaller, and submitting the pull request, to following its release once the PR is merged. They are meant to be run in sequence, with `model-incorporation-digest` summarising the month's completed incorporations afterwards.
- **Hub maintenance workflow** — `ersilia-model-test`, `model-monitoring`, `model-precalculation`, `model-fixing`, and `github-digest` work together as a recurring maintenance loop: testing models before incorporation, monitoring the state of models and stored data, tracking the precalculations each new model version needs, fixing what fails, and digesting GitHub activity to keep track of it all. We recommend running these as a bundled workflow rather than as standalone skills.

| Name | Skill |
|------|-------|
| model-incorporation-request | Opens a model request issue on `ersilia-os/ersilia`. |
| model-incorporation-metadata | Fills in `metadata.yml` from the paper and source repo. |
| model-incorporation-code | Wires the model code into the Ersilia template, and records the training data and its data licence in `fit/training_data/` (eosvc), asking the user to approve each finding. Also backfills the record for models already in the Hub. |
| model-incorporation-reproduce | Verifies model outcomes/performance matches the original work. |
| model-incorporation-pr | Commits a finished model incorporation and opens the pull request to `ersilia-os/<model_id>`. Asks for approval before pushing, reports the PR checks and merges once authorized. |
| model-incorporation-release | Last step of the incorporation pipeline. After the model's PR is merged into ersilia-os/eosXXXX, it follows the workflows until the model is released and closes the request. |
| repository-auditing | Audits a repository to make sure it abides by Ersilia's standards. |
| ersilia-model-test | Tests an Ersilia Model Hub model before hub incorporation. |
| model-monitoring | Track pending models, stored data, etc |
| model-precalculation | Show which precalculations each model snapshot still needs (from the Airtable Precalculations table), check this computer, and update statuses after verifying the results in isaura. |
| model-fixing | When a model fails a test, reviews where it failed and fixes it automatically. |
| model-gpu | Adapts a model to also run on GPU: template run.sh switching on `ERSILIA_DEVICE`, `main_gpu.py`, and a `gpu:` section in `install.yml`. |
| github-digest | Weekly digest of issues and PRs, Airtable registry drift, and housekeeping (stale branches, forks); opens housekeeping issues on approval. |
| model-incorporation-digest | Monthly digest of the models incorporated into the Hub, crediting each model's original authors. |
| model-optimization | Makes an Ersilia Model Hub model smaller without changing its outputs, verifies it with exact output gates, a served-model run and ersilia test --shallow, and opens a PR on the model repository with the size comparison. |
| model-speedup | Makes an Ersilia Model Hub model faster, and stops its memory from growing with the input, without changing its outputs; checks outputs stay identical, verifies the served model and runs ersilia test --shallow. |

### 3. Improve scientific literacy

| Name | Skill |
|------|-------|
| literature-review | Given a topic, offers a structured review of the literature, surfacing relevant research/review papers alongside potential ML models and datasets that could be included in Ersilia. |
| literature-digest | Produces a weekly literature digest for Ersilia. |
| molecule-auditing | Audits small molecules suggested in Ersilia's screening and scores them according to parameters of interest. |
| paper-to-model-assessment | Summarize a given paper and put it in context of Ersilia’s interests. |
| peer-reviewing | Emulate a peer review and suggest how to address changes. |
| ai-text-detection | Builds a graded evidence report on whether an article, grant or review was written with AI: leftover chatbot artefacts, fabricated references, free web detectors run in Chrome on several splits of the text (each first tested on known human and AI texts), calibrated stylometry and a close reading. Never sends confidential manuscripts or grants anywhere, and learns from your feedback on every case. |

---

## How Skills Are Structured

Every `SKILL.md` file has two parts:

**Frontmatter** — machine-readable metadata. `name` must match the skill's folder name, and is
what you type as the slash command:
```markdown
---
name: skill-name
description: >
  What the skill does and when to use it. Write it in the third person and end with an
  explicit list of trigger phrases — this text is what Claude matches against a request.
argument-hint: <required-arg> [--optional <value>]
allowed-tools: [Read, Write, WebFetch, Bash, ...]
---
```

**Body** — the workflow Claude follows: argument parsing, step-by-step instructions, output format, and any important rules or constraints.

The `references/` folder holds supporting files that the skill reads using the `Read` tool at runtime — for example, brand guidelines or a metadata vocabulary.

---

## Installation

### Local setup (recommended for contributors)

After cloning the repo, run once:

```bash
bash setup.sh
```

This creates a symlink in `~/.claude/skills/` for each skill folder, so skills are immediately available as slash commands in Claude Code. Any personal skills you already have there are left untouched. A `post-merge` git hook is also installed, so whenever you `git pull` and new skills are added, they are linked automatically — no manual re-run needed.

`setup.sh` also adds one line, `@<this repo>/config/CLAUDE.md`, to your `~/.claude/CLAUDE.md`, so every Claude Code session loads Ersilia's org-wide context (who we are, where things live, how agents should behave). The rest of that file is yours and is left alone. The `org-context` skill keeps `config/CLAUDE.md` and the repository templates' `CLAUDE.md` files up to date.

### Remote plugin (read-only access)

If you only need to use the skills without a local clone, add this to your Claude Code configuration (`~/.claude/settings.json`):

```json
{
  "plugins": ["https://github.com/ersilia-os/ersilia-skills"]
}
```

### Using skills

Once installed, skills are available as slash commands in any Claude Code session. For example:

```
/model-incorporation-request https://github.com/org/model-repo --paper https://doi.org/...
/literature-review "graph neural networks for antimicrobial resistance" --since 2022
/event-discovery
```

---

## Contributing a Skill

Skills are added and improved through pull requests. To contribute:

1. Create a folder at `skills/<skill-name>/` — skills sit directly under `skills/`, with no category level
2. Add a `SKILL.md` with valid frontmatter (`name`, `description`, and optionally `argument-hint` and `allowed-tools`) and a step-by-step workflow body
3. Add a `references/` subfolder (can be empty initially, with a placeholder `README.md`)
4. Open a pull request — new skills start at `scaffold` status
5. Skills are promoted to `draft` once they have been used and iterated on, and to `ready` once reviewed and validated

Please keep skills focused on a single, well-defined task. If a workflow is too broad, consider splitting it into multiple skills.

---

## About Ersilia

The [Ersilia Open Source Initiative](https://ersilia.io) is a tech non-profit with the mission to equip laboratories, universities, and clinics in the Global South with AI/ML tools for infectious disease research. Ersilia operates according to the principles of open science, decolonized research, and egalitarian access to knowledge.

The [Ersilia Model Hub](https://github.com/ersilia-os/ersilia) is Ersilia's flagship project — a unified platform of pre-trained AI/ML models for infectious and neglected disease research, covering areas such as antibiotic activity prediction, ADMET prediction, molecular representation, and generative chemistry.

---

## License

GPL-3.0. See [LICENSE](LICENSE) for details.

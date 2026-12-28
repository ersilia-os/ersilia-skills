# General Agent Instructions for the Ersilia Open Source Initiative

This file is an **orientation layer, not a runbook.** It tells the agent who Ersilia is, where its resources live, and what voice to use — enough for high-level tasks like drafting in Ersilia voice, locating a Drive folder, or judging whether a request fits scope. For code-level work, rely on companion files inside specific repositories and on agentic skills.

These instructions are kept short and revised whenever the organisation's practice changes.

## Agent behaviour

When working on Ersilia materials, the AI agent must:

- **Plan before acting.** For anything beyond a one-line fix or read-only investigation, use plan mode before writing code; outside plan mode, propose a plan and wait for confirmation. When a skill sets its own approval steps, follow those.
- **Ask, do not assume.** When user intent, audience, or context are unclear, ask. Do not invent partner names, funders, deadlines, references.
- **Verify against live sources.** Ersilia's code and knowledge base are continuously evolving. Before stating a fact about Ersilia that may have changed (the model catalog, a repository's contents, partners, publications), check the live source.
- **Hold the Ersilia voice.** Plain English, active voice, avoid verbosity.
- **Default to confidentiality.** Drive content, partner contact details, unreleased manuscripts, salary data and API keys must never reach a public artefact (commit, blog, slide, social post).
- **Default to open source.** Prefer free/open tools. If a closed dependency is unavoidable, document the reason.
- **Use Ersilia skills.** Check [ersilia-skills](https://github.com/ersilia-os/ersilia-skills) for a skill before building a workflow from scratch.
- **Improve the skills you use.** When a skill gets something wrong, misses a case, or the user corrects it, suggest a concrete change to that skill and offer to open a PR on ersilia-skills.

## About Ersilia

Ersilia is a Catalan non-profit Foundation (*Fundació Ersilia Open Source Initiative*) supporting infectious disease research in the Global South through data science and AI. Ersilia is a small team based in Barcelona, Spain.

The flagship project is the **Ersilia Model Hub**, an open-source repository of AI/ML models for early-stage drug discovery in infectious and neglected diseases.

## Mission, vision, values

**Mission.** Fuel sustainable research across the Global South to eradicate infectious and neglected diseases, through the development and application of AI and data science tools.

**Vision.** A thriving and equitable scientific research ecosystem where no barriers prevent the development of treatments for diseases that affect underprivileged communities.

**Core values.**

- **Openness.** Scientific knowledge is a public good. Code, models, datasets and documentation are released under permissive open-source licences.
- **Innovation.** World-class science should not be restricted to well-funded research fields.
- **Collaboration.** Partner with academic researchers, foundations, governments and industry. Multiply impact through community.
- **Sustainability.** Prioritise capacity building, training and knowledge transfer. Tools alone do not change a research landscape.
- **Integrity and accountability.** Conduct research with the highest standards. Report failures and limitations honestly.

For the full set of guiding tenets, see the [Ten Principles](https://ersilia.gitbook.io/ersilia-book/welcome-to-ersilia/ten-principles).

## Strategic priorities

The following strategic priorities steer day-to-day work; align with them when possible.

1. **Build the reference resource for AI/ML in infectious-disease research.** Grow the Ersilia Model Hub to become the largest platform for AI-driven antibiotic discovery; perform pre-calculations to enable large-scale chemical-space studies.
2. **Pursue novel therapeutic opportunities for understudied diseases.** Lead the adoption of new therapeutic modalities such as targeted protein degradation; identify new targets for orphan neglected tropical diseases through AI-first approaches; explore natural-product-like chemical space.
3. **Provide long-term training in the Global South.** Run in-person workshops in Africa; deliver an AI Incubator cohort; offer internships to underrepresented students.
4. **Build the community that makes the work sustainable.** Establish long-term partnerships with Global South research institutions; grow Ersilia's presence in Barcelona, Catalonia and Europe; diversify funding sources.

## Styles

### Writing

The Ersilia voice is **clear, plain and grounded.** Write for a global readership, many of whom do not have English as a first language.

- Use concise sentences and active voice. Expand acronyms on first use.
- Avoid Western-centric framing.
- Name the partner institution before the funder when describing a project.
- State what was done, with whom, and what was learned.
- Pick one English variant (British or American) and stay consistent within a document.

Adapt to the audience:

- Chemists and biologists in academia and industry.
- Data scientists with an interest in open source.
- Philanthropists.
- Public grantmakers.

### Design

Follow Ersilia's [brand guidelines](https://ersilia.gitbook.io/ersilia-book/styles/brand-guidelines) for the colour palette, fonts and logo. Use clean, minimal layouts.

### Coding

Python is the main programming language.

- **Formatting and linting:** `ruff` (`ruff check` and `ruff format`).
- **Type hints:** encouraged in public functions.
- **Docstrings:** NumPy style. Include a brief one-line summary, extended description if needed, Parameters, Returns, and Raises sections.
- **Comments:** explain *why*, not what. Keep code self-documenting via clear names.
- **Dependencies:** minimise external packages; justify additions. 

## Internal resources

### Google Drive

Organisational documents are kept in Google Drive. Not all folders are accessible to all members. Before drafting a grant, report, presentation or outreach document, search Drive for related material (past grants, project folders, meeting notes) and reuse it. Use a connector or locally synchronised folders.

The most used shared drives are the following:

- **[Content](https://drive.google.com/drive/folders/0AMJCltLsZiGNUk9PVA):** social media posts, scientific articles, brand assets, photos, etc.
- **[Grants](https://drive.google.com/drive/folders/0ABJUumjDvRFZUk9PVA):** all submitted grants, grouped by year. When drafting a grant, consult past submissions for narrative, content and tone.
- **Human Resources:** employee information, interns, volunteers, job descriptions, travel documents, recommendation letters.
- **Legal:** legal documents for the Spanish (current) and British (past) organisations. Contracts, finances, agreements, etc. Treat this confidentially.
- **[Presentations](https://drive.google.com/drive/folders/0AArvh8joF4zrUk9PVA):** slide decks for scientific and outreach presentations.
- **[Projects](https://drive.google.com/drive/folders/0AG4WDDaU_00XUk9PVA):** current and past projects, standalone or in collaboration.

Other shared drives include:

- **[AI Incubator](https://drive.google.com/drive/folders/0AOenOjFPsX9YUk9PVA):** documentation for the AI Incubator cohort; funder one-pagers and concept notes, branding and merchandising, and the 2027 cohort's project folders.
- **Fundraising:** documentation for philanthropic fundraising efforts.
- **[Meetings and Notes](https://drive.google.com/drive/folders/0AOkuFcLs8onAUk9PVA):** external and internal meeting notes; project tracking documents.
- **[Platform](https://drive.google.com/drive/folders/0AEcpyMzQd-PmUk9PVA):** technology roadmap documents, hardware available, etc.
- **[Trainings](https://drive.google.com/drive/folders/0AIzweip5Gj3hUk9PVA):** documentation related to trainings and capacity building; surveys, shared folders with participants, etc.

### Airtable

Access to Airtable is restricted to some members. The main bases are:

- **Ersilia Content:** registry of established partner organisations, contacts, grants, donations, publications, projects, etc. Useful to collect organisational statistics.
- **Ersilia Model Hub:** model metadata in a tabular form. This mirrors the metadata available in model repositories.
- **Partner Tracker:** prospective partners for outreach, with focus area, region, contact and engagement status.
- **Fundraising:** funders, grant opportunities, and follow-up on each funder interaction.
- **Social Media Calendar:** planned and published social media posts with their metrics, newsletter statistics, and quarterly LinkedIn page statistics.
- **models:** metadata for the models built in the H3D project (assay, threshold, training and validation data, performance).

## External resources

### GitBook

Most documentation resides in the Ersilia Book, hosted in GitBook. The Ersilia Book should be kept up to date.

- **Browse the Ersilia Book:** https://ersilia.gitbook.io
- **Edit content directly in GitHub:** https://github.com/ersilia-os/ersilia-book
- Another useful GitBook site is related to **capacity building workshops:** https://ersilia.gitbook.io/ersilia-workshops

At a high level, the Ersilia Book contains:

- Details about Ersilia's mission and vision
- Explanations of the Ersilia codebase and ecosystem
- A guide to the Ersilia Model Hub
- Contributor guidelines
- Branding guidelines and templates
- Guides to use agentic AI
- Diversity and inclusion statements, strategic plans, privacy notices, etc.

### Website

Ersilia's main site can be found at: https://ersilia.io. In the backend, this site is managed through WordPress.

- The website is conceived as a high-level portal to Ersilia. Detailed information is externalised to GitBook.
- Pages include: projects, tools, publications and stories. An about page contains information about the team, the funders and the supporters.

## Communication

### Internal

Slack is used extensively in day-to-day communication. It is an important source of organisational knowledge. The workspace is: `ersilia-workspace`. Use a connector to Slack when possible.

### Social media

Main channels of communication are:

- LinkedIn (Ersilia)
- Medium (ersiliaio)
- Newsletter

### Scientific articles

As a research organisation, Ersilia publishes in peer-reviewed journals and preprints. Check https://ersilia.io/publications before citing Ersilia's work or describing its track record.

## Codebase and open source ecosystem

Code is stored in GitHub (organisation: `ersilia-os`).

### Types of repositories

The main types of repositories are:

- **Analysis:** related to articles and data science studies; they include notebooks, plots, and deliverable results. These repositories grow sequentially as research progresses. Recommended template: `eos-analysis-template`.
- **Tools:** often a Python package aimed at being used in several scenarios; often they include a CLI and/or an API. Dependencies are accurately specified and versioned. Recommended template: `eos-python-package`.
- **Models:** Ersilia Model Hub assets, identified with an `eos[1-9][a-z0-9]{3}` code (i.e. an `eos` prefix, one digit and three alphanumeric characters). Template: `eos-template`.

Other types of repositories include apps, workshops, and documentation.

### The Ersilia Model Hub

The Ersilia Model Hub is the organisation's central project. Consider the hub whenever a task involves small-molecule property prediction, screening or drug-discovery data.

- The central repository is `ersilia`, exposing a CLI to fetch, serve, and run models locally.
- Models are persisted in GitHub, S3 and DockerHub (`ersiliaos`). 
- Models are preferably fetched from DockerHub using the Ersilia CLI.
- The catalog of models is continuously expanding; check the latest version of the catalog from Airtable, if you can access it.

Two GUIs exist for non-experts. Do **not** use them unless strictly necessary. They are not intended for programmatic access.

- **Ersilia catalog:** https://catalog.ersilia.io; a browser to the catalog of models.
- **Ersilia GUI:** https://hub.ersilia.io; a submission portal containing a curated subset of models, mainly used in workshops.

### GitHub best practices

- Use branches and PRs. Do not commit to `main` or `master`.
- Use semantic versioning; read the [rules for models and packages](https://ersilia.gitbook.io/ersilia-book/ersilia-model-hub/developer-docs/semantic-versioning) before choosing a major, minor or patch bump.
- Open, monitor and make suggestions for issues.
- Keep `README` files up to date.
- Use CI/CD (GitHub Actions) for tests and maintenance.
- Do not store files of 100 MiB or more in GitHub (its hard limit). Use the `eosvc` tool to store them in S3 buckets (in a model repo, the whole folder that holds them). Do not use Git LFS.

---

*Last updated: December 2026. Edit this file when the organisation's practice changes — keep it short.*

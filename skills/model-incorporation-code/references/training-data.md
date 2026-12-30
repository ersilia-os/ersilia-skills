# Training data in `model/framework/fit/training_data/`

Every Hub model keeps a record of the data it was trained on in
`model/framework/fit/training_data/training_data.json`, kept in git. The record says
either what the data is and under which licence, or why there is none. It never depends on
a Drive folder. Its data files are stored with eosvc.

The records of the 246 Hub models were written in December 2026; `examples/training-data/`
has one of them.

## Contents of the folder

| file | where | content |
|---|---|---|
| `training_data.json` | git | the record: every fact, in one file |
| `README.md` | eosvc | one sentence that points to the record, written by the scripts |
| `data/<output>.csv` | eosvc | Annotation: `smiles,value`, one file per output column of `run_columns.csv` |
| `data/<name>.csv` | eosvc | a stored library: the columns of its source, `smiles` first |

Every key and value of the record, and which keys each status needs, are defined in
ersilia's JSON Schema (`ersilia/hub/content/metadata/training_data.schema.json`), each with
a one-line description, and explained in the Ersilia Book
([Training data](https://ersilia.gitbook.io/ersilia-book/ersilia-model-hub/model-contribution/model-template#training-data)).
This reference does not repeat them; it holds the rules for finding and judging the data.

Data files are kept as published. SMILES are not re-standardised, labels are not
re-binarised, splits are not changed.

## Naming

- An Annotation file is named after the output column it trains, exactly as in
  `run_columns.csv`: `data/<column>.csv`. When the source used another name, rename the
  file, and write what the rename drops (a subtype, a screen) in the endpoint's `note`.
  `build_training_data.py --suggest-names` proposes names (`_proba` and `_probability`
  become `_rank`, and `_rank` is appended where needed).
- Duplicate a table when several outputs are separate fitted models on the same data
  (three algorithms → three identical files, each noting its algorithm).
- Keep one file when several outputs are display buckets of one fit. Name it after the
  source (`data/pka.csv`), and give each output the status `shared_fit`.

## Licence of the data

The licence recorded is the licence of the **data**, never the licence of the model code.
A repository LICENSE covers code.

- **Origin wins.** Data that originates in a database carries the database's terms, even
  when it was obtained from a GitHub copy, a Zenodo deposit or an aggregator. Where the
  origin's known terms are more restrictive than a redistributor's label, record the
  origin's terms. A redistributor cannot grant more than it holds.
  - ChEMBL and ChEMBL-derived corpora (GuacaMol, CReM, QMugs…): `CC-BY-SA-3.0`.
  - DrugBank full database: `CC-BY-NC-4.0`.
  - ZINC and ZINC-derived corpora: `NOASSERTION` (ZINC publishes no licence).
  - PubChem: `NOASSERTION`, unless the depositor states terms.
  - COCONUT: `CC0-1.0`. NCATS OpenData: `CC0-1.0` (its portal's terms).
- Data released only as a paper's supplementary files carries the paper's licence.
- An aggregator that relabels a whole collection (TDC, `CC-BY-4.0`) can be recorded,
  except for any dataset whose origin is known to be more restrictive: that dataset keeps
  its origin licence as a per-endpoint override.
- `repo-license` is a valid basis only when the depositors generated the data themselves
  and released it in that repository. Otherwise it is a weak basis: say so.
  Its flag cannot be switched off: when the depositors did generate the data, say so in
  the notes so the reviewer can clear it.
- **Prefer `NOASSERTION` to a guess.** It means no terms could be established; it is not
  a permission.
- **Name custom terms so the flags fire.** The non-commercial flag only matches `-NC`.
  Name a source's own non-commercial terms `LicenseRef-<Source>-NC`
  (`LicenseRef-AntibioticDB-NC`). Use one name per vendor across records:
  `LicenseRef-Enamine-Terms-of-Use` for Enamine catalogue data.
- **Rows from several sources in one file**, with no per-row origin (an Ersilia-compiled
  library, positives from one database and negatives from another): record the `AND` of
  the known licences, and name any source whose terms could not be found in the notes.
- **A paper deposit with new labels on public structures** takes the deposit's or the
  paper's licence. The structures' origins go in the caveat.
- **Conflicting statements** (a model card saying MIT, the dataset card saying
  CC-BY-NC-4.0): record the data's own statement and quote the other in the notes.
- **The data's terms can be stricter than the model's.** If the data is non-commercial and
  the model's `metadata.yml` licence is not, say so in the summary for the PR; changing the
  metadata is the user's decision.
- Every licence other than `NOASSERTION` needs `data_license_source`, the URL where it was
  read. `scripts/check_training_data.py` fails otherwise.

Every endpoint and library with data, stored or a pointer, has the three licence keys
`data_license`, `data_license_source` and `data_license_basis` (values in the schema). An
entry with no data has none of them. `unrecorded` always goes with `NOASSERTION`.

### Rulings to keep (Gemma, October 2026)

- Extracting SMILES and a value from no-derivatives (ND) data is not treated as the
  derivative ND forbids. Store it, and keep the licence accurate.
- QM7/QM8 (GDB) may be redistributed. Do not record GDB terms against them.
- Enamine public libraries (REAL, Hit Locator, building blocks) are accepted. Keep their
  `LicenseRef-Enamine-*` labels visible. Other commercial catalogues (ChemDiv) are not
  stored: record a pointer only.
- Chemical Checker signatures stay `NOASSERTION`.

### Rulings to keep (Gemma, December 2026)

- Ersilia's compiled reference library (1M) is `CC-BY-SA-3.0 AND CC-BY-4.0 AND
  CC-BY-NC-4.0` (ChEMBL, ChEBI, DrugBank); unresolved sources go in the notes.
- Enamine libraries searched at run time (Hit Locator, Liquid Stock, REAL sample) are
  stored publicly as `LicenseRef-Enamine-Terms-of-Use`: the same rows are already public in
  the model's checkpoints and in Ersilia's maintained inputs.
- Molport compound lists are `CC-BY-NC-4.0`, from Molport's own Hugging Face dataset card.
- GuacaMol is `CC-BY-4.0` (its figshare deposit), with a note that it derives from ChEMBL 24
  (`CC-BY-SA-3.0`). The same applies to other deposits that relabel ChEMBL subsets.
- A training set that inference also needs (an applicability-domain reference) is stored in
  both `model/checkpoints/` and `fit/training_data/data/`.
- Models with byte-identical weights each store their own copy of the training file, so
  every record stands on its own.

## Public or private bucket

`access.json` `fit` decides the bucket for the whole `fit/` folder.

- **Private** only when the folder stores proprietary data (`LicenseRef-Proprietary-…`,
  Enamine fragments for example) or confidential partner data (MMV, Swiss TPH, H3D,
  Seattle Children's).
- **Public** for everything else. Non-commercial (NC), no-derivatives (ND),
  share-alike and `NOASSERTION` data stay public and are flagged in the PR.
- A proprietary library recorded only as a pointer stores nothing, so it stays public.
- If `access.json` already names `fit`, keep its value; tell the user if it disagrees with
  the rule.

Private data stays private only if it is nowhere else: a proprietary file that is also in
`model/checkpoints/` (which git or the public bucket hold) is public anyway. Say so. If the
user chooses the public bucket for it, keep the `LicenseRef-Proprietary-…` name and say in
`licence_note` where the same data is already public. The check flags it for the reviewer,
and the upload needs `--proprietary-already-public`. Do not rename the licence to get
around the rule.

Before proposing the bucket, check that `access.json` and the bucket agree for earlier
records too: a `fit` value of `private` with files in the public bucket is a mismatch to
report.

## Extraction rules (Annotation)

- **Never choose a threshold.** When a source has several binarisations, take the one the
  shipped model uses, from `run_columns.csv`, the checkpoint metadata or the paper. A
  derived cutoff must be the authors' and reproduce their published class counts.
- **Never drop a row for being inconvenient.** Drop only: values the source declares as
  not measured (CO-ADD `-1`, `NOT`, `n.a.`), empty cells of a sparse multi-task table,
  and the source's own deduplication. Record the counts in the endpoint: `n_excluded`
  for empty cells of a sparse table, `n_dropped` for the rest.
- Keep unparseable SMILES. The builder counts them when RDKit is installed.
- Train split only, where the source has train/validation/test. The file stays
  `smiles,value`: there is no split column. Name the test and validation sets (file, rows,
  URL) in the caveat, so nobody takes a file such as `marketed544` or `external_clf` for
  training data. If the user prefers the whole table, record that choice in `note`, with
  `training_subset` and `n_trained` saying which rows trained the model.
- `value` is `0`/`1` for classification and a real number for regression.
- **Map by position, not by name, when the code does.** If the outputs come from a list or
  array in `main.py`, check its order against `run_columns.csv`.
- **Check the direction of the labels.** If inference returns `1 - pred` or a negated
  score, the stored labels must match the output, not the raw model.
- Each endpoint's `label_type` says whether it is a classification or a regression output.
- Flag in `note` or `caveat`: negatives borrowed from elsewhere rather than measured
  (with the count), and outputs that are ranks described as probabilities (LazyQSAR
  `rank` is not a probability).

## Endpoints (Annotation)

Every output column of `run_columns.csv` has one endpoint, in the same order, also an
output with no data, whose entry says why. The endpoint statuses and the keys each needs
are in the schema.

## Libraries (Representation, Sampling)

A `smiles,value` file does not fit these models. Record one library per dataset the model
depends on, with its `dataset_role` (values in the schema). A model can have several, for
example MoLeR has GuacaMol training data plus Enamine fragments. A model with no data
dependency has one library with the status `none`; a model that ships a fitted artefact
(weights, scaler, vocabulary, fragment library) is not `none`.

**What to store:** only data that is specific to the model (the exact library it was
fitted on or draws from) or a sample of 100,000 rows or fewer. Public releases (ChEMBL,
GuacaMol, ZINC, QMugs…) are recorded as pointers: `dataset_url`, `dataset` with its
version, `n_compounds` (`null` when unknown) and licence, with `reason_code` and `reason`
saying why the data is not stored.

`confidence` is `high` when the dependency was read in the code or the paper, `medium`
when it was inferred from the upstream README or a related source.

- **Distillation.** When the targets are another model's outputs (teacher embeddings),
  the library's `label_origin` is `predicted`; name the teacher in `note` and say whether
  its targets were released.
- **Pairs.** Pair-shaped data (source → target SMILES) is stored, if at all, as a CSV
  with the columns of its source.
- **Rule-based models** (a hand-curated ruleset, a fixed vocabulary): record status
  `no_training_set`, with one `none` library naming the bundled rules and their version.

## Where to look, in order

1. **Hub records first.** If the model reuses another Hub model's weights or library,
   copy that model's entries from its `training_data.json` (in its git repository) instead
   of researching them again, set `copied_from`, and check the two records agree.
2. **The model repo:** `model/checkpoints/` (a training-set copy may sit there, for
   example an applicability-domain reference; compare it with the source and note whether
   inference needs it), `model/framework/`, `README.md`, `metadata.yml`. For a refit,
   the rest of `fit/` lives in eosvc, not git: fetch it
   (`aws s3 sync s3://<bucket>/<id>/model/framework/fit/ <dir> --exclude 'training_data/*'`).
3. **The upstream code repository:** list the whole tree (`gh api
   repos/<owner>/<repo>/git/trees/HEAD?recursive=1`), never a truncated listing. Training
   files can be Git LFS pointers: their `oid` is the file's sha256.
4. **The data deposit** (Zenodo, figshare, Hugging Face datasets, Code Ocean). Training
   files are often inside a "scripts" or "model" archive, not the one the paper calls
   "Datasets": list zip contents with an HTTP range request on the central directory
   instead of downloading.
5. **The paper source:** `https://arxiv.org/src/<id>` holds the LaTeX and supplementary
   files; Europe PMC (`/webservices/rest/<PMCID>/fullTextXML`) or the NCBI BioC API
   (`/research/bionlp/RESTful/pmcoa.cgi/BioC_json/<PMCID>/unicode`) give open-access full
   text.
6. **The model bundle** (Hugging Face model repo, Zenodo model deposit): it can hold the
   labelled training table even when the code repo does not.
7. **The dataset's own terms page**, for the licence.

Before marking anything `unreleased`, go through all of these. Rebuilding a training set
from the published rules and public data is possible but not the default: offer it at
Gate 1, and if the user declines, put the build rule and counts in the `reason`.

**When a site blocks automated requests** (HTTP 403 or a CAPTCHA, as zenodo.org, ChemRxiv,
ACS, Code Ocean and some vendors do), do not retry it. Use the Crossref API
(`api.crossref.org/works/<doi>`) for article licences, the DataCite API
(`api.datacite.org/dois/<doi>`) for Zenodo and figshare licences, Europe PMC for text, and
a vendor's own Hugging Face dataset card for catalogue terms. Say in the evidence which
checks could not be made (for example, no checksum without the file).

Do not guess dataset names, versions or sizes. If something cannot be established, write
that, and ask the user. When sources disagree on a count (paper, model card, metadata),
use the paper and note the others.

## Confirm which data trained the shipped weights

- **Compare copies with their origin.** A "redistributed" dataset is checked against the
  file it claims to copy (a byte match can move the licence). Compare content, not only
  checksums: an added id column changes the sha256 of the same rows. When an index skips
  rows, match them by id (lazy-sim's `skipped.csv` counts rows from 1) and apply the
  source's own deduplication (lazy-sim keeps the first row per SMILES).
- **Compare the weights with the upstream release** (sha256, or the LFS `oid`). A
  re-saved checkpoint can differ in bytes but not in tensors: compare tensors with
  `torch.load(..., weights_only=True)`.
- **Read the checkpoint without running it.** `pickletools.dis` on `data.pkl` (inside the
  zip) shows tensor shapes and hyperparameters without unpickling untrusted code. A
  classifier head of 1310 × 768 shows the 1,310-task supervised step; a Lightning
  checkpoint holds epochs, steps and the run directory.
- **Match the vocabulary.** The element or token vocabulary in the checkpoint or its config
  tells which candidate dataset it was trained on (16 elements including Hg and As rule out
  QM9).
- **Check deposits for duplicated splits.** Hash `train`, `valid` and `test` against each
  other; a deposit can ship the training file under the validation name.
- **Pretrained components** keep their own provenance: record where their labels came
  from, including labels produced by commercial software.
- **Several models, one family.** Models that share weights or a library layout (the
  lazy-sim search models, two CoCoGraph models) can be researched together: check the
  shared hashes once and reuse the rows. Each model still gets its own record and gates.

## `training_data.json`

The record holds the facts the user confirmed at each gate. Write it by hand from the
answers; `scripts/build_training_data.py --yes` then adds the sha256 and the counts
computed from the files. See `examples/training-data/eos42ez/training_data.json`.

- Write the keys in the order of the example: record keys first, then `endpoints`, then
  `libraries`. In an entry, `sha256` comes right after `file`.
- A key that does not apply is left out, never written as `null`. Only `n_compounds` is
  `null`, when the size of a dataset is unknown. A count that applies but is zero is `0`.
- `label_type` and `label_origin` are `none` for data without labels.
- The user's answers at the gates go into the summary for the PR, not into the record.
- Format: 2-space indentation, UTF-8 (the builder writes it so).

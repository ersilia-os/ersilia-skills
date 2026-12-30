---
name: model-incorporation-code
description: >
  Integrate the code of a new ML model into an Ersilia model template repository.
  Use this skill whenever the user has: (1) a source model repository with the
  original ML code, (2) an ersilia-model-template repository (already forked/cloned),
  and (3) optionally a PDF of the scientific article — and needs to wire up the
  actual model code. The skill handles all coding steps: copying checkpoints into
  the repo (eosvc only for a folder with a file of 100 MiB or more; fit/ to eosvc once it holds training code or data), adapting main.py (its load_tool() and run_tool() functions) to
  replace the molecular-weight placeholder with real inference, creating run_columns.csv, updating install.yml with pinned versions,
  producing run_input.csv and run_output.csv by actually running the model, and
  recording the training data and its data licence in fit/training_data/ (the record in
  git, its data files in eosvc), asking the user to approve each finding, for a new
  model or one already in the Hub.
  Trigger on phrases like "incorporate model code", "fill in the template", "adapt
  main.py", "add checkpoints", "create run_columns", "create install.yml for ersilia",
  "generate example files for ersilia model", or any request to wire a source model
  into the eos-template format.
allowed-tools: [Bash, Read, Write, Edit, Glob, Grep, WebFetch, AskUserQuestion]
---

# Model Incorporation – Code Phase

You integrate a published computational model into an Ersilia model template by
reading the source code, understanding the inference pipeline, and producing all
the required files. Ersilia supports three model types:

- **Annotation** — predicts properties or activities for a molecule (e.g. toxicity probability, pKa, ADMET endpoints).
- **Representation** — generates a molecular descriptor, fingerprint, or embedding (e.g. Morgan fingerprints, graph embeddings).
- **Sampling** — generates new molecules given a seed molecule (e.g. analogues, optimised compounds).

See `references/template-structure.md` for detailed specs on each file, and
`references/main-py-patterns.md` for annotated main.py examples by model type.

## Parse Arguments

- `--template <template-repo-path>` (required): local path to the cloned ersilia-model-template fork
- `--source <source-model-repo-path>` (required): local path to the cloned source model repository
- `--paper <pdf-path>` (optional): path to the PDF of the scientific article

If arguments are missing, ask the user to provide them before proceeding.

---

## Phase 1 – Read and Understand

Read everything before touching a file. The goal is to build a complete mental model
of what the source model does and how to run it.

### 1a. Read the PDF (if provided)
Extract:
- What the model predicts / outputs (property name, units, range)
- Model type: annotation, representation, or sampling
- Model architecture (neural net, random forest, SMILES transformer, cheminformatics method…)
- Performance metrics (AUROC, RMSE, etc.) — useful for the run_columns description

### 1b. Read the source model repository

This is the most important phase. A thorough understanding of the source code is the
foundation for everything that follows — shortcuts here cause every subsequent step
to go wrong.

Systematically explore:
1. `README.md` — usage instructions, CLI entry point, example commands
2. `requirements.txt` / `setup.py` / `pyproject.toml` / `environment.yml` — dependencies
3. Main inference script(s) — find the function/class that takes a molecule as input
   and returns a prediction. Look for argparse, `predict()`, `__call__()`, `forward()`
4. Checkpoint files — note their names, sizes, and formats (`.pt`, `.pkl`, `.h5`, `.joblib`, `.ckpt`)
5. Any preprocessing steps (tokenisation, featurisation, normalisation)

Ask the user whenever something is ambiguous or unclear — better to clarify early
than to make wrong assumptions that affect the whole integration.

### 1c. Read the template repository
Open the template's `model/framework/code/main.py` to see its two functions, `load_tool()` and `run_tool()`, and the placeholder they wrap.
Also read `install.yml`, `.gitattributes` (if present), and `model/framework/run.sh` so you understand
the wiring before writing anything.

---

## Phase 2 – Handle Checkpoints

### Step 1 — Detect whether checkpoints exist

Search the source repo for checkpoint / weight files. Look for files with these extensions:
`.pt`, `.pth`, `.ckpt`, `.pkl`, `.joblib`, `.h5`, `.hdf5`, `.bin`, `.npy`, `.npz`,
`.safetensors`, `.weights`. Also check for external links (Zenodo, Figshare, HuggingFace,
Google Drive, direct URL) in the README.

**If checkpoints are found** → proceed to Step 2 (normal flow).

**If no checkpoints are found** → proceed to the [Missing checkpoints](#missing-checkpoints) branch below, then return here to continue once the checkpoint is in place.

### Step 2 — Copy / download checkpoints (normal flow)

1. Copy checkpoint files into `<template-repo-path>/model/checkpoints/`. If they are linked
   externally, download them now using `wget`, `curl`, or the appropriate Python client
   (e.g. `huggingface_hub`, `gdown`), and pin the exact version (e.g. a Hugging Face
   revision). The model must never download weights at run time: `load_tool()` in `main.py` loads them from
   `model/checkpoints/` (for Hugging Face, `local_files_only=True`). Weights never live in
   `model/framework/code/`; update the paths in the copied code instead.
2. Store them following the Ersilia storage rule ([Checkpoints and storage](https://ersilia.gitbook.io/ersilia-book/ersilia-model-hub/model-contribution/model-template#checkpoints-and-storage)).
   Do not ask how to store them, and never offer Git LFS.
   - `model/checkpoints/` goes to git if every file is under 100 MiB (104,857,600 bytes,
     GitHub's limit). Check from the model repo root:
     ```bash
     find model/checkpoints -type f -size +104857599c
     ```
     **No output** (the usual case): the folder is committed with the rest of the model.
     **A file is listed**: the whole folder goes to eosvc, never part of it.
   - `model/framework/fit/` always goes to eosvc when it holds anything beyond the template
     skeleton (`README.md` and the `.gitkeep` files), whatever its size, except
     `fit/training_data/training_data.json`, the training data record, which stays in git.
     Every model has that record (Phase 7), so every model names `fit` in `access.json`.
     Phase 7 uploads `fit/training_data/data` and `fit/training_data/README.md`; upload
     training code with `--path fit/src` and `--path fit/data`, one at a time. Never
     `--path fit` or `--path fit/training_data`: eosvc uploads every file under the path,
     so the record would end up in S3 too.
   - For each folder on eosvc: add it to `.gitignore` under the `#eosvc managed` block,
     name it in `access.json` (e.g. `{"checkpoints": "public", "fit": "public"}`), and
     upload only that folder (requires the `eosvc` conda environment and AWS credentials
     configured in `.env` or `.config`):
     ```bash
     conda run -n eosvc eosvc upload --path checkpoints
     ```
     The block is the last thing in `.gitignore`, with `model/checkpoints/*` right under
     the marker when checkpoints go to eosvc:
     ```
     #eosvc managed
     model/framework/fit/*
     !model/framework/fit/training_data/
     model/framework/fit/training_data/*
     !model/framework/fit/training_data/training_data.json
     ```
     The Phase 7 upload script writes it, replacing older `model/framework/fit` lines.
     Never `--path .`: it uploads both folders and the record, and a file kept in both git
     and S3 has its git copy overwritten by any `eosvc download` of it.
     Leaving a folder out of `access.json` does not protect it: eosvc treats a missing key as
     public, and CI runs `eosvc download --path .` whenever `access.json` exists.
   - If `.gitignore` or `access.json` list a folder that now goes to git (forks made before
     the rule changed), remove it from both, and delete `access.json` if no folder is left in
     it. If that folder still has a copy on S3 (`conda run -n eosvc eosvc view --path
     model/checkpoints`), tell the user it must be removed from S3: while `access.json`
     exists, CI's `eosvc download --path .` would put the stale S3 copy over the git one.

3. If no checkpoints are needed (pure algorithmic model), note this explicitly and
   leave the directory empty.
4. **Cleanup — always run this:**
   ```bash
   rm -f <template-repo-path>/mock.txt <template-repo-path>/.gitattributes
   rm -rf <template-repo-path>/.eosvc
   ```
   The current template ships neither file, but repositories created from older versions
   may hold a `mock.txt` and a `.gitattributes` with Git LFS rules only; Ersilia models do not
   use Git LFS. `.eosvc/` is a lock file that any eosvc command leaves
   in the repository root; it is not gitignored, so it would show up as untracked.

---

### Missing checkpoints

Only enter this branch if Step 1 found no checkpoints. Search the source repo and paper for:
- Training scripts (files named `train.py`, `fit.py`, `train_model.py`, or similar; scripts containing `model.fit(`, `trainer.train(`, or `train(` calls)
- Dataset download scripts or links to publicly available training data (supplementary materials, Zenodo/Figshare DOIs, S3 links)
- A README section describing how to reproduce training (hyperparameters, data sources)

**Outcome A — Training code and data both available**

The template already contains `model/framework/fit/` with three subdirectories: `src/` for
training code, `data/` for training data, and `results/` for output checkpoints.

1. Copy the training script(s) into `model/framework/fit/src/`.
2. If a data download script exists in the source repo, copy it into `model/framework/fit/data/`.
   `fit/data/` holds what retraining needs (download scripts, raw inputs); the documented
   training set itself goes into `fit/training_data/data/` in Phase 7.
3. Write `model/framework/fit/README.md` with:
   - Data source and exact download instructions
   - Exact training command and hyperparameters (from paper / source repo)
   - Expected output file(s) — note they should be saved to `model/framework/fit/results/`
   - Instructions to copy the final checkpoint from `results/` to `model/checkpoints/`
   - Estimated training time / hardware requirements if mentioned in the paper
4. Tell the user:
   > "No pre-trained checkpoints are available. I've populated `model/framework/fit/` with
   > the training code and instructions. Run the training as described in
   > `model/framework/fit/README.md`, copy the output checkpoint to `model/checkpoints/`,
   > then let me know and I'll continue."
5. **Pause here.** When the user confirms the checkpoint is in `model/checkpoints/`, return to Step 2 above.

**Outcome B — Training code available but data is not public**

1. Copy the training scripts into `model/framework/fit/src/`.
2. Write `model/framework/fit/README.md` documenting the situation.
3. Tell the user:
   > "No checkpoints found. Training code is in `model/framework/fit/src/`, but the training
   > dataset is not publicly accessible. Options: (1) contact the original authors for the
   > dataset, (2) check whether a public proxy dataset could be used for retraining,
   > (3) skip this model for now."
4. **Stop** — do not proceed to Phase 3 until the user resolves the data access issue.

**Outcome C — No checkpoints and no training code found**

Tell the user openly and stop:
> "No pre-trained checkpoints were found, and I could not locate training code or public
> training data in the source repository. This model cannot be incorporated without further
> investigation. Suggested next steps: (1) check the paper's supplementary materials for a
> data/code deposit link, (2) contact the original authors to request the checkpoint,
> (3) check HuggingFace or Zenodo for a related pre-trained model."

Do not create any files. Do not proceed to Phase 3.

---

## Phase 3 – Adapt main.py

Open `<template-repo-path>/model/framework/code/main.py`. The template splits it into two
top-level functions, so that Ersilia can serve the model warm (loaded once and kept in memory
between batches):

- **`load_tool()`** does everything slow and independent of the batch: heavy imports, reading
  the checkpoints from `model/checkpoints/`, building the model. It returns the loaded model.
  In the template it returns the molecular-weight placeholder `MolWt`.
- **`run_tool(model, input_file, output_file)`** processes one batch: `read_smiles`, predict,
  `write_out`. It must not reload anything and must not depend on state left over from an
  earlier batch.

Replace the placeholder (the `MolWt` import, the body of `load_tool()`, and the prediction and
header in `run_tool()`) and keep the rest of the template, including the `__main__` block:

```python
if __name__ == "__main__":
    input_file = sys.argv[1]
    output_file = sys.argv[2]
    run_tool(load_tool(), input_file, output_file)
```

`run.sh`, `ersilia test` and CI still run `main.py` as a script, so the model must work both
ways. `run.sh` passes only the input and output paths, so there is no room for extra
command-line arguments or flags.

Rules (the reasons are in `references/main-py-patterns.md`, "How Ersilia calls main.py"):

1. **Define both functions at the top level of `main.py` itself.** Warm serving parses
   `main.py` and looks for top-level `def load_tool` and `def run_tool`; importing them from a
   helper module is not enough.
2. **Do not edit `run.sh`.** Warm serving is used only when `run.sh` is the default single line
   `python $1/code/main.py $2 $3`. With any other `run.sh`, or when `load_tool()` fails, the
   model runs once per batch.
3. **No work at module level.** The warm worker imports `main.py` as a module called `main`,
   with `sys.argv` cut down to the script path and the `__main__` block skipped. Reading
   `sys.argv[1]`, reading the input or running inference at module level breaks that import.
   Constants and cheap imports are fine.
4. **`load_tool()` returns everything `run_tool()` needs**, as one object, a tuple or a dict
   (for example a network, its tokenizer and a scaler). Keep nothing between batches.
5. **Load the checkpoints in `load_tool()`**, from `model/checkpoints/`, with a path built from
   `os.path.dirname(os.path.abspath(__file__))` (`"..", "..", "checkpoints"`). Never use an
   absolute path and never download weights.
6. **Use `ersilia_pack_utils` for CSV I/O** — do not use manual `csv.reader` / `csv.writer`:

   ```python
   from ersilia_pack_utils.core import read_smiles, write_out
   _, smiles_list = read_smiles(input_file)
   # ... run inference ...
   write_out(outputs, header, output_file, np.float32)
   ```

   `read_smiles` returns `(header, smiles_list)` and reads `.csv` and `.bin` inputs. It raises
   `IndexError` on a blank line in a `.csv` input; to test an empty SMILES, write `""`.
   `write_out` writes `.csv` outputs as they are and `.bin` outputs as `np.float32` or `np.int32`
   only. The `header` must match the `name` column of `run_columns.csv` exactly (Phase 4).

   **Pass a missing value as `None` in a list of rows, never as NaN.** A `None` becomes an empty
   cell in a `.csv` and NaN in a `.bin` with `np.float32`; with `np.int32` it raises `TypeError`.
   NaN, by contrast, is written to a `.csv` as the text `nan`, while Ersilia's own output leaves
   such a cell empty, so `ersilia test` finds the two outputs different and fails. (In a `.bin`
   NaN stays NaN and ±inf become the `float32` maximum and minimum; in a `.csv` they are written
   as `inf`.)
7. **Keep `main.py` minimal.** Logic beyond a few lines — model class definitions,
   preprocessing, postprocessing, custom tokenisation — belongs in dedicated helper modules
   (e.g. `predict.py`, `preprocess.py`) in `model/framework/code/`, imported by `main.py` and
   called from the two functions. Create these helper files yourself when needed; do not wait for
   them to exist in the source model, and copy any helper `.py` files from the source model that
   are needed into `<template-repo-path>/model/framework/code/`.

See `references/main-py-patterns.md` for annotated patterns organised by model type.

**Important checks before finishing main.py:**
- Test that `main.py` runs without errors on a single SMILES first.
- Confirm outputs are in the correct order (same order as input SMILES).
- Handle invalid / unparseable SMILES gracefully: give that row `None` values, not NaN or a sentinel.
- Confirm the loaded model can be reused: Phase 6 calls `run_tool()` twice on one loaded model.

---

## Phase 4 – Create run_columns.csv

Create `<template-repo-path>/model/framework/columns/run_columns.csv`.

Write it with Python or a plain text editor without BOM encoding. The file must have exactly these four columns (no extras):

```
name,type,direction,description
```

Rules (details in `references/template-structure.md`):
- **name**: lowercase, underscores only (no spaces, no hyphens). Generative outputs:
  `smi_` + zero-padded index (padding width = digit count of the maximum index, i.e.
  total count − 1; e.g. `smi_00` for 100 outputs since max index = 99 has 2 digits,
  `smi_000` for 1000 outputs since max index = 999 has 3 digits); representation/featurisation
  outputs: `feat_` + zero-padded index using the same padding rule (e.g. `feat_00` for
  100 dims, `feat_000` for 512 dims, `feat_0000` for 2048 dims); single-value predictors: a meaningful name like
  `logp` or `activity_score`.

  Prefer `feat_` and `smi_` for new incorporations — but these are **conventions, not
  enforced rules**, and the hub is genuinely split. Among existing featurizers `dim_`
  is the plurality (13 models against 10 using `feat_`, plus 7 `feature_` and 1
  `dimension_`), and `smi_` leads `smiles_` only 14 to 8. Nothing in the `ersilia`
  codebase checks any prefix, and no Ersilia documentation deprecates `dim_`. Do not
  "correct" an existing model's columns on the strength of this preference alone; see
  ersilia-os/ersilia#1901.
- **type**: `float`, `integer`, or `string` — nothing else.
- **direction**: `high` or `low` — whether a larger value means **more of the modelled
  property**. `high` means higher output values correspond to more of the property
  (e.g. a higher probability score means the molecule is more likely to have that
  activity). `low` means lower values correspond to more of the property (e.g.
  hydration free energy in kcal/mol, where more negative = more solvated). Leave
  **empty** (not the word "none") for sampling models and for representation models
  with abstract latent dimensions (e.g. neural embeddings like UniMol) where
  individual dimensions have no interpretable direction. Fingerprints are `high`,
  whether counts (e.g. Morgan counts) or 0/1 bit vectors (e.g. Morgan bits, Avalon),
  since a higher value means more of that structural feature. Pixels of a descriptor
  grid such as MolMap (eos6m4j) take the direction of the descriptor or bit they map
  to; pixels that map to no feature, such as padding that is always 0, are left
  empty, and so are grid or image embeddings whose pixels map to no named feature.
  Standard deviations, variances and uncertainties
  reported next to a prediction (e.g. `pka_stddev`, aleatoric and epistemic
  uncertainty) are `high`, because a larger value means more spread. Projection
  coordinates (e.g. PCA or t-SNE axes) are left empty.

  **`direction` is magnitude, not desirability.** It says nothing about what is wanted
  in a drug candidate. A cardiotoxicity score is `high` because the number rises with
  cardiotoxicity, even though *less* cardiotoxicity is what you want. The name of the
  vocabulary file, `desired_directions.txt`, pushes readers towards the wrong reading;
  ignore it. The accepted values are `high`, `low` or empty.

  This was applied inconsistently across the hub before a 2026 sweep corrected 51
  models: hERG blockade was `high` in four models while cardiotoxicity and
  cytotoxicity were `low`, and synthetic accessibility was `high` in two models and
  `low` in a third. All of those describe rising property magnitude and should have
  agreed.
- **description**: one plain-English sentence, no commas.

The row count of this file is not free: **`Output Dimension` in `metadata.yml` must
equal the number of data rows here**, and `/model-incorporation-metadata` relies on it.
If you change the number of output columns, update the metadata to match.

Examples from real Ersilia models. These are shown **as they exist in the hub**, which is
why two of them use `dim_` and `smiles_` rather than the preferred `feat_` and `smi_` —
the preference is recent, the models are not:

**eos3b5e — annotation, single output:**
```
name,type,direction,description
mol_weight,float,high,The calculated molecular weight of the molecule in g/mol
```

**eos7ike — annotation, multi-output:**
```
name,type,direction,description
rb,integer,high,Low flexibility (rotatable bonds lower or equal than 5)
glob,integer,high,Low globularity (lower or equal than 0.25)
primary_amine,integer,high,Determines if a molecule has a primary amine
```

**eos5axz — representation (first 2 of 2048 dims shown):**
```
name,type,direction,description
dim_0000,integer,high,Morgan count fingerprint dimension 0 with radius 3 and 2048 bits
dim_0001,integer,high,Morgan count fingerprint dimension 1 with radius 3 and 2048 bits
```

**eos2hzy — sampling (first 2 of 100 shown):**
```
name,type,direction,description
smiles_00,string,,Compound index 0 queried with the PubChem API
smiles_01,string,,Compound index 1 queried with the PubChem API
```

**eos6ost — sampling (first 2 of 1000 shown):**
```
name,type,direction,description
smi_000,string,,Generated compound index 0 using pre-trained LibInvent model
smi_001,string,,Generated compound index 1 using pre-trained LibInvent model
```

---

## Phase 5 – Update install.yml

Open `<template-repo-path>/install.yml` and replace the placeholder entries with the
actual dependencies.

Format:
```yaml
python: "3.10"   # match what the source model was tested on; minimum 3.8

commands:
  - ["pip", "torch", "2.0.1+cpu", "--index-url", "https://download.pytorch.org/whl/cpu"]
  - ["conda", "rdkit", "2023.09.1", "conda-forge"]
  - ["pip", "git+https://github.com/org/repo.git@v1.2.3"]
  - "some-shell-command --if-needed"
```

Rules:
- Pin every version. Check the source model's requirements file for exact versions;
  if a range is given, use the upper bound or the version the model was tested on.
- **CPU-only packages**: Ersilia models run on CPU. Always install CPU-only builds of
  GPU packages — never include CUDA, GPU, or `cudatoolkit` entries:
  - PyTorch: use the `+cpu` suffix and the CPU wheel index:
    `["pip", "torch", "2.0.1+cpu", "--index-url", "https://download.pytorch.org/whl/cpu"]`
  - TensorFlow: use `tensorflow-cpu` instead of `tensorflow`.
  - JAX: use `jax[cpu]` instead of `jax`.
  - Do not add any `cudatoolkit`, `cuda-toolkit`, or `nvidia-*` conda packages.
- Use `conda` entries for packages best installed via conda (e.g. `rdkit`, `openbabel`).
- Use `pip` entries for PyPI packages.
- Use a git URL entry for packages not on PyPI.
- Use a plain string for arbitrary shell commands (e.g. `pip install -e .`).

See `references/template-structure.md` for more examples.

---

## Phase 6 – Create Example Files

### run_input.csv
Create `<template-repo-path>/model/framework/examples/run_input.csv` with exactly
three SMILES strings. Ersilia models always take SMILES as input.

Fetch 3 random SMILES from the Ersilia maintained inputs file:

```bash
python - <<'EOF'
import urllib.request, csv, random
url = "https://raw.githubusercontent.com/ersilia-os/ersilia-model-hub-maintained-inputs/main/inputs/example.csv"
with urllib.request.urlopen(url) as f:
    rows = list(csv.DictReader(line.decode() for line in f))
sample = random.sample(rows, 3)
print("smiles")
for r in sample:
    print(r["input"])
EOF
```

Write the output to `run_input.csv`.

### run_output.csv
To produce `run_output.csv`, actually run the model:

1. Create and activate an isolated conda environment (do NOT pollute the base env):
   ```bash
   conda create -n eos-test python=<version-from-install.yml> -y
   conda activate eos-test
   ```
2. Install all dependencies listed in `install.yml` in the order they appear.
3. Run the model via `run.sh` (NOT by calling main.py directly) from the template repo root:
   ```bash
   bash model/framework/run.sh model/framework \
     model/framework/examples/run_input.csv \
     /tmp/run_output.csv
   ```
4. Inspect the output — verify row count (3), column names match run_columns.csv,
   and values are in the expected range.
5. Check that one loaded model can be reused, the way warm serving calls it. From the same
   environment and repo root, call `run_tool()` twice on one `load_tool()` result:
   ```bash
   python - <<'EOF'
   import sys
   sys.path.insert(0, "model/framework/code")
   sys.argv = ["main.py"]
   import main
   model = main.load_tool()
   inp = "model/framework/examples/run_input.csv"
   main.run_tool(model, inp, "/tmp/run_output_1.csv")
   main.run_tool(model, inp, "/tmp/run_output_2.csv")
   EOF
   diff /tmp/run_output_1.csv /tmp/run_output_2.csv && echo identical
   ```
   Both runs must succeed and give the same output. A difference means something is kept
   between batches (or, for a model with `Variable` output consistency, that it is stochastic:
   then only check that both runs succeed and have 3 rows).
6. Copy the output of step 3 to `<template-repo-path>/model/framework/examples/run_output.csv`.

If the model fails, debug the environment (missing package, wrong path, CUDA issue)
before writing the file. DO NOT FABRICATE OUTPUT VALUES.

---

## Phase 7 – Training data

Every model has a training data record: `model/framework/fit/training_data/training_data.json`,
kept in git. It says what data the model was trained on and under which licence, or why
there is none. The data files go in `training_data/data/` and a one-sentence `README.md`
that points to the record sits next to them; both are stored with eosvc, the record never.
Read `references/training-data.md` first: it holds the rules (data licence, extraction,
naming, bucket). The keys and values of the record are defined only in ersilia's JSON
Schema, `ersilia/hub/content/metadata/training_data.schema.json`, where each one has a
one-line description, and explained in the Ersilia Book
([Training data](https://ersilia.gitbook.io/ersilia-book/ersilia-model-hub/model-contribution/model-template#training-data)).
`examples/training-data/` has one record.

**This phase is interactive.** Stop at each gate below and ask with AskUserQuestion.
Do not extract, write or upload anything a gate covers until the user has answered it.
Name the model and say what you found in each question, so it reads on its own. Keep the
answers for the summary at the end of the phase: they go into the PR's review notes, not
into the record.

Scripts are in `<skill-dir>/scripts/` (`<skill-dir>` is the folder this file is in). Run
them with the `ersilia` conda environment or any Python 3.11+; RDKit is optional. They
check the record with ersilia's own checker: from the installed ersilia package if it has
it, otherwise from ersilia's master branch on GitHub. Until an ersilia release ships it,
pass `--checker <ersilia checkout>`. The check prints the checker it used; the schema is
in `metadata/` next to it. The scripts that write or upload only print a plan unless
given `--yes`. After changing a script, run its self-test:
`python <skill-dir>/scripts/selftest_training_data.py --checker <ersilia checkout>`.

### Step 1 — Find the data

Search in the order the reference gives ("Where to look"): Hub records of shared
components, the template repo and its checkpoints, the full upstream tree, the deposits,
the paper source, the model bundle. Then confirm that this data trained the shipped
weights ("Confirm which data trained the shipped weights"). For Representation and
Sampling models, list each dataset the model depends on as a library, with its
`dataset_role` (see the reference).

**Gate 1 — Data.** Show what you found: dataset, where it is (URL, path, DOI, release),
number of molecules, which file the model was trained on, and how you confirmed it
(hashes, checkpoint shapes, vocabulary). Name any test set you found, and any copy of the
training set in `model/checkpoints/`. Or say that you found nothing and where you looked.
Options:

- **Use this** (store it, or for a public corpus, record a pointer)
- **Another source**: the user gives a path or URL
- **No data available**: a record without files; offer the statuses that fit
  (`unreleased`, `confidential`, `no_training_set`…) and ask for the reason
- **Pointer only**: a library with the status `pointer`; nothing stored
- **Rebuild it** from published rules and public data, only when the authors describe
  the build exactly; not the default

### Step 2 — Map outputs to files (Annotation only)

Write one `smiles,value` file per output column of `run_columns.csv` into
`model/framework/fit/training_data/data/`, following the extraction rules in the
reference: take the threshold from the model, never choose one; drop only declared
sentinels; keep the train split. Run
`python <skill-dir>/scripts/build_training_data.py <repo> --suggest-names` to check the
file names.

**Gate 2 — Mapping.** Show a table: output column → source file and column → threshold and
where it came from → rows. For outputs without a file, the proposed status and reason.
Options: **ok**; **fix a mapping** (the user says which); **leave an output without a
file** (status and reason).

### Step 3 — Licence of the data

Trace the licence of the data to where it was published (database terms, article licence,
deposit metadata). Never use the model code licence.

**Gate 3 — Licence.** Show the licence, the URL where it was read, and the basis. Warn
clearly when the basis is `repo-license`, when the licence is `NOASSERTION`, or when it is
non-commercial, no-derivatives or proprietary. Options: **confirm**; **correct** (the user
gives the licence and its source); **record as `NOASSERTION`**.

### Step 4 — Build and check

Write `training_data.json` from the answers, then:

```bash
python <skill-dir>/scripts/build_training_data.py <template-repo-path>         # shows the changes
python <skill-dir>/scripts/build_training_data.py <template-repo-path> --yes   # writes them
python <skill-dir>/scripts/check_training_data.py <template-repo-path>
```

The builder computes for each entry with a file its `sha256` (right after `file`),
`n_rows`, `n_positives` for binary and binarised data, and `n_unparseable_smiles` when
RDKit is installed, all from the files, and the one-sentence `README.md`. It prints every
value it changes, with the old one, and writes only with `--yes`. The check runs ersilia's
checker on the record, then checks the files: each one exists, its sha256, row and
positive counts match, endpoint files have the columns `smiles,value` (0 or 1 for binary
and binarised data), no file in `data/` is missing from the record, the endpoints follow
`run_columns.csv` in order. It changes nothing. Fix every error it reports, and run the
builder again after any change to a data file.

**Gate 4 — Bucket.** Propose public or private, following the rule in the reference: private
only for stored proprietary data or confidential partner data. Give the reason, and say if
the same data is also in `model/checkpoints/` (then it is public anyway, and
`licence_note` says where; the upload then needs `--proprietary-already-public`). The user
confirms or changes it.

### Step 5 — Upload

```bash
python <skill-dir>/scripts/upload_training_data.py <template-repo-path> --bucket <public|private>
```

Without `--yes` it only prints the plan and changes nothing. **Gate 5 — Upload.** Show the
plan: number of files, size, bucket, flags, the sha256 values it would add to
`training_data.json`, the lines it adds to and removes from `.gitignore`, the
`access.json` change, the old-layout files it found in eosvc, and its `git:` line (what
will need a commit). Quote those lines; do not describe them from memory. Upload only on
a yes:

```bash
python <skill-dir>/scripts/upload_training_data.py <template-repo-path> --bucket <public|private> --yes
rm -rf <template-repo-path>/.eosvc
```

It needs eosvc 1.4.0 or later (`eosvc sha256`) in the `eosvc` conda environment, and the
AWS CLI with the eosvc credentials (it lists both buckets). With `--yes` it writes the
missing sha256 values, `README.md`, `access.json` and `.gitignore`, uploads only
`fit/training_data/data` and `fit/training_data/README.md`, then reads back the sha256
that eosvc stored with each file, compares it with the record, and checks that
`training_data.json` did not reach S3. It stops before writing anything if a recorded
sha256 no longer matches its file, if stored proprietary data would go public without
`--proprietary-already-public`, or if `data/` is already in eosvc (eosvc overwrites
without warning: see "Replace stored data" below). It never commits and never deletes:
files of the old layout (`manifest.csv`, `coverage.csv`, `provenance.csv`, CSVs directly
in `training_data/`, an old `training_data.json`) stay in eosvc. Removing them is a
separate step that needs the user's yes.

Upload before the pull request is opened: its check compares the sha256 in the record with
the one in eosvc, and a record on the default branch must have its data in eosvc. Commit
`training_data.json`, `.gitignore` and `access.json` with the model.

End the phase with a short summary for the user: files and rows, licence and basis, bucket,
the answers at each gate, and any flag (NC, ND, proprietary, `NOASSERTION`, weak basis)
for the PR's review notes.

### Refit of a model already in the Hub

When a model is refitted on new data:

1. `gh repo clone ersilia-os/<id> <dir> -- --depth 1`. Do not change code, checkpoints or
   `metadata.yml` beyond the refit itself.
2. Run Steps 1–4 on the clone. If its `data/` is already in eosvc, Step 5 uses the
   replace script instead of the upload script.

### Replace stored data

Use this for data files already in eosvc: a refit, or a fix found in review.

```bash
python <skill-dir>/scripts/replace_training_data.py <repo> --bucket <public|private>
```

Run the builder with `--yes` first: the record must hold the sha256 of the new files. The
plan runs the check, downloads the stored `data/` to a temporary folder and lists every
file as `same`, `changed`, `new` or `stale` (stored but no longer local), with row counts.
It stops if a data file would change (needs a decision, then `--allow-data-change`), if
stored files would be left behind (`--keep-stale` accepts that; the script never
deletes), or if nothing changed. `--bucket` must match `access.json`. Show the list to the
user and replace only on a yes, with `--yes`: the stored files are kept in a backup folder
(printed; keep it until the change is accepted), the new ones are uploaded, their stored
sha256 values compared and the files downloaded again to confirm them. Then commit
`training_data.json` in a pull request and merge it soon: until then the record on the
default branch no longer matches eosvc.

### Check any Hub model without a clone

`python <skill-dir>/scripts/check_training_data.py --remote <id> [<id> ...]` reads the
record, `run_columns.csv` and `access.json` from GitHub and compares the sha256 of each
file with the one stored in the public bucket, with no credentials and no download.
`--with-data` downloads the files and runs every check.

---

## Final Checklist

Before declaring the work done, verify:

- [ ] `model/checkpoints/` contains all required files, and `main.py` loads them from there (no downloads at run time). It is committed to git unless a file is 100 MiB or larger; then it is gitignored, named in `access.json` and uploaded with eosvc. A populated `model/framework/fit/` is always on eosvc
- [ ] `model/framework/fit/training_data/training_data.json` built, `check_training_data.py`
  passes, its data files and `README.md` are uploaded to the bucket the user confirmed,
  and the record itself is in git (`.gitignore` ends with the `#eosvc managed` block)
- [ ] `mock.txt`, `.gitattributes` and `.eosvc/` deleted from the template root
- [ ] `model/framework/code/main.py` defines top-level `load_tool()` and `run_tool(model, input_file, output_file)`, keeps the template's `__main__` block, does no work at module level, and runs end-to-end without errors; `run.sh` is unchanged (the default single line)
- [ ] `model/framework/columns/run_columns.csv` has correct headers and follows naming rules
- [ ] `install.yml` has all dependencies pinned to exact versions
- [ ] `model/framework/examples/run_input.csv` has 3 SMILES rows
- [ ] `model/framework/examples/run_output.csv` was produced by actually running the model
- [ ] No hardcoded absolute paths anywhere in the code
- [ ] `metadata.yml` is consistent with the files produced: model type (Task field)
  matches the outputs and output column names match what is declared

---

## Next steps

> **Remaining steps:**
> 1. Run `/ersilia-model-test` to validate the model runs correctly
> 2. Optional: run `/model-incorporation-reproduce` to verify the model performs as reported in the paper
> 3. Optional: run `/model-optimization` to make the model smaller without changing its outputs; it edits `install.yml` and leaves the change uncommitted, so run it before `/model-incorporation-pr`
> 4. Run `/model-incorporation-pr` to commit, push, open the pull request and, with your approval, merge it once every check is green
> 5. Run `/model-incorporation-release` to follow the workflows until the model is released and close the request (Ersilia maintainers also file the paper)

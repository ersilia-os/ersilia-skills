# Training data: eos633t (moler-enamine-blocks)

This folder records the data this model was trained on, or why there is none.
Nothing was re-standardised, re-split or re-binarised; SMILES are as published
upstream. The licence below is the licence of the DATA, not of the model code.

## Status

- Status: `partial` (some outputs or dependencies stored, others recorded without a file)
- Task: Sampling / Generation

## Data dependencies

### 1. `generative-training`: GuacaMol standardised dataset (derived from ChEMBL 24)

- Version: GuacaMol v1 (train/valid/test .smiles files)
- Size: 1,273,104 training (79,568 validation / 238,706 test) as reported by the MoLeR preprocessing output
- Labels: none
- Source: https://figshare.com/projects/GuacaMol/56639
- Licence of the data: `CC-BY-SA-3.0`
- Where it was read: https://chembl.gitbook.io/chembl-interface-documentation/about
- Basis: `database-terms` (terms of use of the source database)
- Stored here: no (yes: the GuacaMol training set is a single downloadable SMILES file of 1.27M molecules, under 5M rows)
- Why: The model loads a MoLeR VAE checkpoint (checkpoints/MODEL_DIR) via molecule-generation's load_model_from_directory and uses its encoder/decoder; the upstream microsoft/molecule-generation README distributes exactly one default-hyperparameter checkpoint and documents GuacaMol-format data with those row counts. GuacaMol's own README states the training set is standardised ChEMBL, so ChEMBL's CC-BY-SA-3.0 propagates.
- Confidence: medium

### 2. `fragment-library`: Enamine building blocks / fragments set shipped as fragments_from_enamine.smi

- Version: not recorded; download date unknown
- Size: 254,517
- Labels: none
- Source: https://enamine.net/building-blocks
- Licence of the data: `LicenseRef-Proprietary-Enamine`
- Where it was read: https://enamine.net/building-blocks
- Basis: `database-terms` (terms of use of the source database)
- Stored here: `fragments.csv`
- Why: main.py reads BLOCKS_LIST = checkpoints/fragments_from_enamine.smi at run time and encodes batches of these blocks, decoding them onto the input molecule's Murcko scaffold. The fragment pool is a fixed library the model draws from, not just an example input.
- Confidence: high

## Files

| file | rows | content | licence |
|---|---|---|---|
| `fragments.csv` | 254517 | `smiles` | `LicenseRef-Proprietary-Enamine` |

Per-file source and licence trail: `manifest.csv`.

All dependencies: `provenance.csv`.

## Approvals

| step | decision | by | date |
|---|---|---|---|
| bucket | public (moved from the private bucket: the fragments are already public in model/checkpoints/) | GemmaTuron | 2026-12-03 |

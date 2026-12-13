# Training data: eos42ez (antibiotics-ai-cytotox)

This folder records the data this model was trained on, or why there is none.
It was generated from Ersilia's training-data collection (5 October 2026).
Values are copied from the collection tables. Nothing was re-standardised,
re-split or re-binarised; SMILES are as published upstream.

The licence below is the licence of the DATA, not of the model code.

## Status

- Status: `extracted`
- Task: Annotation / Activity prediction

## Source

- Data source: Wong et al. cytotoxicity screens in HepG2, HSkMC and IMR-90, Nature 2023 (90% cell-viability cut-off)
- Retrieved from: `felixjwong/antibioticsai/final_checkpoints/datasets.xlsx`

## Licence

- Licence of the data: `MIT`
- Where it was read: https://github.com/felixjwong/antibioticsai/blob/main/LICENSE
- Basis: `repo-license` (LICENSE file of a GitHub repository hosting a copy of the data. This is a code licence, so it is a weak basis for the data licence)

## Files

- ML task: classification
- Percent actives (all files): 7.0
- 3 files, 39267 unique SMILES, 117936 measurements

Each file has two columns: `smiles` and `value` (`0`/`1` for classification, a real number for regression).

| file | rows | positives | label | licence |
|---|---|---|---|---|
| `cytotoxicity_hepg2.csv` | 39312 | 3341 | binary | `MIT` |
| `cytotoxicity_hskmc.csv` | 39312 | 1490 | binary | `MIT` |
| `cytotoxicity_imr90.csv` | 39312 | 3447 | binary | `MIT` |

Per-file source and licence trail: `manifest.csv`.

# Training data: eos1soi (non-growing-antimicrobial)

This folder records the data this model was trained on, or why there is none.
It was generated from Ersilia's training-data collection (5 October 2026).
Values are copied from the collection tables. Nothing was re-standardised,
re-split or re-binarised; SMILES are as published upstream.

The licence below is the licence of the DATA, not of the model code.

## Status

- Status: `extracted`
- Task: Annotation / Activity prediction

## Source

- Data source: Published screen against non-growing uropathogenic E. coli (npj Antimicrobials 2025, s44259-025-00097-0)
- Retrieved from: `ersilia-os/eos1soi/model/framework/fit/data/train_filtered.csv`

## Licence

- Licence of the data: `NOASSERTION`
- Basis: `unrecorded` (no licence statement was found)
- `NOASSERTION` means no terms could be established either way. It is not a permission.

## Files

- ML task: classification
- Percent actives (all files): 0.7
- 1 files, 5584 unique SMILES, 5584 measurements

Each file has two columns: `smiles` and `value` (`0`/`1` for classification, a real number for regression).

| file | rows | positives | label | licence |
|---|---|---|---|---|
| `nongrowing_antimicrobial_rank.csv` | 5584 | 37 | binary | `NOASSERTION` |

Per-file source and licence trail: `manifest.csv`.

## File names

Files are named after the model's current output columns (`run_columns.csv`). The names used in the original collection are kept in `manifest.csv` (`original_file`) and `coverage.csv` (`original_endpoint`). Values are unchanged: they are the original training labels.

# Training data: eos19dk (molcompass)

This folder records the data this model was trained on, or why there is none.
It was generated from Ersilia's training-data collection (5 October 2026).
Values are copied from the collection tables. Nothing was re-standardised,
re-split or re-binarised; SMILES are as published upstream.

The licence below is the licence of the DATA, not of the model code.

## Status

- Status: `pointers_only` (public data recorded as pointers; nothing stored)
- Task: Representation / Projection

## Data dependencies

### 1. `reference-set`: ChEMBL v23 molecular structures (standardised with molvs, ECFP radius 3 / 2048 bits)

- Version: ChEMBL 23
- Size: 1,564,049
- Labels: none
- Source: https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBLdb/releases/chembl_23/
- Licence of the data: `CC-BY-SA-3.0`
- Where it was read: https://chembl.gitbook.io/chembl-interface-documentation/about
- Basis: `database-terms` (terms of use of the source database)
- Stored here: no (storable? no: 1.56M structures from a public database release, and the exact molvs-standardised subset was never published — the MolCompass authors explicitly excluded the training code and data from the repository)
- Why: The shipped checkpoint model/checkpoints/ecfp_3_2048_2d.pkl is a 4-layer parametric t-SNE network (weights + batchnorm statistics) that predict.py runs forward on ECFP(radius 3, 2048 bits). The paper states: 'The model was trained using molecular structures from ChEMBL v.23. The dataset contained 1,564,049 molecular structures.' — a learned projection fitted on that reference space.
- Confidence: high

All dependencies: `provenance.csv`.

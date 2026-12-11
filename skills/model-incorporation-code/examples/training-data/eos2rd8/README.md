# Training data: eos2rd8 (molt5-smiles-to-caption)

This folder records the data this model was trained on, or why there is none.
It was generated from Ersilia's training-data collection (5 October 2026).
Values are copied from the collection tables. Nothing was re-standardised,
re-split or re-binarised; SMILES are as published upstream.

The licence below is the licence of the DATA, not of the model code.

## Status

- Status: `partial` (some outputs or dependencies stored, others recorded without a file)
- Task: Representation / Featurization

## Data dependencies

### 1. `self-supervised-pretraining`: ZINC-15 SMILES (zinc_span_corruption) mixed with C4 text

- Version: ZINC-15; C4 v2.2.0
- Size: ~100000000
- Labels: none
- Source: https://drive.google.com/file/d/1N44fpvCKEqI3xorXH7Q9sOq2f4ylCUwz/view
- Licence of the data: `NOASSERTION`
- Basis: `unrecorded` (no licence statement was found)
- `NOASSERTION` means no terms could be established either way. It is not a permission.
- Stored here: no (storable? no: corpus too large / public database)
- Why: T5 span-corruption pretraining (zinc_and_c4_mix). ZINC publishes no licence. The C4 text corpus (ODC-BY) is a further, non-molecular dependency. The model loads laituan245/molt5-large-smiles2caption from Hugging Face at runtime. The ~100M ZINC figure is from the MolT5 paper as recalled and not re-read here.
- Confidence: medium

### 2. `supervised-pretraining`: ChEBI-20 (PubChem CIDs paired with ChEBI text descriptions)

- Version: ChEBI-20 (Text2Mol, 2021)
- Size: 33010
- Labels: text-captions
- Source: https://github.com/blender-nlp/MolT5/tree/main/ChEBI-20_data
- Licence of the data: `CC-BY-4.0`
- Where it was read: https://www.ebi.ac.uk/chebi/about
- Basis: `database-terms` (terms of use of the source database)
- Stored here: `captions.csv`
- Why: The smiles2caption checkpoint is fine-tuned on ChEBI-20. The captions are ChEBI annotations, which ChEBI publishes under CC BY 4.0. The structures are PubChem records.
- Confidence: medium

## Files

| file | rows | content | licence |
|---|---|---|---|
| `captions.csv` | 26407 | `smiles,description` | `CC-BY-4.0` |

Per-file source and licence trail: `manifest.csv`.

All dependencies: `provenance.csv`.

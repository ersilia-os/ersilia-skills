# Training-data examples

Real `fit/training_data/` records of Hub models, as stored in eosvc on 30 November 2026,
with a `training_data.json` reconstructed from them. **The data files themselves are not
included** (several are under non-commercial or proprietary terms), so
`check_training_data.py` reports them as missing here.

| model | case |
|---|---|
| `eos1soi` | Annotation, one output, file renamed to the `run_columns.csv` name |
| `eos42ez` | Annotation, three outputs; licence from a repo LICENSE, a weak basis |
| `eos12x7` | Annotation, nothing fitted: README and `coverage.csv` only |
| `eos24ci` | Representation, deterministic: one `none` dependency |
| `eos19dk` | Representation, public corpus recorded as a pointer only |
| `eos2rd8` | Representation, two dependencies: one pointer, one small file stored |
| `eos633t` | Sampling, proprietary Enamine fragments stored: `access.json` says `fit` is private, but the files were uploaded to the public bucket (also public in its checkpoints); to be reconciled |

These records were built from the October 2026 collection, before approvals were recorded,
so their READMEs have no "Approvals" section and say "generated from Ersilia's
training-data collection". A record built by the skill has both.

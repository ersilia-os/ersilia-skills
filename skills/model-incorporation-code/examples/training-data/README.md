# Training-data example

`eos42ez/training_data.json` is the record of `eos42ez`: an Annotation model with three
outputs, all stored, and a licence read from a repository LICENSE (a weak basis). It is
the record of the model's pull request of December 2026, with the keys `migration` and
`ml_task` removed and a `sha256` added after each `file`.

The data files are not included (three files of 3 MB), so `check_training_data.py`
reports them as missing here. The sha256 values are real: they were computed from the
copies of the three files that eosvc held on 30 December 2026 under the old layout
(`fit/training_data/<output>.csv` in `eosvc-models-public`), and their row and positive
counts match the record.

Other cases are in the records of other models, at
`model/framework/fit/training_data/training_data.json` in each model's repository:
`eos12x7` (Annotation, nothing fitted), `eos24ci` (Representation, nothing fitted),
`eos19dk` (a public dataset recorded as a pointer), `eos2rd8` (one library stored, two
pointers) and `eos633t` (Sampling, a proprietary fragment library stored in the public
bucket because the same file is public in its checkpoints).

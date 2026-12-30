"""Offline self-test of the training-data scripts (standard library only).

Builds a small model repo in a temporary folder and runs the scripts on it. eosvc and
the AWS CLI are replaced by stand-ins that keep "S3" in a local folder, so nothing
leaves the machine. Run it after changing any training-data script:

    python selftest_training_data.py --checker <ersilia checkout>
    python selftest_training_data.py --checker <ersilia checkout> --gitignores <dir>

``--checker`` is not needed once the installed ersilia has the checker. ``--gitignores``
also rewrites every ``<dir>/<model>/gitignore`` (for example the current ``.gitignore``
of each Hub model) and checks git keeps the record and ignores the rest of ``fit/``.
It takes a few seconds; the exit code is 0 when every test passes.
"""

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _training_data as td
from upload_training_data import new_gitignore

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE.parent / "examples/training-data/eos42ez/training_data.json"
MODEL = "eos9zz9"  # not a Hub model
CHECKER = ""
GITIGNORES = ""

FAKE_EOSVC = r"""
import hashlib, json, os, shutil, sys
from pathlib import Path

root = Path(os.environ["FAKE_S3"])
args = sys.argv[1:]
with open(root / "calls.log", "a") as log:
    log.write(" ".join(args) + "\n")
if args[:2] == ["sha256", "--help"]:
    sys.exit(2 if os.environ.get("FAKE_OLD_EOSVC") else 0)
cmd, path = args[0], args[2]
fit = json.loads(Path("access.json").read_text()).get("fit", "public")
bucket = root / f"eosvc-models-{fit}" / os.environ["EVC_REPO_NAME"]
rel = "model/framework/" + path if path.startswith("fit") else path
if cmd == "upload":
    src = Path(rel)
    for f in [src] if src.is_file() else [p for p in src.rglob("*") if p.is_file()]:
        dest = bucket / f
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(f, dest)
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        Path(f"{dest}.meta").write_text("0" * 64 if os.environ.get("FAKE_BAD_SHA") else digest)
    sys.exit(0)
src = bucket / rel
found = [src] if src.is_file() else sorted(
    p for p in src.rglob("*") if p.is_file() and p.suffix != ".meta"
)
if not found:
    print(f"Nothing found at {rel}")
    sys.exit(2)
missing = 0
for f in found:
    key = f.relative_to(bucket).as_posix()
    if cmd == "download":
        Path(key).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(f, key)
    elif Path(f"{f}.meta").exists():
        print(f"{Path(f'{f}.meta').read_text()}  {key}")
    else:
        missing += 1
        print(f"No sha256 in S3: {key}", file=sys.stderr)
sys.exit(1 if missing else 0)
"""

FAKE_AWS = r"""
import os, sys
from pathlib import Path

bucket, _, prefix = sys.argv[3][len("s3://"):].partition("/")
base = Path(os.environ["FAKE_S3"]) / bucket
for f in sorted(base.rglob("*")) if base.exists() else []:
    key = f.relative_to(base).as_posix()
    if f.is_file() and f.suffix != ".meta" and key.startswith(prefix):
        print(f"2026-12-30 10:00:00 {f.stat().st_size:>10} {key}")
"""

DATA = {
    "activity_a": "smiles,value\nCCO,1\nCCN,0\nc1ccccc1,1\nCC(=O)O,0\n",
    "activity_b": "smiles,value\nCCO,0\nCCN,1\nCCC,0\n",
}


def write(path: Path, text: str) -> None:
    """Write a file, making its folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def snapshot(folder: Path) -> dict[str, bytes]:
    """Return every file under folder, outside .git, with its bytes."""
    return {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in folder.rglob("*")
        if p.is_file() and ".git" not in p.relative_to(folder).parts
    }


def is_ignored(repo: Path, path: str) -> bool:
    """Return whether the .gitignore patterns of repo ignore path."""
    r = subprocess.run(
        ["git", "-C", str(repo), "check-ignore", "--no-index", "-q", path]
    )
    return r.returncode == 0


class TrainingDataScripts(unittest.TestCase):
    """The scripts on a two-output Annotation model."""

    def setUp(self) -> None:
        """Write the model repo, its data and the stand-ins for eosvc and aws."""
        self.tmp = Path(tempfile.mkdtemp(prefix="selftest_training_data_"))
        self.s3 = self.tmp / "s3"
        self.s3.mkdir()
        tools = self.tmp / "bin"
        tools.mkdir()
        for name, code in (("eosvc", FAKE_EOSVC), ("aws", FAKE_AWS)):
            write(tools / name, f"#!{sys.executable}\n{code}")
            (tools / name).chmod(0o755)
        self.eosvc = str(tools / "eosvc")
        self.env = {
            **os.environ,
            "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}",
            "FAKE_S3": str(self.s3),
        }
        self.repo = self.tmp / MODEL
        self.folder = self.repo / td.FIT
        example = json.loads(EXAMPLE.read_text())
        endpoints = []
        for name, entry in zip(DATA, example["endpoints"], strict=False):
            for key in ("sha256", "n_rows", "n_positives", "n_unparseable_smiles"):
                entry.pop(key)
            entry.update(name=name, file=f"data/{name}.csv", note="Self-test data.")
            endpoints.append(entry)
            write(self.folder / "data" / f"{name}.csv", DATA[name])
        example.pop("licence_note")
        example.update(eos_id=MODEL, slug="selftest-model", endpoints=endpoints)
        example["caveat"] = "Self-test record."
        td.write_record(self.folder / td.SPEC, example)
        write(
            self.repo / td.RUN_COLUMNS,
            "name,type,direction,description\n"
            + "".join(f"{n},float,high,x\n" for n in DATA),
        )
        write(
            self.repo / ".gitignore",
            "__pycache__/\n\n#eosvc managed\nmodel/framework/fit/*\n",
        )
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, env=self.env)

    def tearDown(self) -> None:
        """Remove the temporary folder."""
        shutil.rmtree(self.tmp)

    def run_script(self, script: str, *args: str, **env: str) -> tuple[int, str]:
        """Run a script on the repo; return its exit code and output."""
        extra = (
            ["--eosvc", self.eosvc] if script.startswith(("upload", "replace")) else []
        )
        checker = ["--checker", CHECKER] if script != "build" else []
        r = subprocess.run(
            [sys.executable, str(HERE / f"{script}_training_data.py"), str(self.repo)]
            + [*args, *checker, *extra],
            capture_output=True,
            text=True,
            env={**self.env, **env},
        )
        return r.returncode, r.stdout + r.stderr

    def record(self) -> dict:
        """Return the record as it is on disk."""
        return json.loads((self.folder / td.SPEC).read_text())

    def built(self) -> None:
        """Fill in sha256 and counts, as the user would before the upload."""
        code, out = self.run_script("build", "--yes")
        self.assertEqual(code, 0, out)

    def calls(self) -> list[str]:
        """Return the eosvc calls made so far."""
        log = self.s3 / "calls.log"
        return log.read_text().splitlines() if log.exists() else []

    def test_example_passes_the_schema(self) -> None:
        """The example record passes ersilia's checker."""
        self.assertEqual(td.load_checker(CHECKER).check_training_data(EXAMPLE), [])

    def test_build_plans_then_writes(self) -> None:
        """The builder writes nothing without --yes, then fills sha256 and counts."""
        before = snapshot(self.repo)
        code, out = self.run_script("build")
        self.assertEqual(code, 0, out)
        self.assertIn("Plan only", out)
        self.assertEqual(snapshot(self.repo), before)
        self.built()
        entry = self.record()["endpoints"][0]
        self.assertEqual(list(entry)[list(entry).index("file") + 1], "sha256")
        self.assertEqual((entry["n_rows"], entry["n_positives"]), (4, 2))
        self.assertEqual((self.folder / "README.md").read_text(), td.readme_text(MODEL))
        self.assertIn("Nothing to change", self.run_script("build")[1])

    def test_check_passes_and_catches_broken_files(self) -> None:
        """A good record passes; each broken file or key is an error."""
        self.built()
        code, out = self.run_script("check")
        self.assertEqual(code, 0, out)
        self.assertIn("ok ", out)
        good = snapshot(self.repo)
        a = self.folder / "data/activity_a.csv"
        cases = [
            (
                lambda: a.write_text(DATA["activity_a"] + "CCCC,1\n"),
                "sha256 does not match",
            ),
            (
                lambda: a.write_text(DATA["activity_a"].replace("value", "label")),
                "columns",
            ),
            (
                lambda: a.write_text(DATA["activity_a"].replace(",1\n", ",0.7\n")),
                "not 0 or 1",
            ),
            (
                lambda: write(self.folder / "data/extra.csv", "smiles,value\n"),
                "extra.csv",
            ),
            (lambda: a.unlink(), "not found"),
            (lambda: self.edit(lambda r: r.update(migration={})), "migration"),
            (lambda: self.edit(lambda r: r["endpoints"].reverse()), "same order"),
            (
                lambda: self.edit(lambda r: r["endpoints"][1].update(n_rows=9)),
                "n_rows is 9",
            ),
        ]
        for change, message in cases:
            change()
            code, out = self.run_script("check")
            self.assertEqual(code, 1, out)
            self.assertIn(message, out)
            self.restore(good)

    def edit(self, change) -> None:
        """Change the record on disk."""
        record = self.record()
        change(record)
        td.write_record(self.folder / td.SPEC, record)

    def restore(self, files: dict[str, bytes]) -> None:
        """Put the repo back as it was in a snapshot."""
        for rel in set(snapshot(self.repo)) - set(files):
            (self.repo / rel).unlink()
        for rel, data in files.items():
            (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / rel).write_bytes(data)

    def test_upload_plan_changes_nothing(self) -> None:
        """Without --yes the upload changes no file and uploads nothing."""
        self.built()
        self.edit(lambda r: r["endpoints"][1].pop("sha256"))
        write(self.s3 / f"eosvc-models-public/{MODEL}/{td.FIT}/manifest.csv", "old\n")
        before = snapshot(self.repo)
        code, out = self.run_script("upload", "--bucket", "public")
        self.assertEqual(code, 0, out)
        for text in ("Plan only", "sha256 of data/activity_b.csv", "old layout stay"):
            self.assertIn(text, out)
        self.assertEqual(snapshot(self.repo), before)
        self.assertEqual(self.calls(), ["sha256 --help"])

    def test_upload_sends_only_data_and_readme(self) -> None:
        """With --yes only data/ and README.md go to eosvc, and git keeps the record."""
        self.built()
        self.edit(lambda r: r["endpoints"][1].pop("sha256"))
        old = self.s3 / f"eosvc-models-public/{MODEL}/{td.FIT}/manifest.csv"
        write(old, "old\n")
        code, out = self.run_script("upload", "--bucket", "public", "--yes")
        self.assertEqual(code, 0, out)
        stored = self.s3 / f"eosvc-models-public/{MODEL}/{td.FIT}"
        self.assertEqual(
            sorted(k for k in snapshot(stored) if not k.endswith(".meta")),
            ["README.md", "data/activity_a.csv", "data/activity_b.csv", "manifest.csv"],
        )
        uploads = [c for c in self.calls() if c.startswith("upload")]
        self.assertEqual(
            uploads,
            [
                "upload --path fit/training_data/data",
                "upload --path fit/training_data/README.md",
            ],
        )
        self.assertIn("sha256", self.record()["endpoints"][1])
        self.assertEqual(
            json.loads((self.repo / "access.json").read_text()), {"fit": "public"}
        )
        ignore = (self.repo / ".gitignore").read_text().splitlines()
        self.assertEqual(ignore[-5:], td.GITIGNORE_BLOCK)
        self.assertFalse(is_ignored(self.repo, f"{td.FIT}/{td.SPEC}"))
        code, out = self.run_script("upload", "--bucket", "public")
        self.assertEqual(code, 1, out)
        self.assertIn("replace_training_data.py", out)

    def test_upload_stops(self) -> None:
        """Old eosvc, a changed file, proprietary data or a wrong stored sha256 stop it."""
        self.built()
        good = snapshot(self.repo)
        code, out = self.run_script("upload", "--bucket", "public", FAKE_OLD_EOSVC="1")
        self.assertIn("1.4.0", out)
        (self.folder / "data/activity_a.csv").write_text(
            DATA["activity_a"] + "CCCC,0\n"
        )
        code, out = self.run_script("upload", "--bucket", "public", "--yes")
        self.assertIn("changed after its sha256 was written", out)
        self.restore(good)
        self.edit(
            lambda r: r["endpoints"][0].update(data_license="LicenseRef-Proprietary-X")
        )
        code, out = self.run_script("upload", "--bucket", "public", "--yes")
        self.assertIn("--proprietary-already-public", out)
        self.restore(good)
        code, out = self.run_script(
            "upload", "--bucket", "public", "--yes", FAKE_BAD_SHA="1"
        )
        self.assertEqual(code, 1, out)
        self.assertIn("Upload not confirmed", out)

    def test_replace(self) -> None:
        """Replacing stored data needs both flags, and keeps a backup."""
        self.built()
        self.assertEqual(self.run_script("upload", "--bucket", "public", "--yes")[0], 0)
        stored = self.s3 / f"eosvc-models-public/{MODEL}/{td.FIT}/data/activity_a.csv"
        write(self.folder / "data/activity_a.csv", DATA["activity_a"] + "CCCC,1\n")
        self.built()
        before = snapshot(self.repo)
        code, out = self.run_script("replace", "--bucket", "public")
        self.assertEqual(code, 1, out)
        self.assertIn("--allow-data-change", out)
        code, out = self.run_script(
            "replace", "--bucket", "public", "--allow-data-change"
        )
        self.assertEqual(code, 0, out)
        self.assertIn("Plan only", out)
        self.assertEqual(stored.read_text(), DATA["activity_a"])
        self.assertEqual(snapshot(self.repo), before)
        self.assertFalse((self.tmp / ".training_data_backup").exists())
        code, out = self.run_script(
            "replace", "--bucket", "public", "--allow-data-change", "--yes"
        )
        self.assertEqual(code, 0, out)
        self.assertEqual(stored.read_text(), DATA["activity_a"] + "CCCC,1\n")
        backup = next((self.tmp / ".training_data_backup").rglob("activity_a.csv"))
        self.assertEqual(backup.read_text(), DATA["activity_a"])


OLD_GITIGNORES = {
    "one line": "#eosvc managed\nmodel/framework/fit/*\n",
    "folder form": "model/framework/fit/\n.eosvc/\n",
    "skeleton kept": (
        "model/framework/fit/**\n!model/framework/fit/README.md\n"
        "!model/framework/fit/*/\n!model/framework/fit/*/.gitkeep\n"
    ),
    "checkpoints too": "#eosvc managed\nmodel/checkpoints/*\nmodel/framework/fit/*\n",
    "already right": "\n".join(td.GITIGNORE_BLOCK) + "\n",
    "none": "",
}


class GitignoreRewrite(unittest.TestCase):
    """The .gitignore rewrite keeps the record in git and ignores the rest of fit/."""

    def check(self, label: str, text: str) -> None:
        """Rewrite one .gitignore and ask git what it keeps."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q", tmp], check=True)
            (repo / ".gitignore").write_text(text)
            new, _, _ = new_gitignore(repo)
            (repo / ".gitignore").write_text(new)
            with self.subTest(label):
                self.assertEqual(new_gitignore(repo)[0], new, "not stable")
                self.assertEqual(new.splitlines()[-4:], td.GITIGNORE_BLOCK[1:])
                self.assertEqual(new.count(td.GITIGNORE_BLOCK[0]), 1)
                self.assertFalse(is_ignored(repo, f"{td.FIT}/{td.SPEC}"))
                for path in ("README.md", "data/x.csv", "manifest.csv"):
                    self.assertTrue(is_ignored(repo, f"{td.FIT}/{path}"), path)
                self.assertTrue(is_ignored(repo, "model/framework/fit/src/train.py"))
                if "model/checkpoints/*" in text:
                    self.assertTrue(is_ignored(repo, "model/checkpoints/model.pt"))

    def test_old_forms(self) -> None:
        """The forms of the fit lines found in Hub models."""
        for label, text in OLD_GITIGNORES.items():
            self.check(label, text)

    def test_hub_gitignores(self) -> None:
        """Every .gitignore given with --gitignores."""
        if not GITIGNORES:
            self.skipTest("no --gitignores folder given")
        files = sorted(Path(GITIGNORES).glob("*/gitignore"))
        self.assertTrue(files)
        for path in files:
            self.check(path.parent.name, path.read_text())
        print(f"\n{len(files)} .gitignore files rewritten", file=sys.stderr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "--checker", default="", help="local ersilia checkout or training_data.py"
    )
    ap.add_argument(
        "--gitignores", default="", help="folder of <model>/gitignore files"
    )
    a, rest = ap.parse_known_args()
    CHECKER, GITIGNORES = a.checker, a.gitignores
    if not CHECKER:
        # Only the installed ersilia: load_checker would otherwise download it.
        spec = importlib.util.find_spec("ersilia")
        locations = spec.submodule_search_locations if spec else None
        if not locations:
            sys.exit("Pass --checker <ersilia checkout>: ersilia is not installed.")
        CHECKER = str(Path(next(iter(locations))) / "hub/content/training_data.py")
        if not Path(CHECKER).is_file():
            sys.exit("Pass --checker <ersilia checkout>: this ersilia has no checker.")
    # Leave the user's git settings (a global excludes file) out of the git checks.
    os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    unittest.main(argv=[sys.argv[0], *rest])

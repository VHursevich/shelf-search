import io
import json
import sqlite3
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from shelf.__main__ import main
from shelf.evaluate import evaluate
from shelf.search import search
from shelf.store import Changes, rebuild


class Corpus(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name) / "notes"
        self.root.mkdir()
        self.db = self.root.parent / "index.sqlite"
        self.a = self.root / "one.md"
        self.a.write_text("# Café\nCold coffee over ice.")
        self.b = self.root / "two.txt"
        self.b.write_text("coffee ice cold. 雪")
        rebuild(self.root, self.db)

    def test_refresh(self):
        self.assertEqual(rebuild(self.root, self.db), Changes(unchanged=2))
        self.a.unlink()
        self.b.write_text("Chocolate")
        self.assertEqual(rebuild(self.root, self.db), Changes(updated=1, removed=1))
        self.assertFalse(search(self.db, "coffee"))
        self.assertEqual(search(self.db, "chocolate")[0].path, "two.txt")

    def test_rollback(self):
        self.a.write_text("replacement")
        self.b.write_bytes(b"\xff")
        self.assertRaises(ValueError, rebuild, self.root, self.db)
        self.assertTrue(search(self.db, "Café"))
        self.assertFalse(search(self.db, "replacement"))

    def test_phrases_and_exclusions(self):
        self.assertEqual([x.path for x in search(self.db, '"cold coffee"')], ["one.md"])
        self.assertEqual(search(self.db, "coffee -over")[0].path, "two.txt")
        self.assertFalse(search(self.db, "coffee oat", require_all=True))
        self.assertTrue(search(self.db, "cafe\u0301"))
        self.assertTrue(search(self.db, "雪"))
        self.assertFalse(search(self.db, '"café cold"'))

    def test_paths(self):
        other = self.root / "field"
        other.mkdir()
        (other / "extra.txt").write_text("coffee")
        (self.root / ".hidden.md").write_text("coffee")
        (self.root / "mirror").symlink_to(other, target_is_directory=True)
        rebuild(self.root, self.db)
        self.assertEqual(len(search(self.db, "coffee")), 3)
        self.assertEqual(search(self.db, "coffee in:field")[0].path, "field/extra.txt")

    def test_root_guard(self):
        self.assertRaises(ValueError, rebuild, self.root.parent, self.db)

    def test_invalid_queries(self):
        for query in ["", "-coffee", '"cold', '""', "in:"]:
            self.assertRaises(ValueError, search, self.db, query)

    def test_cli_json(self):
        out = io.StringIO()
        with redirect_stdout(out):
            main(["--db", str(self.db), "find", "coffee", "--json"])
        for row in json.loads(out.getvalue()):
            self.assertAlmostEqual(row["score"], sum(row["parts"].values()))

    def test_missing_index(self):
        missing = self.root / "none.sqlite"
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["--db", str(missing), "stats"])
        self.assertFalse(missing.exists())

    def test_benchmark(self):
        result = evaluate(
            self.db,
            [
                '{"query":"ice","relevant":["one.md","two.txt"]}',
                '{"query":"nothing","relevant":["two.txt"]}',
            ],
        )
        self.assertEqual(result["mrr"], 0.5)
        self.assertEqual(result["recall"], 0.5)

    def test_unrelated_db(self):
        path = self.root / "catalog.db"
        with sqlite3.connect(path) as con:
            con.execute("CREATE TABLE inventory(title)")
        self.assertRaises(ValueError, rebuild, self.root, path)

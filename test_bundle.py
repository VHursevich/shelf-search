import json, tempfile, shutil, subprocess, unittest
from pathlib import Path
from shelf.store import rebuild
from shelf.search import search
from shelf.bundle import bundle
from shelf.judgments import convert


class Offline(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.db = self.root / "notes.sqlite"
        self.target = self.root / "reader.html"

    def test_published_sample(self):
        rebuild("examples/logbook", self.db)
        self.assertEqual(bundle(self.db, self.target)["documents"], 14)
        self.assertEqual(self.target.read_bytes(), Path("docs/index.html").read_bytes())

    def test_escape(self):
        folder = self.root / "texts"
        folder.mkdir()
        (folder / "note.txt").write_text(
            "a </script><script>alert()</script> {{records}}"
        )
        rebuild(folder, self.db)
        bundle(self.db, self.target)
        self.assertNotIn("<script>alert()", self.target.read_text())
        self.assertNotIn(str(self.root), self.target.read_text())
        with self.assertRaises(FileExistsError):
            bundle(self.db, self.target)

    def test_limits(self):
        rebuild("examples/logbook", self.db)
        with self.assertRaises(ValueError):
            bundle(self.db, self.target, limit=1)
        with self.assertRaises(ValueError):
            bundle(self.db, self.db)

    @unittest.skipUnless(
        shutil.which("node"), "Node required for browser engine parity"
    )
    def test_javascript_matches_sqlite(self):
        rebuild("examples/logbook", self.db)
        q = [
            "clock drift",
            "in:motion wheel",
            '"rain gauge"',
            "reflection -glass",
            "quiet",
            "clicks",
            "hiss",
            "focus frame",
            "ø",
            "clock",
            "rain noise",
        ]
        script = """
  const {rank,indexNotes}=require('./lab/engine.js')
  const html=require('fs').readFileSync('docs/index.html','utf8')
  const raw=html.split('type="application/json">')[1].split('</script>')[0]
  const index=indexNotes(JSON.parse(raw))
  const queries=JSON.parse(process.argv[1])
  console.log(JSON.stringify(queries.map(([s,all])=>rank(index,s,.75,all).bm25.map(h=>[h.doc.path,h.score]))))
  """
        cases = [(t, all_terms) for t in q for all_terms in (False, True)]
        results = json.loads(
            subprocess.check_output(["node", "-e", script, json.dumps(cases)])
        )
        for (term, all_terms), result in zip(cases, results, strict=True):
            hits = search(self.db, term, limit=100, require_all=all_terms)
            self.assertEqual([x.path for x in hits], [r[0] for r in result])
            for hit, (_, value) in zip(hits, result):
                self.assertAlmostEqual(hit.score, value)

    def test_transfer(self):
        data = [
            dict(
                query="boat",
                grades={"a b": 4},
                frequency=["c", "a b"],
                bm25=["a b", "c"],
            )
        ]
        out = self.root / "trec"
        convert(data, out)
        self.assertEqual((out / "qrels").read_text(), "q0001 0 a%20b 4\n")
        self.assertIn("a%20b 1 2 bm25", (out / "bm25.run").read_text())

    def test_invalid_export(self):
        with self.assertRaises(ValueError):
            convert(
                [dict(query="x", grades={"b": 4}, frequency=["a"], bm25=["b"])],
                self.root / "test",
            )

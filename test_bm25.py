import unittest, math
from bm25 import Index


class Search(unittest.TestCase):
    def test_equal_length(self):
        index = Index({"a": "sea", "b": "map"})
        self.assertAlmostEqual(index.search("SEA")[0][1], math.log(2))

    def test_ties(self):
        i = Index({"z": "Café", "a": "café", "b": ""})
        self.assertEqual([x[0] for x in i.search("café")], ["a", "z"])
        self.assertEqual(i.search("café"), i.search("café CAFÉ"))

    def test_sum(self):
        k, total, parts = Index({"a": "one two", "b": "two"}).search("one two")[0]
        self.assertEqual(k, "a")
        self.assertEqual(total, sum(parts.values()))

    def test_empty(self):
        self.assertEqual(Index({}).search("foo"), [])

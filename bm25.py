from collections import Counter, defaultdict
from math import log1p, isfinite
import re


def words(text):
    return re.findall(r"[^\W_]+", text.casefold())


class Index:
    def __init__(self, documents, *, k1=1.2, b=0.75):
        if not isfinite(k1) or k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("invalid BM25 parameters")
        self.postings = defaultdict(list)
        self.length = {}
        for key, text in documents.items():
            if not isinstance(key, str):
                raise TypeError("IDs must be strings")
            counts = Counter(words(text))
            self.length[key] = sum(counts.values())
            for term, freq in counts.items():
                self.postings[term].append((key, freq))
        n = len(documents)
        avg = sum(self.length.values()) / max(1, n) or 1
        self.idf = {
            t: log1p((n - len(p) + 0.5) / (len(p) + 0.5))
            for t, p in self.postings.items()
        }
        self.norm = {
            key: k1 * (1 - b + b * length / avg) for key, length in self.length.items()
        }
        self.k1 = k1

    def search(self, query, limit=5):
        if type(limit) is not int or limit < 0:
            raise ValueError("invalid limit")
        parts = defaultdict(dict)
        for term in sorted(set(words(query))):
            for key, freq in self.postings.get(term, ()):
                parts[key][term] = (
                    self.idf[term] * freq * (self.k1 + 1) / (freq + self.norm[key])
                )
        rows = [
            (key, sum(explanation.values()), explanation)
            for key, explanation in parts.items()
        ]
        return sorted(rows, key=lambda r: (-r[1], r[0]))[:limit]

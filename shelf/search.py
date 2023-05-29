from collections import defaultdict
from dataclasses import dataclass
from heapq import nsmallest
from math import log1p

from .query import contains, excerpt, parse
from .store import open_index, tokens


@dataclass
class Hit:
    path: str
    title: str
    score: float
    parts: dict
    excerpt: str


def search(target, text, *, limit=10, require_all=False):
    if not 1 <= limit <= 100:
        raise ValueError("limit must be 1..100")
    query = parse(text)
    with open_index(target) as db:
        n, avg = db.execute("SELECT count(*),avg(length) FROM documents").fetchone()
        if not n:
            return []
        scores = defaultdict(dict)
        blocked = set()
        for term in query.excluded:
            blocked.update(
                row[0]
                for row in db.execute(
                    "SELECT document FROM postings WHERE term=?", (term,)
                )
            )
        for term in query.terms:
            df = db.execute(
                "SELECT count(*) FROM postings WHERE term=?", (term,)
            ).fetchone()[0]
            idf = log1p((n - df + 0.5) / (df + 0.5))
            for doc, h, b, length, path in db.execute(
                """SELECT id,heading,p.body,length,path
                FROM postings p JOIN documents d ON d.id=p.document WHERE term=?""",
                (term,),
            ):
                if doc in blocked or not path.startswith(query.prefix):
                    continue
                tf = 2 * h + b
                scores[(doc, path)][term] = (
                    idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * length / (avg or 1)))
                )

        def candidates():
            for (doc, path), parts in scores.items():
                if require_all and len(parts) != len(query.terms):
                    continue
                if query.phrases:
                    title, body = db.execute(
                        "SELECT title,body FROM documents WHERE id=?", (doc,)
                    ).fetchone()
                    a, b = tokens(title), tokens(body)
                    if any(
                        not (contains(a, p) or contains(b, p)) for p in query.phrases
                    ):
                        continue
                yield -sum(parts.values()), path, doc, parts

        hits = []
        for neg, path, doc, parts in nsmallest(limit, candidates()):
            title, body = db.execute(
                "SELECT title,body FROM documents WHERE id=?", (doc,)
            ).fetchone()
            hits.append(Hit(path, title, -neg, parts, excerpt(body, query.terms)))
        return hits

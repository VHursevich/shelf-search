"""Small relevance benchmarks, with per-query regressions visible."""

import json
from statistics import mean

from .search import search


def evaluate(index, cases, k=5):
    rows = []
    for number, line in enumerate(cases, 1):
        if not line.strip():
            continue
        case = json.loads(line)
        if (
            not isinstance(case, dict)
            or not isinstance(case.get("query"), str)
            or not isinstance(case.get("relevant"), list)
            or not case["relevant"]
            or not all(isinstance(s, str) for s in case["relevant"])
        ):
            raise ValueError(f"line {number}: expected query and relevant paths")
        targets = set(case["relevant"])
        paths = [hit.path for hit in search(index, case["query"], limit=k)]
        matches = [i for i, path in enumerate(paths, 1) if path in targets]
        rows.append(
            {
                "query": case["query"],
                "rank": matches[0] if matches else None,
                "recall": len(matches) / len(targets),
                "missing": sorted(targets - set(paths)),
            }
        )
    if not rows:
        raise ValueError("empty judgments")
    return {
        "k": k,
        "recall": mean(row["recall"] for row in rows),
        "mrr": mean(1 / r["rank"] if r["rank"] else 0 for r in rows),
        "cases": rows,
    }

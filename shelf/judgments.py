"""Convert browser grades to a matched pair of TREC runs and a judgment pool."""

from urllib.parse import quote
from pathlib import Path
import json


def convert(rows, directory):
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a nonempty array")
    files = {
        name: [] for name in ("queries.jsonl", "qrels", "bm25.run", "frequency.run")
    }
    for n, row in enumerate(rows, 1):
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("query"), str)
            or not isinstance(row.get("grades"), dict)
        ):
            raise ValueError(f"invalid judgment row {n}")
        q = f"q{n:04d}"
        sets = []
        for method in ("frequency", "bm25"):
            ids = row.get(method)
            if (
                not isinstance(ids, list)
                or not ids
                or not all(isinstance(s, str) and s for s in ids)
                or len(set(ids)) != len(ids)
            ):
                raise ValueError("expected unique document paths in both rankings")
            sets.append(set(ids))
            for i, path in enumerate(ids, 1):
                files[method + ".run"].append(
                    f"{q} Q0 {quote(path)} {i} {len(ids) - i + 1} {method}"
                )
        if sets[0] != sets[1] or not row["grades"]:
            raise ValueError(
                "rankings must cover the same pool with at least one grade"
            )
        for path, grade in row["grades"].items():
            if path not in sets[0] or type(grade) is not int or not 0 <= grade <= 4:
                raise ValueError("invalid grade or path")
            files["qrels"].append(f"{q} 0 {quote(path)} {grade}")
        files["queries.jsonl"].append(
            json.dumps(
                dict(id=q, query=row["query"], all=row.get("all"), b=row.get("b")),
                ensure_ascii=False,
            )
        )
    directory = Path(directory)
    directory.mkdir()
    for filename, lines in files.items():
        (directory / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return dict(queries=len(rows), graded=len(files["qrels"]))

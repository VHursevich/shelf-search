import argparse
import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

from .evaluate import evaluate
from .bundle import bundle
from .judgments import convert
from .search import search
from .store import open_index, rebuild


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="python3 -m shelf", description="Offline search for text notes"
    )
    p.add_argument("--db", type=Path, default=Path(".shelf.sqlite"))
    sub = p.add_subparsers(dest="task", required=True)
    build = sub.add_parser("index", help="synchronize one source folder")
    build.add_argument("folder", type=Path)
    find = sub.add_parser("find", help="rank matching documents")
    find.add_argument("query")
    find.add_argument("--all", action="store_true", help="require every positive term")
    find.add_argument("--explain", action="store_true")
    find.add_argument("--json", action="store_true")
    sub.add_parser("stats", help="show coverage and frequent terms")
    offline = sub.add_parser(
        "bundle", help="export all indexed text to a standalone HTML file"
    )
    offline.add_argument("target", type=Path)
    convert_cmd = sub.add_parser(
        "trec", help="convert graded browser results to two runs and qrels"
    )
    convert_cmd.add_argument("grades", type=Path)
    convert_cmd.add_argument("directory", type=Path)
    ev = sub.add_parser("evaluate")
    ev.add_argument("cases", type=Path)
    for cmd in (ev, find):
        cmd.add_argument("-k", type=int, default=5)
    args = p.parse_args(argv)
    try:
        if args.task == "index":
            result = asdict(rebuild(args.folder, args.db))
        elif args.task == "bundle":
            result = bundle(args.db, args.target)
        elif args.task == "trec":
            result = convert(
                json.loads(args.grades.read_text(encoding="utf-8")), args.directory
            )
        elif args.task == "stats":
            with open_index(args.db) as db:
                total, words = db.execute(
                    "SELECT count(*),coalesce(sum(length),0) FROM documents"
                ).fetchone()
                common = db.execute(
                    "SELECT term,count(*) n FROM postings GROUP BY term ORDER BY n DESC,term LIMIT 12"
                ).fetchall()
                result = {"documents": total, "words": words, "frequent": dict(common)}
        elif args.task == "evaluate":
            with args.cases.open(encoding="utf-8") as f:
                result = evaluate(args.db, f, args.k)
        else:
            hits = search(args.db, args.query, limit=args.k, require_all=args.all)
            if not args.json:
                for h in hits:
                    print(f"{h.score:.3f}  {h.path}  {h.title}\n       {h.excerpt}")
                    if args.explain:
                        print(
                            "       "
                            + "  ".join(
                                f"{term} +{v:.3f}" for term, v in h.parts.items()
                            )
                        )
                if not hits:
                    print("No matches.")
                return
            result = [asdict(h) for h in hits]
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, sqlite3.Error, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()

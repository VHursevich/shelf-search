"""Combine the reader and one checked index into an offline HTML file."""

from pathlib import Path
import json
from .store import open_index


def bundle(index, target, *, limit=2000):
    target = Path(target)
    if (
        target.suffix.lower() != ".html"
        or target.resolve() == Path(index).resolve()
        or target.is_symlink()
    ):
        raise ValueError("use a separate .html file")
    with open_index(index) as db:
        size, items = db.execute(
            "SELECT sum(length(CAST(body AS BLOB))+length(CAST(title AS BLOB))+length(CAST(path AS BLOB))),count(*) FROM documents"
        ).fetchone()
        if not items or items > limit or size > 8 * 1024 * 1024:
            raise ValueError("choose a smaller nonempty shelf (2000 notes, 8 MiB)")
        records = [
            dict(path=p, title=t, body=b)
            for p, t, b in db.execute(
                "SELECT path,title,body FROM documents ORDER BY path"
            )
        ]
    home = Path(__file__).parent.parent / "lab"

    def load(name):
        return (home / name).read_text(encoding="utf-8")

    page = load("index.html").replace(
        "/*SCRIPT*/", load("engine.js") + "\n" + load("reader.js")
    )
    payload = json.dumps(records, ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    with target.open("x", encoding="utf-8") as file:
        file.write(page.replace("{{records}}", payload))
    return dict(documents=len(records), utf8_bytes=size)

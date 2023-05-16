"""One index belongs to one source folder. Readers see a complete revision."""

import sqlite3
import unicodedata
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import bm25

VERSION = 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(root TEXT NOT NULL, version INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS documents(
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    length INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS postings(
    term TEXT NOT NULL,
    document INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    heading INTEGER NOT NULL,
    body INTEGER NOT NULL,
    PRIMARY KEY(term, document)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS by_document ON postings(document);
"""


def tokens(text):
    return bm25.words(unicodedata.normalize("NFC", text))


@dataclass
class Changes:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    removed: int = 0


@contextmanager
def open_index(path, *, writable=False):
    uri = Path(path).resolve().as_uri()
    db = sqlite3.connect(uri + ("?mode=rwc" if writable else "?mode=ro"), uri=True)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        tables = {
            r[0]
            for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if not tables and writable:
            db.executescript(SCHEMA)
        elif tables != {"meta", "documents", "postings"}:
            raise ValueError("not a Shelf Search index")
        db.execute("BEGIN IMMEDIATE" if writable else "BEGIN")
        meta = db.execute("SELECT root,version FROM meta").fetchall()
        if (
            len(meta) > 1
            or (not meta and not writable)
            or (meta and meta[0][1] != VERSION)
        ):
            raise ValueError("missing or unsupported index revision")
        yield db
        db.commit()
    finally:
        db.close()


def files(root):
    # Explicit recursion propagates unreadable directory errors. A failed walk
    # must never look like the user deleted a collection.
    for entry in sorted(root.iterdir()):
        if entry.name.startswith(".") or entry.is_symlink():
            continue
        if entry.is_dir():
            yield from files(entry)
        elif entry.is_file() and entry.suffix.lower() in {".md", ".txt", ".markdown"}:
            yield entry


def split_note(path, body):
    first, _, tail = body.lstrip().partition("\n")
    if first.startswith("# ") and first[2:].strip():
        return first[2:].strip(), tail
    return path.stem, body


def rebuild(folder, target):
    root = Path(folder).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("source must be a directory")
    if Path(target).suffix.lower() in {".md", ".txt", ".markdown"}:
        raise ValueError("use a database filename")
    result = Changes()
    with open_index(target, writable=True) as db:
        source = db.execute("SELECT root FROM meta").fetchone()
        if source and source[0] != str(root):
            raise ValueError("index belongs to another folder")
        if not source:
            db.execute("INSERT INTO meta VALUES (?,?)", (str(root), VERSION))
        previous = {p: i for i, p in db.execute("SELECT id,path FROM documents")}
        for path in files(root):
            key = path.relative_to(root).as_posix()
            try:
                raw = path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError as e:
                raise ValueError(f"{key} is not UTF-8") from e
            title, body = split_note(path, raw)
            old = previous.pop(key, None)
            if old is not None:
                if db.execute(
                    "SELECT title,body FROM documents WHERE id=?", (old,)
                ).fetchone() == (title, body):
                    result.unchanged += 1
                    continue
                db.execute("DELETE FROM documents WHERE id=?", (old,))
                result.updated += 1
            else:
                result.added += 1
            heading = Counter(tokens(title))
            content = Counter(tokens(body))
            doc = db.execute(
                "INSERT INTO documents(path,title,body,length) VALUES (?,?,?,?)",
                (key, title, body, sum(content.values()) + sum(heading.values())),
            ).lastrowid
            db.executemany(
                "INSERT INTO postings VALUES (?,?,?,?)",
                (
                    (term, doc, heading[term], content[term])
                    for term in heading.keys() | content.keys()
                ),
            )
        db.executemany(
            "DELETE FROM documents WHERE id=?", ((i,) for i in previous.values())
        )
        result.removed = len(previous)
    return result

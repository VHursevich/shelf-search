"""Compile a short search expression without interpolating user text into SQL."""

import re
from dataclasses import dataclass

from .store import tokens


@dataclass(frozen=True)
class Query:
    terms: tuple
    phrases: tuple
    excluded: tuple
    prefix: str


def parse(text):
    if len(text) > 512:
        raise ValueError("query exceeds 512 characters")
    terms = []
    phrases = []
    excluded = []
    prefix = ""
    for match in re.finditer(r'"([^"]*)"|([^\s"]+)|(")', text):
        quoted, word, unclosed = match.groups()
        if unclosed:
            raise ValueError("unclosed quote")
        if quoted is not None:
            phrase = tuple(tokens(quoted))
            if not phrase:
                raise ValueError("empty phrase")
            phrases.append(phrase)
            terms.extend(phrase)
        elif word.startswith("in:"):
            if prefix or not word[3:].strip("/"):
                raise ValueError("use one folder filter")
            prefix = word[3:].strip("/") + "/"
        elif word.startswith("-"):
            excluded.extend(tokens(word[1:]))
        else:
            terms.extend(tokens(word))
    if not terms:
        raise ValueError("enter at least one search term")
    return Query(
        tuple(dict.fromkeys(terms)), tuple(phrases), tuple(set(excluded)), prefix
    )


def contains(seq, phrase):
    n = len(phrase)
    return any(tuple(seq[i : i + n]) == phrase for i in range(len(seq) - n + 1))


def excerpt(body, terms, width=180):
    best = ""
    highest = -1
    wanted = set(terms)
    for line in body.splitlines():
        if not line.strip():
            continue
        count = len(set(tokens(line)) & wanted)
        if count > highest:
            highest = count
            best = line.strip()
    if len(best) <= width:
        return best
    pos = next(
        (
            m.start()
            for m in re.finditer(r"[^\W_]+", best)
            if m.group().casefold() in wanted
        ),
        0,
    )
    start = min(max(0, pos - width // 3), len(best) - width)
    return (
        ("…" if start else "")
        + best[start : start + width]
        + ("…" if start + width < len(best) else "")
    )

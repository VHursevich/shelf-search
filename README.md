# Shelf Search

An offline full-text index for a directory of Markdown and text notes. Queries run in a separate process from indexing. You can move between a terminal, a script and a relevance check without rebuilding the collection.

## Try it on four field notes

```sh
python3 -m shelf index examples/field-notes
python3 -m shelf find 'temperature in:forest' --explain
python3 -m shelf find '"low tide" -pier' --json
python3 -m shelf stats
```

The first query returns one hit.

```text
1.078  forest/stream.md  Stream temperature
       Record the temperature hourly under the fallen branch.
       temperature +1.078
```

For a personal folder, choose a separate index file. It holds a readable copy of your notes. Keep it outside shared directories.

```sh
python3 -m shelf --db notes.sqlite index ~/notes
python3 -m shelf --db notes.sqlite find 'rain gauge' --all -k 8
```

Run the index command again after a change. It rereads files and updates only the changed postings. Renames appear as a removal and an addition. A bad UTF-8 file cancels the transaction. Hidden files, hidden directories and symlinks are skipped.

### Search behavior

| Input | Effect |
| --- | --- |
| `rain gauge` | Match either word. Add `--all` for both. |
| `"rain gauge"` | Require consecutive tokens in the title or body. |
| `rain -forest` | Reject notes containing forest. |
| `in:marine tide` | Restrict paths to the marine folder and its descendants. |

The tokenizer normalizes Unicode to NFC and folds case. Punctuation separates words. A level-one heading becomes the title, otherwise the filename stem supplies it. Title occurrences count twice toward BM25 term frequency. Length normalization uses the original word count. Equal scores sort by relative path.

## Measure a ranking change

```sh
python3 -m shelf evaluate examples/relevance.jsonl -k 2
python3 -m shelf evaluate examples/relevance.jsonl -k 3
python3 -m unittest -v
```

At depth two every query gets a relevant first result, yet mean recall is 0.917. The last query has three relevant documents. Inspect the missing paths before changing the scoring formula. The example is a regression fixture with four judgments.

The original in-memory [Index](bm25.py) remains available for scripts. The persistent version uses SQLite posting lists and verifies phrases against candidate text. Very common terms can still produce large candidate sets. There is no stemming or fuzzy matching.

Requires Python 3.10+ with SQLite. No package installation or server is needed.

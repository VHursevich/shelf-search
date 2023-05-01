# Why did this page rank first?

```sh
python3 example.py
```

The example searches a handful of invented field-guide titles. Each result includes the contribution of every matching query word. Try repeating a word in the query, then in a title. The index counts repeated query terms once while repeated document terms have diminishing returns.

To search your own collection, create an `Index` from a dictionary of string IDs and text. Call `search(query, limit=5)` to get (ID, score, explanation) tuples.

The index uses Unicode case folding and word boundaries. It stores term counts in posting lists and applies a positive log-IDF variant. No stemming or phrase search is performed. Document length counts tokens, including repetitions.

`python3 -m unittest -v` checks the score formula, term attribution and tie order.

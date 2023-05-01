from bm25 import Index

titles = {
    "a": "Coastal birds in winter",
    "b": "Winter on the coast",
    "c": "Birds of the uplands",
    "d": "Coastal plants",
    "e": "Coastal birds",
}
for key, score, parts in Index(titles).search("coastal birds"):
    print(f"{score:.3f}  {titles[key]}")
    for term, value in parts.items():
        print(f"       {term}  +{value:.3f}")

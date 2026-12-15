"""Measure the detector against hand-labelled duplicates.

    python eval/evaluate.py                    # score both sample sets
    python eval/evaluate.py --tune             # search for weights on samples/shop only
    python eval/evaluate.py --embedder minilm  # same, with sentence embeddings
"""
import argparse
import json
from dataclasses import replace
from itertools import combinations
from pathlib import Path

from duplicate_detective.detector import TUNED, Detector, Settings
from duplicate_detective.embedders import EMBEDDERS, make_embedder
from duplicate_detective.extractors import scan_workspace

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def load(name):
    endpoints = scan_workspace(SAMPLES / name)
    ids = {e.id for e in endpoints}
    truth = set()
    for group in json.loads((SAMPLES / name / "labels.json").read_text()):
        missing = set(group) - ids
        if missing:
            raise SystemExit(f"{name}/labels.json names endpoints that were not found: {missing}")
        truth |= {frozenset(pair) for pair in combinations(group, 2)}
    return endpoints, truth


def predicted(detector):
    ids = [e.id for e in detector.endpoints]
    return {frozenset((ids[p.a], ids[p.b])) for g in detector.groups() for p in g["pairs"]}


def scores(found, truth):
    hits = len(found & truth)
    precision = hits / len(found) if found else 0.0
    recall = hits / len(truth)
    f1 = 2 * precision * recall / (precision + recall) if hits else 0.0
    return precision, recall, f1


def grid():
    for semantic in range(0, 11):
        for path in range(0, 11 - semantic):
            for threshold in range(20, 85, 5):
                yield {"semantic": semantic / 10, "path": path / 10,
                       "fields": (10 - semantic - path) / 10, "threshold": threshold / 100}


def tune(embedder_name, allow=lambda option: True):
    """Best F1 on shop. Ties are averaged so we land mid-plateau, not on its edge."""
    endpoints, truth = load("shop")
    detector = Detector(endpoints, make_embedder(embedder_name))
    results = []
    for option in filter(allow, grid()):
        detector.settings = replace(Settings(), **option)
        results.append((scores(predicted(detector), truth)[2], option))
    best = max(f1 for f1, _ in results)
    tied = [option for f1, option in results if f1 == best]
    centre = {k: sum(o[k] for o in tied) / len(tied) for k in tied[0]}
    chosen = min(tied, key=lambda o: sum((o[k] - centre[k]) ** 2 for k in o))
    return best, chosen, len(tied)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--embedder", choices=EMBEDDERS, default="tfidf")
    parser.add_argument("--tune", action="store_true")
    args = parser.parse_args()

    variants = {"all signals": lambda o: min(o["semantic"], o["path"], o["fields"]) > 0,
                "text only": lambda o: o["semantic"] == 1,
                "path only": lambda o: o["path"] == 1,
                "fields only": lambda o: o["fields"] == 1}
    if args.tune:
        for name, allow in variants.items():
            best, option, ties = tune(args.embedder, allow)
            print(f"{name:12} F1 on shop {best:.2f}  {option}  ({ties} settings tied)")
        return

    sets = [d.name for d in sorted(SAMPLES.iterdir()) if (d / "labels.json").exists()]
    print(f"{'variant':14}{'set':9}{'precision':>10}{'recall':>8}{'F1':>7}")
    for name, allow in variants.items():
        # The baselines get the same treatment as the real thing: tuned on shop only.
        settings = TUNED[args.embedder] if name == "all signals" else replace(Settings(), **tune(args.embedder, allow)[1])
        for sample in sets:
            endpoints, truth = load(sample)
            detector = Detector(endpoints, make_embedder(args.embedder), settings)
            p, r, f = scores(predicted(detector), truth)
            print(f"{name:14}{sample:9}{p:10.2f}{r:8.2f}{f:7.2f}")
        if name == "all signals":
            misses = [(s, truth - found, found - truth) for s in sets
                      for endpoints, truth in [load(s)]
                      for found in [predicted(Detector(endpoints, make_embedder(args.embedder), settings))]]
    for sample, missed, wrong in misses:
        print(f"\n{sample}")
        for label, pairs in (("missed", missed), ("wrong", wrong)):
            for pair in sorted(map(sorted, pairs)):
                print(f"  {label}: {'  <->  '.join(pair)}")


if __name__ == "__main__":
    main()

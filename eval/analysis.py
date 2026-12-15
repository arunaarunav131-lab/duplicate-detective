"""Extra measurements used in the technical report (paper/report.pdf).

    python eval/analysis.py                    # TF-IDF
    python eval/analysis.py --embedder minilm  # MiniLM

1. Average precision: rank every cross-repository pair by score. No threshold is
   involved, so this measures the scoring itself.
2. Best F1 at any threshold. This looks at the answers, so it is a diagnostic
   (how much did the choice of threshold cost?), never a result to claim.
3. Ablations: the shipped settings with one part switched off, nothing re-tuned.
   "no grouping" keeps every candidate pair above the threshold.
"""
import argparse
from dataclasses import replace
from itertools import combinations
from statistics import median
from unittest.mock import patch

from evaluate import load, predicted, scores, tune

from duplicate_detective import text
from duplicate_detective.detector import TUNED, Detector, Settings
from duplicate_detective.embedders import EMBEDDERS, make_embedder


def average_precision(detector, truth):
    ends = detector.endpoints
    ranked = sorted((detector.compare(a, b) for a, b in combinations(range(len(ends)), 2)
                     if ends[a].repo != ends[b].repo), key=lambda p: -p.score)
    hits, total = 0, 0.0
    for rank, pair in enumerate(ranked, 1):
        if frozenset((ends[pair.a].id, ends[pair.b].id)) in truth:
            hits += 1
            total += hits / rank
    return total / len(truth)


def ungrouped(detector):
    ids = [e.id for e in detector.endpoints]
    return {frozenset((ids[p.a], ids[p.b])) for p in detector.candidate_pairs()
            if p.score >= detector.settings.threshold}


def best_f1(detector, truth):
    original, best = detector.settings, (0.0, 0.0)
    for step in range(5, 100):
        detector.settings = replace(original, threshold=step / 100)
        best = max(best, (scores(predicted(detector), truth)[2], step / 100))
    detector.settings = original
    return best


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--embedder", choices=EMBEDDERS, default="tfidf")
    name = parser.parse_args().embedder
    shipped = TUNED[name]
    variants = {
        "all signals": shipped,
        "text only": replace(Settings(), **tune(name, lambda o: o["semantic"] == 1)[1]),
        "path only": replace(Settings(), **tune(name, lambda o: o["path"] == 1)[1]),
        "fields only": replace(Settings(), **tune(name, lambda o: o["fields"] == 1)[1]),
    }
    print(f"{'variant':14}{'set':8}{'threshold':>10}{'F1':>6}{'AP':>6}{'best F1':>9}{'at':>6}")
    for label, settings in variants.items():
        for sample in ("shop", "travel"):
            endpoints, truth = load(sample)
            detector = Detector(endpoints, make_embedder(name), settings)
            best, at = best_f1(detector, truth)
            print(f"{label:14}{sample:8}{settings.threshold:10.2f}{scores(predicted(detector), truth)[2]:6.2f}"
                  f"{average_precision(detector, truth):6.2f}{best:9.2f}{at:6.2f}")

    print("\ntext similarity only: median of true duplicates, highest non-duplicate")
    for sample in ("shop", "travel"):
        endpoints, truth = load(sample)
        detector = Detector(endpoints, make_embedder(name), replace(Settings(), semantic=1, path=0, fields=0))
        values = {True: [], False: []}
        for a, b in combinations(range(len(endpoints)), 2):
            if endpoints[a].repo != endpoints[b].repo:
                values[frozenset((endpoints[a].id, endpoints[b].id)) in truth].append(detector.compare(a, b).score)
        print(f"{sample:8}{median(values[True]):6.2f}{max(values[False]):6.2f}")

    print(f"\n{'ablation':20}{'set':8}{'precision':>10}{'recall':>8}{'F1':>6}{'AP':>6}")
    for label, settings, synonyms, find in (
        ("shipped", shipped, text.SYNONYMS, predicted),
        ("no path signal", replace(shipped, path=0), text.SYNONYMS, predicted),
        ("no fields signal", replace(shipped, fields=0), text.SYNONYMS, predicted),
        ("no synonym list", shipped, {}, predicted),
        ("no intent penalty", replace(shipped, intent_penalty=1.0), text.SYNONYMS, predicted),
        ("no grouping", shipped, text.SYNONYMS, ungrouped),
    ):
        with patch.object(text, "SYNONYMS", synonyms):
            for sample in ("shop", "travel"):
                endpoints, truth = load(sample)
                detector = Detector(endpoints, make_embedder(name), settings)
                p, r, f = scores(find(detector), truth)
                print(f"{label:20}{sample:8}{p:10.2f}{r:8.2f}{f:6.2f}{average_precision(detector, truth):6.2f}")


if __name__ == "__main__":
    main()

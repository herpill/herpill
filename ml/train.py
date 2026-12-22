"""Choose k and the threshold on the validation part, then measure once on the test part.

Run from the project folder:  python -m ml.train
"""
import csv
import difflib
import json
from pathlib import Path

from herpill.knn import UNKNOWN, KNNClassifier, normalise

ROOT = Path(__file__).resolve().parent.parent
K_VALUES = [1, 3, 5, 7, 9, 11]
THRESHOLDS = [0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7]


def load(split: str) -> list[tuple[str, str]]:
    with (ROOT / "data" / "drug_names.csv").open(encoding="utf-8") as file:
        return [(row["text"], row["label"]) for row in csv.DictReader(file) if row["split"] == split]


def score(predict, rows) -> dict:
    """known: right medicine found. rejected: other medicines answered 'unknown'.
    wrong: a WRONG medicine was suggested, the most dangerous mistake."""
    known = known_ok = other = other_ok = wrong = 0
    for text, label in rows:
        answer = predict(text)
        if label == UNKNOWN:
            other += 1
            other_ok += answer == UNKNOWN
        else:
            known += 1
            known_ok += answer == label
        wrong += answer not in (UNKNOWN, label)
    return {"known": known_ok / known, "rejected": other_ok / other,
            "balanced": (known_ok / known + other_ok / other) / 2,
            "accuracy": (known_ok + other_ok) / (known + other),
            "wrong": wrong / len(rows), "nKnown": known, "nOther": other}


def main():
    train, validation, test = load("train"), load("validation"), load("test")
    names, labels = [t for t, _ in train], [l for _, l in train]

    best, table = None, []
    for k in K_VALUES:
        for threshold in THRESHOLDS:
            model = KNNClassifier(k, threshold).fit(names, labels)
            result = score(lambda text: model.predict(text)[0], validation)
            table.append({"k": k, "threshold": threshold, **result})
            if best is None or result["balanced"] > best["balanced"]:
                best = table[-1]

    model = KNNClassifier(best["k"], best["threshold"]).fit(names, labels)
    exact = {normalise(t): l for t, l in train}

    def fuzzy(text):                       # Python's built-in fuzzy search, for comparison
        hit = difflib.get_close_matches(text, list(exact), n=1, cutoff=0.6)
        return exact[hit[0]] if hit else UNKNOWN

    correct = {}
    with (ROOT / "data" / "drug_names.csv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if row["kind"] == "correct":
                correct[row["text"]] = row["label"]

    report = {
        "rows": {"train": len(train), "validation": len(validation), "test": len(test)},
        "k": best["k"], "threshold": best["threshold"],
        "validation": table,
        "test": {
            "KNN": score(lambda t: model.predict(t)[0], test),
            "Exact search": score(lambda t: correct.get(t, UNKNOWN), test),
            "difflib": score(fuzzy, test),
        },
        "mistakes": [{"text": t, "expected": l, "answer": model.predict(t)[0]}
                     for t, l in test if model.predict(t)[0] != l],
    }
    (ROOT / "data" / "model.json").write_text(json.dumps(
        {"k": best["k"], "threshold": best["threshold"]}, indent=2) + "\n")
    (ROOT / "data" / "model_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"rows: {report['rows']}   chosen k={best['k']} threshold={best['threshold']}")
    for name, result in report["test"].items():
        print(f"{name:13} known {result['known']:.1%}  rejected {result['rejected']:.1%}  "
              f"wrong medicine {result['wrong']:.1%}  accuracy {result['accuracy']:.1%}")
    print("mistakes:", report["mistakes"])


if __name__ == "__main__":
    main()

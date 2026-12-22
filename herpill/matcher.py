"""Connect a name (typed, or read from a photo) to a record in the database."""
import csv
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

from .drugs import BY_ID, CONTRACEPTIVE_ID, DRUGS
from .knn import UNKNOWN, KNNClassifier, normalise

DATA = Path(__file__).resolve().parent.parent / "data"

EXACT = {}
for _drug in DRUGS:
    for _name in (_drug.name, _drug.activeIngredient) + _drug.aliases:
        EXACT[normalise(_name)] = _drug.id


@lru_cache(maxsize=1)
def load_model() -> tuple[KNNClassifier, frozenset]:
    """Teach the model once; also return names of medicines we know are NOT ours."""
    names, labels = [], []
    with (DATA / "drug_names.csv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if row["split"] == "train":
                names.append(row["text"])
                labels.append(row["label"])
    settings = json.loads((DATA / "model.json").read_text())
    model = KNNClassifier(settings["k"], settings["threshold"]).fit(names, labels)
    others = frozenset(n for n, label in zip(names, labels) if label == UNKNOWN)
    return model, others


def result(drug_id: Optional[str], how: str, confidence: float) -> dict:
    return {"drugId": drug_id, "name": BY_ID[drug_id].name if drug_id else None,
            "how": how, "confidence": confidence}


NO_MATCH = result(None, "none", 0.0)


def match_name(text: str) -> dict:
    """Exact name first, then KNN for names with mistakes."""
    clean = normalise(text or "")
    if clean in EXACT:
        return result(EXACT[clean], "exact", 1.0)
    label, confidence = load_model()[0].predict(clean)
    if label == UNKNOWN:
        return NO_MATCH
    return result(label, "knn", confidence)


def match_product(product: str, ingredient: str) -> dict:
    """Match what the vision model has read. The active ingredient matters more than the brand."""
    parts = [p for p in re.split(r"\s*(?:\+|/|,|;|&|\band\b)\s*", ingredient or "", flags=re.I) if p.strip()]
    if len(parts) > 1:
        # Several ingredients = another medicine (amoxicillin + clavulanic acid is not amoxicillin).
        # The one combination in our database is the contraceptive.
        for part in parts:
            if match_name(part)["drugId"] == CONTRACEPTIVE_ID:
                return result(CONTRACEPTIVE_ID, "exact", 1.0)
        return NO_MATCH
    if parts:
        found = match_name(parts[0])
        if found["drugId"]:
            return found
        # The ingredient is readable but not ours: trust the brand only if it is an exact alias.
        by_name = match_name(product)
        return by_name if by_name["how"] == "exact" else NO_MATCH
    return match_name(product)


def match_text(text: str) -> dict:
    """Look for a known medicine inside all the words on a package (OCR output)."""
    words = [w for w in re.findall(r"[^\W_]+(?:'[^\W_]+)?", text) if len(normalise(w)) >= 4][:80]
    candidates = [f"{a} {b}" for a, b in zip(words, words[1:])] + words
    others = load_model()[1]
    best, has_other = NO_MATCH, False
    for candidate in candidates:
        if normalise(candidate) in others:
            has_other = True
            continue
        found = match_name(candidate)
        if found["drugId"] and found["confidence"] > best["confidence"]:
            best = found
    if has_other and best["drugId"] != CONTRACEPTIVE_ID:
        return NO_MATCH       # another medicine is named on the package
    return best

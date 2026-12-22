"""K nearest neighbours, written by hand so that every step can be explained.

Task: a name read from a package often has mistakes ("Amoxicilin", "Zolofl").
We compare it with names whose medicine is already known, take the k most
similar ones, and let them vote.
"""
import re
from collections import defaultdict

UNKNOWN = "unknown"


def normalise(text: str) -> str:
    """'  Zoloft® 50 mg ' -> 'zoloft'"""
    text = text.lower().replace("ё", "е").replace("’", "'")
    text = re.sub(r"\b\d+([.,]\d+)?\s*(mg|mcg|g|ml|мг|мкг|г|мл)?\b", " ", text)
    text = re.sub(r"[^a-zа-я0-9 ]", "", text)
    return " ".join(text.split())


def features(text: str) -> frozenset:
    """Split a name into pieces of 2 and 3 letters. '^' and '$' mark the edges."""
    marked = "^" + normalise(text) + "$"
    pieces = set()
    for size in (2, 3):
        for start in range(len(marked) - size + 1):
            pieces.add(marked[start:start + size])
    return frozenset(pieces)


def distance(a: frozenset, b: frozenset) -> float:
    """Dice distance: 0 means the same pieces, 1 means nothing in common."""
    if not a or not b:
        return 1.0
    return 1 - 2 * len(a & b) / (len(a) + len(b))


class KNNClassifier:
    def __init__(self, k: int = 3, threshold: float = 0.5):
        self.k = k
        self.threshold = threshold   # farther than this = "not in our database"
        self.examples: list[tuple[frozenset, str]] = []

    def fit(self, names: list[str], labels: list[str]) -> "KNNClassifier":
        """KNN does not compute weights: training means remembering the examples."""
        self.examples = [(features(n), label) for n, label in zip(names, labels)]
        return self

    def neighbours(self, name: str) -> list[tuple[float, str]]:
        target = features(name)
        measured = [(distance(target, piece), label) for piece, label in self.examples]
        measured.sort()
        return measured[:self.k]

    def predict(self, name: str) -> tuple[str, float]:
        """Return (label, confidence from 0 to 1)."""
        if len(normalise(name)) < 3:
            return UNKNOWN, 0.0
        nearest = self.neighbours(name)
        if not nearest or nearest[0][0] > self.threshold:
            return UNKNOWN, 0.0
        votes: dict[str, float] = defaultdict(float)
        for dist, label in nearest:
            votes[label] += 1 / (dist + 0.05)   # a closer neighbour has a stronger vote
        winner = max(votes, key=votes.get)
        if winner == UNKNOWN:
            return UNKNOWN, 0.0
        share = votes[winner] / sum(votes.values())
        return winner, round(share * (1 - nearest[0][0]), 2)

"""Build data/drug_names.csv: correct names plus versions with artificial mistakes.

The data is SYNTHETIC. Real photos of packages should replace part of it later.
Run from the project folder:  python -m ml.make_dataset
"""
import csv
import random
from pathlib import Path

from herpill.drugs import DRUGS
from herpill.knn import UNKNOWN, normalise

OUT = Path(__file__).resolve().parent.parent / "data" / "drug_names.csv"
VARIANTS_PER_NAME = 9
LOOKALIKES = {"o": "0", "l": "1", "i": "l", "m": "rn", "e": "c", "a": "o", "u": "v", "t": "f",
              "и": "н", "о": "0", "л": "п", "з": "э"}

# Other medicines. The model must answer "unknown" for them. Many are chosen
# because they LOOK like ours (rifaximin / rifampin, zopiclone / zolpidem).
OTHER = ["rifaximin", "rifabutin", "rifapentine", "ampicillin", "amoxiclav", "clavulanate", "clavulanic acid",
         "augmentin", "amlodipine", "amitriptyline", "sertaconazole", "sertindole", "zopiclone", "zolmitriptan",
         "zaleplon", "zoledronic acid", "ibuprofen", "paracetamol", "metformin", "omeprazole", "loratadine",
         "cetirizine", "azithromycin", "ciprofloxacin", "doxycycline", "fluoxetine", "paroxetine", "citalopram",
         "escitalopram", "venlafaxine", "diazepam", "melatonin", "aspirin", "levothyroxine", "progesterone",
         "levonorgestrel", "estradiol", "desogestrel", "prednisolone", "furosemide", "ibuklin", "nurofen",
         "no-spa", "drotaverine", "mezim", "enalapril", "bisoprolol", "atorvastatin", "warfarin", "insulin",
         "ибупрофен", "парацетамол", "азитромицин", "амоксиклав", "ампициллин", "рифабутин", "флуоксетин",
         "пароксетин", "зопиклон", "омепразол", "мелатонин", "валериана", "цетрин", "нурофен", "ношпа",
         "дюфастон", "утрожестан", "постинор", "магний", "фолиевая кислота"]


def spoil(word: str, rng: random.Random) -> str:
    """Make one mistake of a random type."""
    pos = rng.randrange(len(word))
    kind = rng.choice(["drop", "double", "swap", "lookalike", "lookalike"])
    if kind == "drop":
        return word[:pos] + word[pos + 1:]
    elif kind == "double":
        return word[:pos] + word[pos] + word[pos:]
    elif kind == "swap" and pos + 1 < len(word):
        return word[:pos] + word[pos + 1] + word[pos] + word[pos + 2:]
    else:
        return word[:pos] + LOOKALIKES.get(word[pos], word[pos]) + word[pos + 1:]


def variants(name: str, count: int, rng: random.Random) -> list[str]:
    """Different misspellings of one name, each with 1-3 mistakes."""
    clean = normalise(name)
    found: list[str] = []
    attempts = 0
    # while, not for: we do not know how many attempts give enough DIFFERENT results
    while len(found) < count and attempts < 500:
        attempts += 1
        word = clean
        for _ in range(rng.randint(1, 3)):
            if len(word) > 3:
                word = spoil(word, rng)
        if word != clean and word not in found:
            found.append(word)
    return found


def build() -> list[dict]:
    rng = random.Random(42)
    rows, seen = [], set()

    def add(text, label, split, kind):
        if text not in seen:                 # a string never appears in two parts
            seen.add(text)
            rows.append({"text": text, "label": label, "split": split, "kind": kind})

    known = []
    for drug in DRUGS:
        for name in dict.fromkeys((drug.name, drug.activeIngredient) + drug.aliases):
            known.append((name, drug.id))
    # Correct names first: they always belong to the training part.
    for name, label in known:
        add(normalise(name), label, "train", "correct")
    for name, label in known:
        for text in variants(name, VARIANTS_PER_NAME, rng):
            split = rng.choices(["train", "validation", "test"], [60, 20, 20])[0]
            add(text, label, split, "misspelled")

    # Other medicines are split by NAME: the test ones are completely new to the model.
    others = OTHER[:]
    rng.shuffle(others)
    for i, name in enumerate(others):
        split = "train" if i < len(others) * 0.5 else "validation" if i < len(others) * 0.75 else "test"
        add(normalise(name), UNKNOWN, split, "other drug")
        for text in variants(name, 2, rng):
            add(text, UNKNOWN, split, "other drug")
    return rows


if __name__ == "__main__":
    data = build()
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["text", "label", "split", "kind"])
        writer.writeheader()
        writer.writerows(data)
    print(f"{len(data)} rows saved to {OUT.name}")

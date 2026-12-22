"""Interaction rules. Risk levels come from here and never from an AI model."""
from .drugs import BY_ID, CONTRACEPTIVE_ID, FDA_2013, Drug

# The higher the number, the more attention a flag needs.
# "no-data" stands above "none": not knowing is not the same as being safe.
PRIORITY = {"none": 0, "no-data": 1, "discuss": 2, "important": 3}

LEVEL_LABELS = {
    "none": "No significant interaction found",
    "no-data": "No data",
    "discuss": "Discuss with your doctor",
    "important": "Important",
}

# Pairs without a contraceptive. frozenset makes (a, b) equal to (b, a).
PAIR_RULES = {
    frozenset({"st-johns-wort", "sertraline"}): (
        "important", "Taken together, these may cause serotonin-related effects.", None),
}

# Flags about one medicine, whatever else is on the list.
SINGLE_RULES = {
    "zolpidem": ("discuss",
                 "The FDA recommended lower starting doses for women because women clear it more slowly.",
                 FDA_2013),
}

NO_PAIR_DATA = ("This pair is not in our verified database, so we cannot say whether it interacts. "
                "Ask your doctor or pharmacist.")


def clean_ids(raw) -> list[str]:
    """Keep known ids only, without repeats, in the original order."""
    result: list[str] = []
    if not isinstance(raw, list):
        return result
    for item in raw:
        if isinstance(item, str) and item in BY_ID and item not in result:
            result.append(item)
    return result


def make_flag(level, drugs: list[Drug], text, source) -> dict:
    return {
        "level": level,
        "label": LEVEL_LABELS[level],
        "drugs": [d.id for d in drugs],
        "title": " + ".join(d.name for d in drugs),
        "text": text,
        "source": {"name": source.name, "url": source.url} if source else None,
    }


def check_pair(first: Drug, second: Drug) -> dict:
    """Find the rule for two medicines."""
    pair = [first, second]
    if CONTRACEPTIVE_ID in (first.id, second.id):
        other = second if first.id == CONTRACEPTIVE_ID else first
        rule = other.contraceptiveInteraction
        if rule.level != "no-data":
            return make_flag(rule.level, pair, rule.text, rule.source)
    elif frozenset({first.id, second.id}) in PAIR_RULES:
        level, text, source = PAIR_RULES[frozenset({first.id, second.id})]
        return make_flag(level, pair, text, source)
    return make_flag("no-data", pair, NO_PAIR_DATA, None)


def check_combination(ids: list[str]) -> dict:
    """Check every medicine and every pair; the most serious flags come first."""
    drugs = [BY_ID[i] for i in clean_ids(ids)]
    flags = []
    for i in range(len(drugs)):
        if drugs[i].id in SINGLE_RULES:
            level, text, source = SINGLE_RULES[drugs[i].id]
            flags.append(make_flag(level, [drugs[i]], text, source))
        for j in range(i + 1, len(drugs)):   # j > i, so each pair is checked once
            flags.append(check_pair(drugs[i], drugs[j]))
    flags.sort(key=lambda flag: PRIORITY[flag["level"]], reverse=True)

    gaps = [{"drug": d.id, "name": d.name} for d in drugs if "forWomen" in d.noDataFlags]
    overall = flags[0]["level"] if flags else None
    return {"overall": overall, "overallLabel": LEVEL_LABELS.get(overall, ""), "flags": flags, "gaps": gaps}

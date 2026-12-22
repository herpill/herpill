"""Signal: check-ins, her personal pattern, and the demo community view."""
from datetime import date

from .drugs import BY_ID
from .rules import clean_ids

CHECKIN_DAYS = (3, 7)
MIN_REPORTS = 30

SCALES = {
    "sleep": ("Sleep", ["very poor", "poor", "okay", "good", "very good"]),
    "headaches": ("Headaches", ["none", "mild", "moderate", "strong", "very strong"]),
    "mood": ("Mood", ["very low", "low", "okay", "good", "very good"]),
}


def clean_checkins(raw) -> list[dict]:
    """Drop everything that is not a valid answer: the browser can send anything."""
    result = []
    if not isinstance(raw, list):
        return result
    for item in raw[:60]:
        if not isinstance(item, dict) or item.get("day") not in CHECKIN_DAYS:
            continue
        try:
            started = date.fromisoformat(str(item.get("started")))
        except ValueError:
            continue
        entry = {"started": started.isoformat(), "day": item["day"]}
        valid = True
        for key in SCALES:
            value = item.get(key)
            if type(value) is not int or not 0 <= value <= 4:
                valid = False
                break
            entry[key] = value
        if valid and isinstance(item.get("cycle"), bool):
            entry["cycle"] = item["cycle"]
            result.append(entry)
    result.sort(key=lambda entry: (entry["started"], entry["day"]))
    return result


def describe_pattern(raw_checkins, meds) -> dict:
    """Describe only what she reported, without causes."""
    checkins = clean_checkins(raw_checkins)
    if not checkins:
        return {"summary": "No check-ins yet.", "enough": False}

    groups: dict[str, dict[int, dict]] = {}
    for entry in checkins:
        groups.setdefault(entry["started"], {})[entry["day"]] = entry

    names_by_date: dict[str, list[str]] = {}
    for med in meds if isinstance(meds, list) else []:
        if isinstance(med, dict) and med.get("id") in BY_ID:
            names_by_date.setdefault(str(med.get("started")), []).append(BY_ID[med["id"]].name)

    sentences = []
    for started, by_day in groups.items():
        names = ", ".join(names_by_date.get(started, [])) or "a medication no longer on your list"
        parts = []
        if 3 in by_day and 7 in by_day:
            before, after = by_day[3], by_day[7]
            for key, (title, words) in SCALES.items():
                if after[key] > before[key]:
                    change = "higher"
                elif after[key] < before[key]:
                    change = "lower"
                else:
                    change = "the same"
                parts.append(f"{title} rated {change} on day 7 than on day 3 ({words[before[key]]}, then {words[after[key]]})"
                             if change != "the same" else
                             f"{title} rated the same on day 3 and day 7 ({words[before[key]]})")
        else:
            day, only = next(iter(by_day.items()))
            for key, (title, words) in SCALES.items():
                parts.append(f"{title} on day {day}: {words[only[key]]}")
        days = [str(day) for day, entry in by_day.items() if entry["cycle"]]
        parts.append("Cycle changes reported on day " + " and day ".join(days) if days
                     else "No cycle changes reported")
        shown = date.fromisoformat(started).strftime("%d %b %Y")
        sentences.append(f"Added {shown}: {names}. " + ". ".join(parts) + ".")
    return {"summary": " ".join(sentences), "enough": True}


# INVENTED numbers for the demo. They are not observations of real people.
DEMO_GROUPS = [
    {"drugs": {"coc", "sertraline"}, "reports": 47, "sleep": 38, "headaches": 21, "cycle": 17},
    {"drugs": {"coc", "amoxicillin"}, "reports": 34, "sleep": 12, "headaches": 15, "cycle": 9},
    {"drugs": {"coc", "zolpidem"}, "reports": 12, "sleep": 0, "headaches": 0, "cycle": 0},
]


def community(raw_ids) -> dict:
    """Pick the demo group for her list and hide it if it has too few reports."""
    ids = set(clean_ids(raw_ids))
    best = None
    for group in DEMO_GROUPS:
        if group["drugs"] <= ids and (best is None or group["reports"] > best["reports"]):
            best = group
    answer = {"demo": True, "minReports": MIN_REPORTS, "shown": False, "title": "", "rows": []}
    if best is None:
        return answer
    answer["title"] = " + ".join(d.name for d in BY_ID.values() if d.id in best["drugs"])
    if best["reports"] >= MIN_REPORTS:
        answer.update(shown=True, reports=best["reports"], rows=[
            {"label": "Rated sleep lower by day 7", "percent": best["sleep"]},
            {"label": "Reported more headaches", "percent": best["headaches"]},
            {"label": "Noticed cycle changes", "percent": best["cycle"]}])
    return answer

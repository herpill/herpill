import io

import pytest
from PIL import Image, ImageDraw, ImageFont

from herpill import ai, create_app, functions, ocr
from herpill.drugs import BY_ID, DRUGS
from herpill.knn import KNNClassifier
from herpill.matcher import match_name, match_product, match_text
from herpill.rules import check_combination
from herpill.signals import community, describe_pattern


@pytest.fixture(autouse=True)
def no_key(monkeypatch):
    monkeypatch.delenv("AI_API_KEY", raising=False)
    monkeypatch.delenv("LOVABLE_API_KEY", raising=False)


@pytest.fixture
def client():
    app = create_app()
    app.testing = True
    return app.test_client()


def fake_ai(monkeypatch, answer):
    monkeypatch.setenv("AI_API_KEY", "test")

    def reply(*args, **kwargs):
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(ai, "ask_json", reply)


def photo(text):
    image = Image.new("RGB", (900, 400), "white")
    ImageDraw.Draw(image).multiline_text((60, 100), text, fill="black", font=ImageFont.load_default(70))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    buffer.seek(0)
    return buffer


# --- rules ---
@pytest.mark.parametrize("ids, level", [
    (["coc", "amoxicillin"], "none"), (["coc", "sertraline"], "none"),
    (["coc", "rifampin"], "important"), (["st-johns-wort", "coc"], "important"),
    (["sertraline", "st-johns-wort"], "important"), (["zolpidem"], "discuss"),
    (["amoxicillin", "sertraline"], "no-data"), (["coc", "zolpidem"], "discuss"),
])
def test_levels(ids, level):
    assert check_combination(ids)["overall"] == level


def test_every_pair_is_checked_and_sorted():
    flags = check_combination([d.id for d in DRUGS])["flags"]
    assert len(flags) == 15 + 1
    assert flags[0]["level"] == "important" and flags[-1]["level"] == "none"


def test_bad_ids_are_ignored():
    assert check_combination(["coc", "coc", "x", 5, None])["flags"] == []
    assert check_combination("coc")["flags"] == []


def test_urls_are_not_invented():
    assert all(source.url == "" for drug in DRUGS for source in drug.sources)


# --- matching ---
@pytest.mark.parametrize("text, expected", [
    ("Zoloft 50 mg", "sertraline"), ("AMOXICILIN", "amoxicillin"), ("Золпидем", "zolpidem"),
    ("St. John’s Wort", "st-johns-wort"), ("ibuprofen", None), ("rifaximin", None), ("", None), ("12", None),
])
def test_names(text, expected):
    assert match_name(text)["drugId"] == expected


def test_products():
    assert match_product("Amoxiclav", "amoxicillin + clavulanic acid")["drugId"] is None
    assert match_product("Yaz", "drospirenone and ethinylestradiol")["drugId"] == "coc"
    assert match_product("Zolofl", "ibuprofen")["drugId"] is None
    assert match_text("Amoxicillin and Clavulanate potassium tablets")["drugId"] is None


def test_knn_agrees_with_sklearn():
    sklearn = pytest.importorskip("sklearn.neighbors")
    import csv
    from herpill.knn import features
    from herpill.matcher import DATA
    rows = [r for r in csv.DictReader((DATA / "drug_names.csv").open(encoding="utf-8"))]
    train = [r for r in rows if r["split"] == "train"]
    test = [r for r in rows if r["split"] == "test"][:60]
    vocabulary = sorted({p for r in rows for p in features(r["text"])})
    matrix = lambda part: [[p in features(r["text"]) for p in vocabulary] for r in part]
    reference = sklearn.NearestNeighbors(n_neighbors=1, metric="dice", algorithm="brute")
    distances, _ = reference.fit(matrix(train)).kneighbors(matrix(test))
    ours = KNNClassifier(1, 1).fit([r["text"] for r in train], [r["label"] for r in train])
    for row, expected in zip(test, distances):
        assert ours.neighbours(row["text"])[0][0] == pytest.approx(expected[0])


# --- AI guards ---
def test_explain_uses_ai_but_blocks_new_numbers_and_advice(monkeypatch):
    fake_ai(monkeypatch, {"contraceptive": "This can make the pill work less well.", "forWomen": "Safe, 99%!"})
    card = functions.explain_card(BY_ID["rifampin"])
    assert card["mode"] == "ai" and "less well" in card["sections"]["contraceptive"]
    assert card["sections"]["forWomen"] == functions.NO_STUDIES
    for bad in ("You should stop taking it.", "Take 600 mg.", "", None, "Lower the dose."):
        fake_ai(monkeypatch, {"contraceptive": bad})
        card = functions.explain_card(BY_ID["rifampin"])
        assert card["mode"] == "database"
        assert card["sections"]["contraceptive"] == BY_ID["rifampin"].contraceptiveInteraction.text


def test_ai_failure_gives_database_answer(monkeypatch):
    fake_ai(monkeypatch, ai.AIError("down"))
    assert functions.explain_card(BY_ID["zolpidem"])["mode"] == "database"
    assert 3 <= len(functions.doctor_questions(["coc", "rifampin"])["questions"]) <= 5


@pytest.mark.parametrize("ids", [["coc"], ["amoxicillin"], ["zolpidem"], [d.id for d in DRUGS]])
def test_question_count(ids):
    questions = functions.doctor_questions(ids)["questions"]
    assert len(questions) in ((3, 4, 5) if ids != ["coc"] else (0,))


def test_unsafe_questions_are_dropped(monkeypatch):
    fake_ai(monkeypatch, {"questions": ["Should I stop taking rifampin?", "Can I double the dose?", "Is it ok?"]})
    assert functions.doctor_questions(["coc", "rifampin"])["mode"] == "database"


def checkin(day, sleep, **more):
    return {"started": "2026-12-01", "day": day, "sleep": sleep, "headaches": 1, "mood": 2, "cycle": False, **more}


def test_pattern():
    meds = [{"id": "sertraline", "started": "2026-12-01"}]
    text = describe_pattern([checkin(3, 3), checkin(7, 1)], meds)["summary"]
    assert "Sleep rated lower on day 7" in text and "Sertraline" in text
    assert describe_pattern([checkin(3, 9), {"day": 3}, "x"], meds)["enough"] is False


def test_pattern_blocks_causes(monkeypatch):
    fake_ai(monkeypatch, {"summary": "Sertraline caused worse sleep."})
    assert functions.pattern_summary([checkin(3, 3)], [])["mode"] == "database"


def test_community_threshold():
    assert community(["coc", "sertraline"])["shown"] is True
    small = community(["coc", "zolpidem"])
    assert small["shown"] is False and small["rows"] == [] and "reports" not in small


# --- web ---
def test_pages(client):
    assert client.get("/").status_code == 200
    assert len(client.get("/api/drugs").json["drugs"]) == 6
    assert client.post("/functions/v1/explain-card", json={"id": "x"}).status_code == 404
    assert client.post("/api/check", data="not json").json["flags"] == []


def test_bad_photo(client):
    url = "/functions/v1/identify-medication"
    assert client.post(url).status_code == 400
    assert client.post(url, data={"photo": (io.BytesIO(b"hello"), "a.png")}).status_code == 400


@pytest.mark.skipif(not ocr.available(), reason="Tesseract is not installed")
@pytest.mark.parametrize("text, expected", [("Zoloft\n50 mg tablets", "sertraline"), ("Ibuprofen\n200 mg", None)])
def test_photo_without_ai(client, text, expected):
    answer = client.post("/functions/v1/identify-medication", data={"photo": (photo(text), "box.png")}).json
    assert answer["mode"] == "ocr" and answer["match"]["drugId"] == expected


def test_photo_with_ai(client, monkeypatch):
    fake_ai(monkeypatch, {"productName": "Zoloft", "activeIngredient": "sertraline", "confidence": 0.9})
    answer = client.post("/functions/v1/identify-medication", data={"photo": (photo("x"), "a.png")}).json
    assert answer["mode"] == "ai" and answer["match"]["drugId"] == "sertraline"


@pytest.mark.parametrize("status, content, ok", [
    (200, '```json\n{"a": 1}\n```', True), (200, "sorry", False), (200, "[1]", False), (429, "", False), (402, "", False)])
def test_gateway_answers(monkeypatch, status, content, ok):
    monkeypatch.setenv("LOVABLE_API_KEY", "secret")

    class Reply:
        status_code = status

        def json(self):
            return {"choices": [{"message": {"content": content}}]}

    def post(url, json, timeout, headers):
        assert url == "https://ai.gateway.lovable.dev/v1/chat/completions"
        assert headers["Authorization"] == "Bearer secret"
        return Reply()
    monkeypatch.setattr(ai.requests, "post", post)
    if ok:
        assert ai.ask_json("s", "u") == {"a": 1}
    else:
        with pytest.raises(ai.AIError):
            ai.ask_json("s", "u")


def test_console_demo(monkeypatch, capsys):
    import demo
    answers = iter(["abc", "9", "1", "Rifadln", "1", "ibuprofen", "1", "xx",
                    "2", "1", "1", "4", "0", "2", "0", "3", "0"])
    monkeypatch.setattr("builtins.input", lambda question: next(answers))
    demo.main()
    text = capsys.readouterr().out
    for part in ("целое число", "от 0 до 3", "Ответ модели: Rifampin", "нет в нашей базе", "Слишком короткое",
                 "уже в списке", "!!! ВАЖНО", "Проверять нечего", "Обучили на", "До свидания"):
        assert part in text

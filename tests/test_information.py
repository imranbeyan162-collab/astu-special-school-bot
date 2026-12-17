"""The school adds information on the admin website, and the student website uses it."""
import json
from types import SimpleNamespace

import pytest
import redis

import answers
import information
from test_chat import FakeAI, ask

FACTS = {"director": "Dr. Hana Bekele", "vice_director": "Mr. Dawit Alemu", "phone": "0911 22 33 44",
         "email": "office@school.edu.et", "telegram": "https://t.me/New_School"}
PAGE = "/api/admin/information"
NOTES = f"{PAGE}/notes"
LIBRARY = "The library is open until 17:30."


@pytest.fixture
def ai(web, monkeypatch):
    fake = FakeAI()
    monkeypatch.setattr(web, "get_groq_client", lambda: fake)
    return fake


class Reader:
    """Stands in for the AI that reads new texts on the admin website: Gemini with a key, otherwise Groq."""

    def __init__(self):
        self.reply, self.asked = "{}", []

    def __call__(self, messages):
        self.asked.append((messages[0]["content"], json.loads(messages[1]["content"])))
        return self.reply


@pytest.fixture
def gemini(office, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    fake = Reader()
    monkeypatch.setattr(office, "ask_gemini", fake)
    return fake


def add(admin, text=LIBRARY, **more):
    return admin.post(NOTES, json={"text": text, **more})


def notes(admin):
    return admin.get(PAGE).get_json()["items"]


def let_the_ai_read(admin, reader, **results):
    """`results` gives, for a word in the text, what the AI writes about it."""
    items = [{"id": note["id"], **result} for note in notes(admin) for word, result in results.items() if word in note["text"]]
    reader.reply = "Here it is:\n```json\n" + json.dumps({"items": items}, ensure_ascii=False) + "\n```"
    return admin.post(f"{PAGE}/read").get_json()["waiting"]


def prompt_of(ai):
    return ai.calls[-1][1][0]["content"]


# ---------------------------------------------------------------- the open box

def test_the_bot_uses_new_information_at_once(client, admin, ai):
    ask(client, "When does it close?")
    assert "17:30" not in prompt_of(ai)
    assert add(admin).status_code == 200  # no AI was needed to save it
    ask(client, "When does it close?")
    assert LIBRARY in prompt_of(ai)


def test_edit_and_delete(client, admin, ai):
    add(admin)
    note = notes(admin)[0]
    assert add(admin, text="The library is closed in August.", id=note["id"]).status_code == 200
    assert [(n["id"], n["text"], n["added"]) for n in notes(admin)] == [
        (note["id"], "The library is closed in August.", note["added"])]
    assert admin.delete(f"{NOTES}/{note['id']}").status_code == 200
    assert notes(admin) == []
    response = add(admin, id=note["id"])
    assert response.status_code == 400 and "deleted" in response.get_json()["error"]
    ask(client, "When does it close?")
    assert "August" not in prompt_of(ai)


def test_only_texts_can_be_deleted_this_way(admin):
    admin.post(f"{PAGE}/facts", json=FACTS)
    admin.delete(f"{NOTES}/facts")
    assert admin.get(PAGE).get_json()["facts"]["director"] == "Dr. Hana Bekele"


@pytest.mark.parametrize("text", ["", "  \n ", 5, None, "x" * 4001, "ሀ" * 2001])
def test_empty_and_very_long_texts_are_not_saved(admin, text):
    response = add(admin, text=text)
    assert response.status_code == 400 and response.get_json()["error"]
    assert notes(admin) == []


def test_newest_first(admin, monkeypatch):
    clock = iter(range(1_800_000_000, 1_800_000_100))
    monkeypatch.setattr(information, "time", SimpleNamespace(time=lambda: next(clock)))
    for text in ("one", "two", "three"):
        add(admin, text)
    assert [note["text"] for note in notes(admin)] == ["three", "two", "one"]


# ---------------------------------------------------------------- three languages

AMHARIC = "ቤተ መጻሕፍቱ እስከ 11:30 ሰዓት ክፍት ነው።"
ENGLISH = "The library is open until 11:30 (Ethiopian time)."
OROMO = "Manni kitaabaa hanga sa'aatii 11:30tti banaadha."
TRANSLATED = {"language": "am", "en": ENGLISH, "am": "", "om": OROMO,
              "keywords": ["library", "books", "ቤተ", "መጻሕፍት", "mana kitaabaa", "sa'aatii"]}


def test_a_text_in_one_language_answers_questions_in_all_three(client, web, admin, ai, gemini):
    add(admin, AMHARIC)
    assert notes(admin)[0]["ready"] is False
    assert let_the_ai_read(admin, gemini, **{"ቤተ": TRANSLATED}) == 0
    note = notes(admin)[0]
    assert note["ready"] is True and note["text"] == AMHARIC and note["versions"] == {"en": ENGLISH, "om": OROMO}

    questions = {"When does the library with the books close?": ENGLISH, "ቤተ መጻሕፍት መቼ ይዘጋል?": AMHARIC,
                 "Manni kitaabaa yoom cufama?": OROMO}
    for question, text in questions.items():
        ask(client, question)
        assert f"- {text}" in prompt_of(ai)
        assert sum(f"- {version}" in prompt_of(ai) for version in questions.values()) == 1
    ai.busy = set(web.MODELS)  # and even without the AI
    for question, text in questions.items():
        assert ask(client, question)["reply"] == text


def test_the_school_can_correct_a_translation(client, admin, ai, gemini):
    add(admin, AMHARIC)
    let_the_ai_read(admin, gemini, **{"ቤተ": TRANSLATED})
    note = notes(admin)[0]
    better = "The library closes at 11:30 (Ethiopian time)."
    assert add(admin, AMHARIC, id=note["id"], versions={"en": better, "om": " ", "am": "x", "xx": "y"}).status_code == 200
    assert notes(admin)[0]["versions"] == {"en": better, "om": OROMO} and notes(admin)[0]["ready"]
    ask(client, "When does the library close?")
    assert better in prompt_of(ai)


def test_a_changed_text_loses_its_old_translation(client, admin, ai, gemini):
    add(admin, AMHARIC)
    let_the_ai_read(admin, gemini, **{"ቤተ": TRANSLATED})
    note = notes(admin)[0]
    add(admin, "ቤተ መጻሕፍቱ ዝግ ነው።", id=note["id"], versions=note["versions"])
    assert notes(admin)[0]["ready"] is False and not notes(admin)[0]["versions"]
    ask(client, "When does the library close?")
    assert ENGLISH not in prompt_of(ai) and "ዝግ ነው" in prompt_of(ai)


def test_a_translation_that_lost_a_number_is_not_used(client, admin, ai, gemini):
    add(admin, "The exam is on 24 January at 8:30.")
    let_the_ai_read(admin, gemini, exam={"language": "en", "am": "ፈተናው ጥር 24 ነው።", "om": "Qormaanni Amajjii 24, 8:30", "keywords": ["exam"]})
    assert notes(admin)[0]["versions"] == {"om": "Qormaanni Amajjii 24, 8:30"}
    ask(client, "ፈተናው መቼ ነው?")
    assert "The exam is on 24 January at 8:30." in prompt_of(ai)


def test_without_gemini_the_other_ai_only_picks_search_words(client, office, admin, ai, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    groq = FakeAI()
    monkeypatch.setattr(office, "get_groq_client", lambda: groq)
    add(admin, AMHARIC)
    groq.reply = json.dumps({"items": [{"id": notes(admin)[0]["id"], "en": "Wrong", "keywords": ["library"]}]})
    assert admin.post(f"{PAGE}/read").get_json() == {"waiting": 0}
    assert notes(admin)[0]["ready"] and not notes(admin)[0]["versions"]
    ask(client, "When does the library close?")
    assert AMHARIC in prompt_of(ai) and "Wrong" not in prompt_of(ai)
    monkeypatch.setenv("GEMINI_API_KEY", "test")  # when the key is added later, everything is translated
    assert not notes(admin)[0]["ready"]


def test_the_best_text_is_found_among_many_in_another_language(store):
    for number in range(60):
        store.save_information(f"note:{number}", {"text": f"Other news {number}. " * 20, "added": number + 10})
    store.save_information("note:bus", {"text": "The bus leaves at 8.", "keywords": ["bus", "አውቶቡስ", "awutoobisii"], "added": 1})
    items = information.read(store)[1]
    for question in ("When do the buses leave?", "የአውቶቡሱ ሰዓት?", "Awutoobisiin yoom deema?"):
        chosen = information.for_question(question, items, "en")
        assert chosen[0] == "The bus leaves at 8.", question
        assert 1 < len(chosen) < 40
        assert sum(map(information.size, chosen)) <= information.MAX_FOR_ONE_QUESTION


def test_a_very_long_amharic_text_goes_to_the_ai_in_english():
    item = {"id": "note:a", "text": "ሀ" * 2000, "language": "am", "versions": {"en": "Short English"}, "added": 1}
    assert information.for_question("ሀሀሀ?", [item], "am") == ["Short English"]


@pytest.mark.parametrize("reply", ["Sorry", "{", '{"items": 5}', '{"items": [{"id": "x", "en": "y"}]}', '{"items": [{}]}', "", None])
def test_a_useless_answer_from_the_ai_changes_nothing(client, admin, ai, gemini, reply):
    add(admin)
    gemini.reply = reply
    assert admin.post(f"{PAGE}/read").get_json() == {"waiting": 1}
    ask(client, "When does it close?")
    assert LIBRARY in prompt_of(ai)


def test_a_text_changed_while_the_ai_was_reading_is_read_again(store):
    store.save_information("note:a", {"text": "old", "added": 1})

    def slow_ai(instructions, texts):
        store.save_information("note:a", {"text": "new", "added": 1})
        return '{"items": [{"id": "note:a", "keywords": ["old"]}]}'
    information.read_new(store, slow_ai, translator=False)
    assert store.information()["note:a"] == {"text": "new", "added": 1}


def test_the_ai_reads_a_few_texts_at_once(admin, gemini):
    assert admin.post(f"{PAGE}/read").get_json() == {"waiting": 0} and gemini.asked == []
    for number in range(7):
        add(admin, f"News number {number}")
    assert admin.post(f"{PAGE}/read").get_json() == {"waiting": 7}
    assert len(gemini.asked[-1][1]) == information.ITEMS_AT_ONCE


def test_the_ai_never_gets_more_than_it_can_read_at_once(admin, gemini):
    for number in range(4):
        add(admin, "ሀ" * 1500)
    for _ in range(5):
        admin.post(f"{PAGE}/read")
        assert len(gemini.asked[-1][1]) == 1


def test_gemini_tries_the_next_model_and_never_shows_the_key(office, monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", "very-secret")
    asked = []

    def post(url, json, headers, **options):
        asked.append(json["model"])
        request = office.httpx.Request("POST", url)
        if len(asked) == 1:
            return office.httpx.Response(429, request=request)
        if len(asked) == 2:
            raise office.httpx.ReadTimeout("slow", request=request)
        return office.httpx.Response(200, request=request, json={"choices": [{"message": {"content": "{}"}}]})
    monkeypatch.setattr(office.httpx, "post", post)
    assert office.ask_gemini([]) == "{}" and asked == list(office.GEMINI_MODELS)
    assert "very-secret" not in capsys.readouterr().out


# ---------------------------------------------------------------- web addresses

FORM = "https://docs.google.com/forms/d/e/1FAIpQLSe1zDer7Pjr46th7-ZUEcVQLYVJZ0Vx7X3f4KqLapqPLHiC8g/viewform?usp=header"


def test_the_ai_never_copies_a_web_address_itself(client, admin, ai):
    add(admin, f"Register here: {FORM}. Again: {FORM} Map: https://maps.example/school")
    ai.reply = "Use [the form](LINK-1) or LINK-1, and the map LINK\u20112. LINK-9"
    reply = ask(client, "How do I register?")["reply"]
    assert reply == f"Use [the form]({FORM}) or {FORM}, and the map https://maps.example/school. "
    assert "https://" not in prompt_of(ai) and "Register here: LINK-1. Again: LINK-1 Map: LINK-2" in prompt_of(ai)

    ai.reply = "It is LINK-1"
    history = [{"role": "user", "content": "How do I register?"}, {"role": "assistant", "content": reply}]
    assert ask(client, "Send it again", history)["reply"] == f"It is {FORM}"
    assert all("https://" not in message["content"] for message in ai.calls[-1][1])


def test_an_answer_without_addresses_is_left_alone(client, ai):
    ai.reply = "Write LINK-1"
    assert ask(client, "What is a link?")["reply"] == "Write LINK-1"


# ---------------------------------------------------------------- without the AI, and common questions

def test_added_information_works_without_the_ai(client, web, admin, ai):
    ai.busy = set(web.MODELS)
    add(admin)
    add(admin, "School uniform: navy blue sweater.")
    assert "17:30" in ask(client, "When is the library open?")["reply"]
    assert "navy blue" in ask(client, "what uniforms do students wear")["reply"]
    assert ask(client, "Where is the school?")["reply"] == answers.answer("location", "en")
    assert ask(client, "Do you have a swimming pool?")["reply"] == answers.answer("unknown", "en")


def test_the_ai_answers_when_the_school_wrote_more_about_a_common_question(client, admin, ai, gemini):
    assert ask(client, "Where is the school?")["mode"] == "saved"
    add(admin, "The school is next to the main gate of the university.")
    let_the_ai_read(admin, gemini, gate={"language": "en", "om": "Karra guddaa bira", "keywords": ["location", "address", "gate"]})
    assert ask(client, "Where is the school?")["mode"] == "ai"
    assert ask(client, "Who is the director?")["mode"] == "saved"


# ---------------------------------------------------------------- main facts

def test_a_new_director_is_shown_everywhere(client, admin, ai):
    assert admin.post(f"{PAGE}/facts", json=FACTS).status_code == 200
    page = client.get("/").get_data(as_text=True)
    assert "Dr. Hana Bekele" in page and "tel:+251911223344" in page and "https://t.me/New_School" in page
    for question in ("Who is the director?", "ዳይሬክተሩ ማን ናቸው?", "Daayirektarri eenyu?"):
        assert "Dr. Hana Bekele" in ask(client, question)["reply"]
    assert "@New_School" in ask(client, "How do I contact the school?")["reply"]
    ask(client, "Tell me about the people who lead this school")
    assert "Dr. Hana Bekele" in prompt_of(ai)
    for text in (page, prompt_of(ai)):
        assert "Garedew" not in text and "022 211 8846" not in text and "@ASTU_SPS" not in text


@pytest.mark.parametrize("changes", [
    {"director": "  "}, {"phone": "call me"}, {"phone": "12"}, {"email": "nobody"}, {"telegram": "@a b"}, {"telegram": ""},
])
def test_wrong_facts_are_not_saved(admin, changes):
    response = admin.post(f"{PAGE}/facts", json={**FACTS, **changes})
    assert response.status_code == 400 and response.get_json()["error"]
    assert admin.get(PAGE).get_json()["facts"] == information.DEFAULT_FACTS


# ---------------------------------------------------------------- safety

def test_curly_brackets_and_html_are_just_text(client, admin):
    admin.post(f"{PAGE}/facts", json={**FACTS, "director": "{phone} <b>X</b>"})
    add(admin, "{director} {0} {")
    assert ask(client, "Who is the director?")["reply"].startswith("The director is **{phone} <b>X</b>**")
    assert "{phone} &lt;b&gt;X&lt;/b&gt;" in client.get("/").get_data(as_text=True)
    assert ask(client, "Anything new?")["mode"] == "backup"


def test_visitors_notice_nothing_when_the_database_is_down(client, web, admin, monkeypatch):
    admin.post(f"{PAGE}/facts", json=FACTS)
    assert "Dr. Hana" in client.get("/").get_data(as_text=True)
    asked = []

    def broken():
        asked.append(1)
        raise redis.exceptions.ConnectionError("down")
    monkeypatch.setattr(web.store, "information", broken)
    for _ in range(3):
        assert "Dr. Hana" in client.get("/").get_data(as_text=True)  # the last known facts
    assert len(asked) == 1  # and the broken database is not asked again at once
    web.last_known.update(information=None, ask_again_at=0)
    assert "Garedew" in client.get("/").get_data(as_text=True)


def test_nothing_is_saved_when_the_websites_are_not_connected(admin, office, store, monkeypatch):
    monkeypatch.setattr(office, "ONLINE", True)
    expected = 200 if store.permanent else 400
    assert add(admin).status_code == expected
    assert admin.post(f"{PAGE}/facts", json=FACTS).status_code == expected

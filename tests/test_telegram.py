"""The bot knows what the school posts on its public Telegram channel."""
import time
from datetime import datetime, timezone

import pytest

import information
import telegram
from test_chat import FakeAI, ask

CONNECT = "/api/admin/telegram"
DAY = 24 * 60 * 60


def message(number, text="", days_ago=1.0, extra=""):
    """Built like the real page on t.me, including the parts that must be ignored."""
    moment = datetime.fromtimestamp(time.time() - days_ago * DAY, timezone.utc).isoformat(timespec="seconds")
    words = f'<div class="tgme_widget_message_text js-message_text" dir="auto">{text}</div>' if text else ""
    return f'''<div class="tgme_widget_message_wrap js-widget_message_wrap">
      <div class="tgme_widget_message text_not_supported_wrap js-widget_message" data-post="ASTU_SPS/{number}">
        <div class="tgme_widget_message_author"><a href="https://t.me/ASTU_SPS"><span>ASTU Special School</span></a></div>
        <a class="tgme_widget_message_reply"><div class="tgme_widget_message_metatext js-message_reply_text">An older post</div></a>
        {extra}{words}
        <div class="tgme_widget_message_footer"><span>1.2K views</span><a href="#"><time datetime="{moment}" class="time">10:44</time></a></div>
      </div></div>'''


class Channel:
    """Stands in for t.me: pages of three posts, newest page first, like the real one."""

    def __init__(self):
        self.posts, self.problem, self.visits = {}, None, 0

    def fetch(self, channel, before=None):
        self.visits += 1
        if self.problem:
            raise telegram.CannotRead(self.problem)
        numbers = [n for n in sorted(self.posts) if before is None or n < before][-3:]
        return telegram.read_page("".join(self.posts[n] for n in numbers))


@pytest.fixture
def channel(monkeypatch):
    fake = Channel()
    fake.posts = {1: message(1, "Far too old", 200), 2: message(2, "Also too old", 91), 3: message(3, "Sports day was fun", 80),
                  4: message(4), 5: message(5, "Exams start on 24 January", 10), 6: message(6, "The bus leaves at 8:00", 2),
                  7: message(7, "Parents meeting on Friday", 1)}
    real = telegram.recent_posts
    monkeypatch.setattr(telegram, "recent_posts", lambda name, fetch=None: real(name, fake.fetch))
    return fake


@pytest.fixture
def ai(web, monkeypatch):
    fake = FakeAI()
    monkeypatch.setattr(web, "get_groq_client", lambda: fake)
    return fake


def info(admin):
    return admin.get("/api/admin/information").get_json()


def texts(admin):
    return [item["text"] for item in info(admin)["items"]]


# ---------------------------------------------------------------- reading the page

def test_the_words_of_a_post_are_read_and_nothing_else():
    page = message(12, 'First line<br/>Second &amp; <b>bold</b> <i class="emoji"><b>🎉</b></i><br>'
                       '<a href="https://forms.example/abc">Register here</a> or <a href="https://t.me/Fear_NF">@Fear_NF</a> '
                       '<a href="https://astu.edu.et/">astu.edu.et</a>') + message(13)
    posts = telegram.read_page(page)
    assert [post["number"] for post in posts] == [12, 13]
    assert posts[0]["text"] == ("First line\nSecond & bold 🎉\nRegister here (https://forms.example/abc) or @Fear_NF astu.edu.et")
    assert posts[1]["text"] == "" and abs(posts[1]["added"] - time.time()) < 1.1 * DAY


def test_a_text_inside_another_text_is_read_once():
    inner = '<div class="tgme_widget_message_text js-message_text">Once</div>'
    assert telegram.read_page(message(1, inner))[0]["text"] == "Once"


def test_a_private_channel_and_a_broken_connection_are_explained(monkeypatch):
    def answer(status, text=""):
        return lambda url, **options: telegram.httpx.Response(status, text=text, request=telegram.httpx.Request("GET", url))
    for status, words in ((302, "public channel"), (404, "public channel"), (500, "did not answer")):
        monkeypatch.setattr(telegram.httpx, "get", answer(status))
        with pytest.raises(telegram.CannotRead, match=words):
            telegram.fetch("ASTU_SPS")
    monkeypatch.setattr(telegram.httpx, "get", answer(200, message(5, "Hello")))
    assert telegram.fetch("ASTU_SPS", before=6)[0]["text"] == "Hello"

    def no_connection(url, **options):
        raise telegram.httpx.ConnectTimeout("slow")
    monkeypatch.setattr(telegram.httpx, "get", no_connection)
    with pytest.raises(telegram.CannotRead, match="did not answer"):
        telegram.fetch("ASTU_SPS")


# ---------------------------------------------------------------- connecting

def test_connecting_brings_the_last_three_months(client, admin, channel, ai):
    assert info(admin)["telegram"] is None
    assert admin.post(CONNECT).status_code == 200
    assert texts(admin) == ["Parents meeting on Friday", "The bus leaves at 8:00", "Exams start on 24 January", "Sports day was fun"]
    assert info(admin)["telegram"]["problem"] == ""
    ask(client, "When are the exams?")
    prompt = ai.calls[-1][1][0]["content"]
    assert "(Telegram post of " in prompt and "Exams start on 24 January" in prompt and "too old" not in prompt


def test_new_changed_and_deleted_posts(admin, channel):
    admin.post(CONNECT)
    channel.posts[8] = message(8, "Brand new", 0.1)
    channel.posts[6] = message(6, "The bus leaves at 8:30", 2)
    del channel.posts[5]
    admin.post(CONNECT)
    assert texts(admin) == ["Brand new", "Parents meeting on Friday", "The bus leaves at 8:30", "Sports day was fun"]


def test_a_failed_check_loses_nothing_and_is_shown(admin, channel):
    admin.post(CONNECT)
    before = texts(admin)
    channel.problem = "Telegram did not answer."
    assert admin.post(CONNECT).status_code == 200
    assert texts(admin) == before and info(admin)["telegram"]["problem"] == "Telegram did not answer."
    channel.problem = None
    admin.post(CONNECT)
    assert info(admin)["telegram"]["problem"] == ""


def test_a_channel_that_cannot_be_read_is_not_connected(admin, channel):
    channel.problem = "@ASTU_SPS has no public posts."
    response = admin.post(CONNECT)
    assert response.status_code == 400 and "no public posts" in response.get_json()["error"]
    assert info(admin)["telegram"] is None
    channel.problem, channel.posts = None, {}
    assert admin.post(CONNECT).status_code == 400


def test_another_channel_replaces_the_old_posts(admin, channel):
    admin.post(CONNECT)
    admin.post(f"{CONNECT}/posts/post:7", json={"hidden": True})
    admin.post("/api/admin/information/facts", json={**information.DEFAULT_FACTS, "telegram": "@Other_School"})
    channel.posts = {7: message(7, "Parents meeting on Friday", 3)}
    admin.post(CONNECT)
    assert [(item["text"], item["hidden"]) for item in info(admin)["items"]] == [("Parents meeting on Friday", False)]


def test_disconnecting_removes_the_posts_but_not_the_schools_own_texts(admin, channel):
    admin.post("/api/admin/information/notes", json={"text": "My own text"})
    admin.post(CONNECT)
    assert admin.delete(CONNECT).status_code == 200
    assert texts(admin) == ["My own text"] and info(admin)["telegram"] is None


# ---------------------------------------------------------------- hiding and correcting

def test_a_hidden_post_is_not_used_and_stays_hidden(client, admin, channel, ai):
    admin.post(CONNECT)
    assert admin.post(f"{CONNECT}/posts/post:6", json={"hidden": True}).status_code == 200
    ask(client, "When does the bus leave?")
    assert "The bus leaves" not in ai.calls[-1][1][0]["content"]
    channel.posts[6] = message(6, "The bus leaves at 9:00", 2)
    admin.post(CONNECT)
    ask(client, "When does the bus leave?")
    assert "The bus leaves" not in ai.calls[-1][1][0]["content"]
    admin.post(f"{CONNECT}/posts/post:6", json={"hidden": False})
    ask(client, "When does the bus leave?")
    assert "The bus leaves at 9:00" in ai.calls[-1][1][0]["content"]


def test_only_posts_can_be_hidden_and_posts_cannot_be_edited(admin, channel, store):
    admin.post(CONNECT)
    admin.post("/api/admin/information/facts", json=information.DEFAULT_FACTS)
    for name in ("facts", "telegram", "post:999"):
        assert admin.post(f"{CONNECT}/posts/{name}", json={"hidden": True}).status_code == 400
    assert "hidden" not in store.information()["facts"]
    assert admin.post("/api/admin/information/notes", json={"id": "post:6", "text": "Fake"}).status_code == 400
    admin.delete("/api/admin/information/notes/post:6")
    assert "The bus leaves at 8:00" in texts(admin)


def test_a_posts_translation_can_be_corrected(admin, channel, store):
    admin.post(CONNECT)
    post = store.information()["post:6"]
    store.save_information("post:6", {**post, "language": "en", "versions": {"am": "x"}, "keywords": []})
    admin.post(f"{CONNECT}/posts/post:6", json={"versions": {"am": "አውቶቡሱ 8:00 ይነሳል", "en": "no"}})
    saved = store.information()["post:6"]
    assert saved["versions"] == {"am": "አውቶቡሱ 8:00 ይነሳል"} and saved["text"] == "The bus leaves at 8:00"
    admin.post(CONNECT)  # nothing changed on Telegram, so the correction stays
    assert store.information()["post:6"]["versions"] == {"am": "አውቶቡሱ 8:00 ይነሳል"}


def test_posts_do_not_switch_off_the_saved_answers(client, admin, channel, store):
    admin.post(CONNECT)
    post = store.information()["post:6"]
    store.save_information("post:6", {**post, "keywords": ["fee", "director", "location"]})
    for question in ("Who is the director?", "Where is the school?", "How much is the school fee?"):
        assert ask(client, question)["mode"] == "saved"


# ---------------------------------------------------------------- by itself

def test_visitors_bring_in_new_posts_at_most_every_15_minutes(client, admin, web, channel, monkeypatch):
    monkeypatch.setattr(web, "ask_to_read", lambda *_: None)
    assert client.post("/api/refresh").status_code == 200
    assert channel.visits == 0  # not connected, so Telegram is left alone
    admin.post(CONNECT)
    channel.posts[8] = message(8, "Brand new", 0.1)
    visits = channel.visits
    client.post("/api/refresh")
    assert channel.visits == visits  # asked a moment ago
    monkeypatch.setattr(web.store, "claim", lambda key, seconds: True)  # 15 minutes later
    client.post("/api/refresh")
    assert channel.visits > visits and "Brand new" in texts(admin)


def test_only_the_first_one_gets_to_do_it(store):
    assert [store.claim("x", 60) for _ in range(3)] == [True, False, False]
    assert store.claim("y", 60)


def test_new_posts_are_translated_without_the_admin(client, web, admin, channel, store, monkeypatch):
    admin.post(CONNECT)
    asked = []

    def gemini(messages):
        items = web.json.loads(messages[1]["content"])
        asked.append(len(items))
        return web.json.dumps({"items": [{"id": i["id"], "language": "en", "am": i["text"], "om": i["text"], "keywords": ["k"]} for i in items]})
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(web, "ask_gemini", gemini)
    client.post("/api/refresh")
    assert sum(asked) == 4 and all(item["ready"] for item in info(admin)["items"])


def test_nothing_is_refreshed_when_the_websites_are_not_connected(client, web, channel, store, monkeypatch):
    monkeypatch.setattr(web, "ONLINE", True)
    store.save_information("telegram", {"checked": 0, "problem": ""})
    client.post("/api/refresh")
    assert (channel.visits > 0) == store.permanent

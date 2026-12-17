"""The holes found before the rebuild must stay closed."""
import pathlib

import pytest
import redis
from flask.sessions import SecureCookieSessionInterface

from conftest import TEST_ADMIN_CODE

ROOT = pathlib.Path(__file__).resolve().parent.parent


def calls(website, prefix):
    """Every (address, method) the website has under a prefix, also ones added later."""
    for rule in website.app.url_map.iter_rules():
        if rule.rule.startswith(prefix):
            url = rule.rule.replace("<ticket_id>", "ASTU-2222-2222").replace("<note_id>", "abc").replace("<post_id>", "post:1")
            assert "<" not in url, f"give {rule.rule} an example value here"
            yield from ((url, method) for method in rule.methods - {"OPTIONS", "HEAD"})


def test_every_admin_action_needs_sign_in(office, stranger):
    open_to_strangers = {"/api/admin/login", "/api/admin/logout"}
    closed = [(url, method) for url, method in calls(office, "/api/admin/") if url not in open_to_strangers]
    assert len(closed) >= 5
    for url, method in closed:
        assert stranger.open(url, method=method, json={}).status_code == 401, url


@pytest.mark.parametrize("url", ["/", "/information"])
def test_pages_show_only_the_sign_in_form_to_strangers(stranger, admin, url):
    assert "data-passcode" in stranger.get(url).get_data(as_text=True)
    assert "Sign out" not in stranger.get(url).get_data(as_text=True)
    assert "Sign out" in admin.get(url).get_data(as_text=True)


def test_sign_out(admin):
    admin.post("/api/admin/logout")
    assert admin.get("/api/admin/complaints").status_code == 401


def test_wrong_passcode_is_blocked_after_eight_tries(stranger):
    codes = [stranger.post("/api/admin/login", json={"code": f"guess{i}"}).status_code for i in range(9)]
    assert codes == [401] * 8 + [429]
    assert stranger.post("/api/admin/login", json={"code": TEST_ADMIN_CODE}).status_code == 429


@pytest.mark.parametrize("code", ["", "astu ss2026", "ASTU SS2026", "short"])
def test_unsafe_passcodes_are_refused(office, monkeypatch, code):
    monkeypatch.setenv("ADMIN_CODE", code)
    assert office.read_admin_code() is None


def test_sign_in_is_off_without_a_passcode(office, stranger, admin, monkeypatch):
    monkeypatch.setattr(office, "ADMIN_CODE", None)
    assert stranger.post("/api/admin/login", json={"code": ""}).status_code == 503
    assert admin.get("/api/admin/complaints").status_code == 401


def test_changing_the_passcode_signs_everyone_out(office, admin, monkeypatch):
    monkeypatch.setattr(office, "ADMIN_CODE", "a-brand-new-passcode")
    assert admin.get("/api/admin/complaints").status_code == 401


def test_cookie_signed_with_the_old_public_key_is_refused(office, stranger):
    original = office.app.secret_key
    office.app.secret_key = "astu_special_school_2026_complaint_key_xyz987"
    forged = SecureCookieSessionInterface().get_signing_serializer(office.app).dumps({"is_admin": True, "admin": "x"})
    office.app.secret_key = original
    stranger.set_cookie("session", forged)
    assert stranger.get("/api/admin/complaints").status_code == 401


@pytest.mark.parametrize("render, seen", [(True, "9.9.9.9"), (False, "1.2.3.4")])
def test_visitors_cannot_fake_their_address_on_vercel(web, monkeypatch, render, seen):
    monkeypatch.setattr(web, "ONLINE", True)
    monkeypatch.setattr(web, "ON_RENDER", render)
    headers = {"CF-Connecting-IP": "9.9.9.9", "X-Forwarded-For": "1.2.3.4, 10.0.0.1"}
    with web.app.test_request_context(headers=headers):
        assert web.client_ip() == seen


def test_nobody_can_replace_the_ai_key(client):
    assert client.post("/api/settings/key", json={"api_key": "gsk_" + "x" * 30}).status_code == 404


def test_health_shows_nothing_private(client, stranger, store):
    for website, site in ((client, "student"), (stranger, "admin")):
        expected = {"status": "online", "school": "ASTU Special School", "site": site,
                    "storage": "permanent" if store.permanent else "temporary"}
        assert website.get("/api/health").get_json() == expected
        assert website.post("/api/health").get_json() == expected


def test_health_still_answers_when_storage_is_down(client, web, monkeypatch):
    def broken(*args):
        raise redis.exceptions.ConnectionError("secret-host.upstash.io refused")
    monkeypatch.setattr(web.store, "hits", broken)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["storage"] == "unreachable"
    assert "upstash" not in response.get_data(as_text=True)


def test_ai_key_is_read_whole(web, monkeypatch):
    for ending in "trn":
        monkeypatch.setenv("GROQ_API_KEY", f' "gsk_abcdefghijk{ending}" ')
        assert web.get_api_key() == f"gsk_abcdefghijk{ending}"


def test_public_pages_do_not_mention_the_admin_page(client):
    pages = [client.get(url) for url in ("/", "/complaint", "/reply")]
    assert [page.status_code for page in pages] == [200, 200, 200]
    scripts = [path.read_text(encoding="utf-8") for path in (ROOT / "static" / "js").glob("*.js")]
    for text in [page.get_data(as_text=True) for page in pages] + scripts:
        assert "/admin" not in text and "admin portal" not in text.lower()


def test_bot_does_not_know_the_admin_address(web):
    prompt = web.system_prompt(*web.school_information())
    assert "/admin" not in prompt and "admin portal" not in prompt.lower()


def test_admin_website_is_hidden_from_search_engines_and_other_sites(stranger):
    response = stranger.get("/")
    assert "noindex" in response.headers["X-Robots-Tag"]
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"] == "no-store"


def test_student_text_can_never_run_as_code_on_the_admin_website(stranger):
    policy = stranger.get("/").headers["Content-Security-Policy"]
    assert "default-src 'self'" in policy and "unsafe" not in policy and "script-src" not in policy
    for path in (ROOT / "static" / "admin").glob("*.js"):
        text = path.read_text(encoding="utf-8")
        assert not any(risky in text for risky in ("innerHTML", "insertAdjacentHTML", "document.write", "eval(")), path.name
    for path in (ROOT / "templates" / "admin").glob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert "|safe" not in text and " style=" not in text and " onclick=" not in text, path.name


def test_student_website_has_no_admin_part(client, web):
    """Every admin address, also ones added later, must not exist on the student website."""
    assert web.ADMIN_CODE is None
    for url, method in [*calls(web, "/api/admin/"), *calls(web, "/admin"), *calls(web, "/information")]:
        assert client.open(url, method=method).status_code == 404, url
    for path in (ROOT / "static" / "admin").iterdir():
        assert client.get(f"/static/admin/{path.name}").status_code == 404, path.name
        assert client.get(f"/static/./admin/{path.name}").status_code == 404, path.name
    for trick in ("//api/admin/complaints", "/api/admin/../admin/complaints", "/%61dmin", "/api/%61dmin/complaints"):
        assert client.get(trick, follow_redirects=True).status_code == 404, trick


def test_admin_website_has_no_student_part(stranger):
    for url in ("/complaint", "/reply"):
        assert stranger.get(url).status_code == 404
    for url in ("/api/chat", "/api/complaints", "/api/complaints/track"):
        assert stranger.post(url, json={"message": "hello"}).status_code == 404


def test_admin_website_opens_on_its_first_page(stranger):
    assert stranger.get("/").status_code == 200
    assert stranger.get("/admin").headers["Location"] == "/"


def test_old_passcode_is_gone_from_the_project():
    # Allowed only where the app refuses it, and in these tests.
    allowed = {"app.py", "tests/test_security.py"}
    private_or_generated = {".git", ".env", "__pycache__", ".pytest_cache", "node_modules", "venv", ".venv"}
    found = set()
    for path in ROOT.rglob("*"):
        name = path.relative_to(ROOT)
        if path.is_file() and not private_or_generated & set(name.parts) and path.suffix != ".db":
            if b"astu ss2026" in path.read_bytes().lower():
                found.add(name.as_posix())
    assert found <= allowed


def test_the_database_address_is_found_under_the_names_vercel_gives_it(web, monkeypatch):
    assert web.redis_address() == ""
    monkeypatch.setenv("STORAGE_REDIS_URL", "rediss://from-prefix")
    assert web.redis_address() == "rediss://from-prefix"
    monkeypatch.setenv("KV_URL", "rediss://from-kv")
    assert web.redis_address() == "rediss://from-kv"
    monkeypatch.setenv("REDIS_URL", " rediss://own ")
    assert web.redis_address() == "rediss://own"

"""The holes found before the rebuild must stay closed."""
import pathlib

import pytest
import redis
from flask.sessions import SecureCookieSessionInterface

from conftest import TEST_ADMIN_CODE

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("method, url", [
    ("get", "/api/admin/complaints"),
    ("get", "/api/admin/export"),
    ("post", "/api/admin/complaints/ASTU-2222-2222/update"),
    ("delete", "/api/admin/complaints/ASTU-2222-2222"),
])
def test_admin_actions_need_sign_in(client, method, url):
    assert getattr(client, method)(url).status_code == 401


def test_sign_out(admin):
    admin.post("/api/admin/logout")
    assert admin.get("/api/admin/complaints").status_code == 401


def test_wrong_passcode_is_blocked_after_eight_tries(client):
    codes = [client.post("/api/admin/login", json={"code": f"guess{i}"}).status_code for i in range(9)]
    assert codes == [401] * 8 + [429]
    assert client.post("/api/admin/login", json={"code": TEST_ADMIN_CODE}).status_code == 429


@pytest.mark.parametrize("code", ["", "astu ss2026", "ASTU SS2026", "short"])
def test_unsafe_passcodes_are_refused(web, monkeypatch, code):
    monkeypatch.setenv("ADMIN_CODE", code)
    assert web.read_admin_code() is None


def test_sign_in_is_off_without_a_passcode(web, client, admin, monkeypatch):
    monkeypatch.setattr(web, "ADMIN_CODE", None)
    assert client.post("/api/admin/login", json={"code": ""}).status_code == 503
    assert admin.get("/api/admin/complaints").status_code == 401


def test_changing_the_passcode_signs_everyone_out(web, admin, monkeypatch):
    monkeypatch.setattr(web, "ADMIN_CODE", "a-brand-new-passcode")
    assert admin.get("/api/admin/complaints").status_code == 401


def test_cookie_signed_with_the_old_public_key_is_refused(web, client):
    original = web.app.secret_key
    web.app.secret_key = "astu_special_school_2026_complaint_key_xyz987"
    forged = SecureCookieSessionInterface().get_signing_serializer(web.app).dumps({"is_admin": True, "admin": "x"})
    web.app.secret_key = original
    client.set_cookie("session", forged)
    assert client.get("/api/admin/complaints").status_code == 401


@pytest.mark.parametrize("render, seen", [(True, "9.9.9.9"), (False, "1.2.3.4")])
def test_visitors_cannot_fake_their_address_on_vercel(web, monkeypatch, render, seen):
    monkeypatch.setattr(web, "ONLINE", True)
    monkeypatch.setattr(web, "ON_RENDER", render)
    headers = {"CF-Connecting-IP": "9.9.9.9", "X-Forwarded-For": "1.2.3.4, 10.0.0.1"}
    with web.app.test_request_context(headers=headers):
        assert web.client_ip() == seen


def test_nobody_can_replace_the_ai_key(client):
    assert client.post("/api/settings/key", json={"api_key": "gsk_" + "x" * 30}).status_code == 404


def test_health_shows_nothing_private(client, store):
    expected = {"status": "online", "school": "ASTU Special School",
                "storage": "permanent" if store.permanent else "temporary"}
    assert client.get("/api/health").get_json() == expected
    assert client.post("/api/health").get_json() == expected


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
    assert "/admin" not in web.SYSTEM_PROMPT and "admin portal" not in web.SYSTEM_PROMPT.lower()


def test_admin_page_is_hidden_from_search_engines(client):
    assert "noindex" in client.get("/admin").headers["X-Robots-Tag"]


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

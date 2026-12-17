"""Complaints: a student sends one, the school replies, the student reads the reply.

Every test runs twice: once on the local file and once on Redis.
"""
import csv
import io
import re

import pytest
import redis

import storage
from conftest import real_open_store


def test_student_sends_school_replies_student_reads(client, admin, send):
    code = send(student_name="Sara", contact_info="@sara")
    assert re.fullmatch(r"ASTU-[2-9A-HJKMNP-Z]{4}-[2-9A-HJKMNP-Z]{4}", code)

    arrived = admin.get("/api/admin/complaints").get_json()["complaints"]
    assert [(c["ticket_id"], c["student_name"], c["status"]) for c in arrived] == [(code, "Sara", "New")]

    answer = {"decision": "Approved", "answer": "መስኮቱ ተጠግኗል"}
    assert admin.post(f"/api/admin/complaints/{code}/answer", json=answer).status_code == 200

    seen = client.post("/api/complaints/track", json={"ticket_id": code}).get_json()["complaint"]
    assert seen["status"] == "Approved"
    assert seen["admin_response"] == "መስኮቱ ተጠግኗል"
    assert seen["message"] == "The window in room 4 is broken."


def test_tracking_never_shows_who_complained(client, send):
    code = send(student_name="Sara", grade_section="11-A", contact_info="0911000000")
    text = client.post("/api/complaints/track", json={"ticket_id": code}).get_data(as_text=True)
    assert not any(private in text for private in ("Sara", "11-A", "0911000000"))


@pytest.mark.parametrize("typed", ["{full}", "#{full}", "{short}", "{lower}", " {spaced} "])
def test_code_can_be_typed_in_different_ways(client, send, typed):
    code = send()
    typed = typed.format(full=code, short=code[5:], lower=code.lower(), spaced=code.replace("-", " "))
    assert client.post("/api/complaints/track", json={"ticket_id": typed}).status_code == 200


@pytest.mark.parametrize("typed", ["4821", "ASTU-4821", "ASTU-AAAA-AAAA", "nonsense!", "ASTU-0000-0000"])
def test_wrong_code_finds_nothing(client, send, typed):
    send()
    assert client.post("/api/complaints/track", json={"ticket_id": typed}).status_code == 404


@pytest.mark.parametrize("missing", ["category", "subject", "message"])
def test_required_fields(client, missing):
    body = {"category": "a", "subject": "b", "message": "c", missing: "   "}
    assert client.post("/api/complaints", json=body).status_code == 400


@pytest.mark.parametrize("body", ["not json", "[1, 2]", "null", '{"subject": 5}'])
def test_broken_requests_do_not_crash(client, stranger, body):
    for website, url in ((client, "/api/complaints"), (client, "/api/complaints/track"),
                         (client, "/api/chat"), (stranger, "/api/admin/login")):
        status = website.post(url, data=body, content_type="application/json").status_code
        assert status in (400, 401), url


def listed(admin):
    return admin.get("/api/admin/complaints").get_json()["complaints"]


def test_newest_first_with_readable_topics(admin, send):
    first = send(subject="Library hours")
    second = send(subject="Water tap", category="General Suggestion")
    assert [(c["ticket_id"], c["category"]) for c in listed(admin)] == [
        (second, "A suggestion, or something else"), (first, "Classrooms and campus")]


@pytest.mark.parametrize("body", [
    {"decision": "Approved"}, {"decision": "Not approved", "answer": "   "}, {"answer": "Yes"},
    {"decision": "Solved", "answer": "Yes"}, {"decision": "Hacked", "answer": "Yes"}, {},
])
def test_a_decision_always_comes_with_an_answer(client, admin, send, body):
    code = send()
    assert admin.post(f"/api/admin/complaints/{code}/answer", json=body).status_code == 400
    seen = client.post("/api/complaints/track", json={"ticket_id": code}).get_json()["complaint"]
    assert (seen["status"], seen["admin_response"]) == ("New", "")


def test_the_school_can_change_its_answer(admin, send):
    code = send()
    for answer in ({"decision": "Not approved", "answer": "No money for it"}, {"decision": "Approved", "answer": "We found the money"}):
        assert admin.post(f"/api/admin/complaints/{code}/answer", json=answer).status_code == 200
    assert (listed(admin)[0]["status"], listed(admin)[0]["admin_notes"]) == ("Approved", "We found the money")


def test_only_an_approved_complaint_can_be_solved(client, admin, send):
    code = send()
    url = f"/api/admin/complaints/{code}"
    assert admin.post(f"{url}/solved", json={}).status_code == 400
    admin.post(f"{url}/answer", json={"decision": "Not approved", "answer": "Sorry"})
    assert admin.post(f"{url}/solved", json={}).status_code == 400
    admin.post(f"{url}/answer", json={"decision": "Approved", "answer": "On Monday"})
    assert admin.post(f"{url}/solved", json={}).status_code == 200
    seen = client.post("/api/complaints/track", json={"ticket_id": code}).get_json()["complaint"]
    assert (seen["status"], seen["admin_response"]) == ("Solved", "On Monday")


@pytest.mark.parametrize("old, new", [("Pending", "New"), ("Under Review", "New"), ("Resolved", "Solved"), ("Dismissed", "Not approved")])
def test_complaints_from_before_the_rebuild_still_open(store, admin, send, old, new):
    code = send()
    store.update(code, status=old)
    assert store.get(code)["status"] == listed(admin)[0]["status"] == new


def test_delete_and_unknown_codes(client, admin, send):
    code = send()
    url = f"/api/admin/complaints/{code}"
    assert admin.delete(url).status_code == 200
    assert admin.delete(url).status_code == 404
    assert admin.post(f"{url}/answer", json={"decision": "Approved", "answer": "Yes"}).status_code == 404
    assert admin.post(f"{url}/solved", json={}).status_code == 404
    assert client.post("/api/complaints/track", json={"ticket_id": code}).status_code == 404
    assert listed(admin) == []


def test_export_opens_safely_in_excel(admin, send):
    send(subject="=HYPERLINK(\"http://bad\")", message="ሰላም")
    data = admin.get("/api/admin/export").data
    assert data.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    assert rows[1][6].startswith("'=")
    assert rows[1][7] == "ሰላም"


def test_complaints_survive_a_restart(tmp_path):
    complaint = {"created_at": "now", "student_name": "", "grade_section": "", "contact_info": "",
                 "category": "a", "subject": "b", "message": "c"}
    path = str(tmp_path / "restart.db")
    before = storage.SqliteStore(path)
    code, key = before.add(complaint), before.shared_secret("session_key")
    after = storage.SqliteStore(path)
    assert after.get(code)["message"] == "c"
    assert after.shared_secret("session_key") == key


def test_starts_when_its_own_folder_cannot_be_written(tmp_path, monkeypatch):
    """Vercel: the app folder is read-only. This once took the whole site down."""
    monkeypatch.setattr(storage.tempfile, "gettempdir", lambda: str(tmp_path))
    store = real_open_store("", str(tmp_path / "no" / "such" / "folder" / "complaints.db"))
    assert store.all() == []
    assert store.permanent is False


def test_student_is_told_when_saving_fails(client, web, monkeypatch):
    def broken(*args, **kwargs):
        raise redis.exceptions.ConnectionError("secret-host.upstash.io refused")
    monkeypatch.setattr(web.store, "add", broken)
    response = client.post("/api/complaints", json={"category": "a", "subject": "b", "message": "c"})
    assert response.status_code == 503
    assert "success" not in response.get_json()
    assert "upstash" not in response.get_data(as_text=True)


def test_no_code_is_given_when_the_websites_are_not_connected(client, web, admin, office, store, monkeypatch):
    """Online without Redis a complaint would be lost, so the student must not get a code for it."""
    monkeypatch.setattr(web, "ONLINE", True)
    monkeypatch.setattr(office, "ONLINE", True)
    response = client.post("/api/complaints", json={"category": "a", "subject": "b", "message": "c"})
    page = admin.get("/").get_data(as_text=True)
    if store.permanent:
        assert response.status_code == 201
        assert "not connected" not in page
    else:
        assert response.status_code == 503
        assert "ticket_id" not in response.get_json() and "022 211 8846" in response.get_json()["error"]
        assert store.all() == []
        assert "not connected" in page


def test_name_grade_and_phone_are_optional(client, admin, send):
    page = client.get("/complaint").get_data(as_text=True)
    for field in ("student_name", "grade_section", "contact_info"):
        label = re.search(rf'<label for="{field}">(.*?)</label>', page).group(1)
        assert "(optional)" in label
        assert "required" not in re.search(rf'<input id="{field}"[^>]*>', page).group(0)
    send(student_name="", grade_section="", contact_info="")
    assert admin.get("/api/admin/complaints").get_json()["complaints"][0]["student_name"] == "Anonymous"

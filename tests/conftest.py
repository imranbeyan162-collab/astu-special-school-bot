import os
import tempfile

import fakeredis
import pytest

import storage

# Set before app.py is imported, so the tests never use the real AI key,
# the real Upstash database, the developer's passcode or their complaints.db.
TEST_ADMIN_CODE = "test-only-passcode"
for name in ("GROQ", "GROQ_API_KEY", "GROQ_KEY", "REDIS_URL", "SECRET_KEY", "RENDER", "VERCEL"):
    os.environ[name] = ""
os.environ["ADMIN_CODE"] = TEST_ADMIN_CODE
_scratch = os.path.join(tempfile.mkdtemp(prefix="astu-tests-"), "import.db")
real_open_store = storage.open_store
storage.open_store = lambda redis_url, sqlite_path: storage.SqliteStore(_scratch)


@pytest.fixture(params=["sqlite", "redis"])
def store(request, tmp_path):
    if request.param == "sqlite":
        return storage.SqliteStore(str(tmp_path / "complaints.db"))
    return storage.RedisStore(fakeredis.FakeRedis(decode_responses=True))


@pytest.fixture
def web(store, monkeypatch):
    """The app module, using a fresh empty store."""
    import app as app_module
    monkeypatch.setattr(app_module, "store", store)
    return app_module


@pytest.fixture
def client(web):
    return web.app.test_client()


@pytest.fixture
def admin(web):
    signed_in = web.app.test_client()
    assert signed_in.post("/api/admin/login", json={"code": TEST_ADMIN_CODE}).status_code == 200
    return signed_in


@pytest.fixture
def send(client):
    """Send a complaint and return its code."""
    def _send(**changes):
        body = {"category": "Facilities & Campus", "subject": "Broken window",
                "message": "The window in room 4 is broken."}
        body.update(changes)
        response = client.post("/api/complaints", json=body)
        assert response.status_code == 201, response.get_json()
        return response.get_json()["ticket_id"]
    return _send

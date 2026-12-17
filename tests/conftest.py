import importlib.util
import os
import pathlib
import sys
import tempfile

import fakeredis
import pytest

import storage

# Set before app.py is imported, so the tests never use the real AI key,
# the real Upstash database, the developer's passcode or their complaints.db.
TEST_ADMIN_CODE = "test-only-passcode"
for name in ("GROQ", "GROQ_API_KEY", "GROQ_KEY", "GEMINI_API_KEY", "REDIS_URL", "SECRET_KEY", "RENDER", "VERCEL"):
    os.environ[name] = ""
for name in [n for n in os.environ if n == "KV_URL" or n.endswith(("_REDIS_URL", "_KV_URL"))]:
    del os.environ[name]
os.environ["ADMIN_CODE"] = TEST_ADMIN_CODE
_scratch = os.path.join(tempfile.mkdtemp(prefix="astu-tests-"), "import.db")
real_open_store = storage.open_store
storage.open_store = lambda redis_url, sqlite_path: storage.SqliteStore(_scratch)


@pytest.fixture(params=["sqlite", "redis"])
def store(request, tmp_path):
    if request.param == "sqlite":
        return storage.SqliteStore(str(tmp_path / "complaints.db"))
    return storage.RedisStore(fakeredis.FakeRedis(decode_responses=True))


def _start_website(site):
    """Load app.py the way one of the two live websites does."""
    os.environ["SITE"] = site
    name = f"{site}_website"
    spec = importlib.util.spec_from_file_location(name, pathlib.Path(__file__).parent.parent / "app.py")
    sys.modules[name] = module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


STUDENT, ADMIN = _start_website("student"), _start_website("admin")


@pytest.fixture
def web(store, monkeypatch):
    """The student website, using a fresh empty store."""
    monkeypatch.setattr(STUDENT, "store", store)
    STUDENT.last_known.update(information=None, ask_again_at=0)
    return STUDENT


@pytest.fixture
def office(store, monkeypatch):
    """The admin website, connected to the same store."""
    monkeypatch.setattr(ADMIN, "store", store)
    return ADMIN


@pytest.fixture
def client(web):
    return web.app.test_client()


@pytest.fixture
def stranger(office):
    """Someone who opens the admin website without signing in."""
    return office.app.test_client()


@pytest.fixture
def admin(office):
    signed_in = office.app.test_client()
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

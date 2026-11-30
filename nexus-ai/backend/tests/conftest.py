import os, time, tempfile
os.environ["NEXUS_FORCE_MEMORY_DB"] = "true"
os.environ["ALLOW_FAULT_INJECTION"] = "true"
os.environ["AGENT_STEP_DELAY"] = "0"
os.environ["REPORT_DIR"] = tempfile.mkdtemp()
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["JWT_SECRET"] = "test-secret"
import pytest
from fastapi.testclient import TestClient
from app import runtime
from app.main import app


@pytest.fixture()
def client():
    with TestClient(app) as c:  # lifespan re-initialises a fresh in-memory store
        yield c


def login(client, who="coordinator"):
    r = client.post("/api/auth/login", json={"email": f"{who}@nexus.local", "password": "Nexus@2026"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


@pytest.fixture()
def coord(client):
    return login(client, "coordinator")


@pytest.fixture()
def loaded(client, coord):
    r = client.post("/api/demo/load", headers=coord)
    assert r.status_code == 200, r.text
    return r.json()


def wait_run(client, headers, run_id, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = client.get(f"/api/runs/{run_id}", headers=headers).json()
        if r["status"] in ("completed", "failed", "partial", "needs_input"):
            return r
        time.sleep(0.1)
    raise AssertionError("run timed out")

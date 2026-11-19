from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from src.api.deps import get_db
from src.api.routers.approvals import get_approval_service
from src.main import app
from src.persona_agent.approvals import ApprovalService
from src.publisher.base import ThreadsApiError
from src.publisher.service import PublisherService
from tests.persona_agent.fakes import FixedClock, make_persona
from tests.publisher.fakes import FakePublisher

NOW = datetime(2026, 11, 19, 5, tzinfo=timezone.utc)


@pytest.fixture
def fake():
    return FakePublisher()


@pytest.fixture
def svc(db, fake):
    clock = FixedClock(NOW)
    return ApprovalService(db, PublisherService(db, publisher_factory=lambda a: fake, now=clock.now), now=clock.now)


@pytest.fixture
def client(db, svc):
    def _db():
        yield db
    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_approval_service] = lambda: svc
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_approve_endpoint(client, db, svc, fake):
    item = svc.enqueue(make_persona(db), kind="post", text="gốc", reason="affiliate")
    r = client.post(f"/api/v1/approvals/{item.id}/approve", json={"edited_text": "đã sửa"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "approved" and r.json()["result_post_id"] == "P1"
    assert fake.calls[-1] == ("publish_text", "đã sửa", None)


def test_approve_without_body(client, db, svc, fake):
    item = svc.enqueue(make_persona(db), kind="post", text="gốc", reason="affiliate")
    assert client.post(f"/api/v1/approvals/{item.id}/approve").status_code == 200
    assert fake.calls[-1][1] == "gốc"


def test_approve_twice_409(client, db, svc):
    item = svc.enqueue(make_persona(db), kind="post", text="t", reason="affiliate")
    assert client.post(f"/api/v1/approvals/{item.id}/approve", json={}).status_code == 200
    assert client.post(f"/api/v1/approvals/{item.id}/approve", json={}).status_code == 409
    assert client.post("/api/v1/approvals/999/approve", json={}).status_code == 404


def test_approve_meta_error_returns_failed(client, db, svc, fake):
    item = svc.enqueue(make_persona(db), kind="post", text="t", reason="affiliate")
    fake.raise_on["publish_text"] = ThreadsApiError(100, "bad")
    r = client.post(f"/api/v1/approvals/{item.id}/approve", json={})
    assert r.status_code == 200 and r.json()["status"] == "failed" and "bad" in r.json()["error"]


def test_reject_endpoint(client, db, svc, fake):
    item = svc.enqueue(make_persona(db), kind="post", text="t", reason="affiliate")
    r = client.post(f"/api/v1/approvals/{item.id}/reject")
    assert r.status_code == 200 and r.json()["status"] == "rejected" and fake.calls == []
    assert client.post(f"/api/v1/approvals/{item.id}/reject").status_code == 409


def test_list_approvals_filter(client, db, svc):
    p1, p2 = make_persona(db, "a"), make_persona(db, "b")
    i1 = svc.enqueue(p1, kind="post", text="1", reason="affiliate")
    svc.enqueue(p2, kind="post", text="2", reason="affiliate")
    i3 = svc.enqueue(p1, kind="post", text="3", reason="affiliate")
    svc.reject(i3.id)
    assert [x["id"] for x in client.get("/api/v1/approvals", params={"persona_id": p1.id}).json()] == [i1.id]
    assert [x["text"] for x in client.get("/api/v1/approvals").json()] == ["1", "2"]
    assert [x["id"] for x in client.get("/api/v1/approvals", params={"status": "rejected"}).json()] == [i3.id]


def test_approve_expired_persists_expired_status(db, svc):
    """get_db thật rollback khi có exception — trạng thái expired vẫn phải được lưu."""
    from src.models import ApprovalItem

    item = svc.enqueue(make_persona(db), kind="post", text="t", reason="affiliate")
    item.expires_at = datetime(2026, 11, 18, tzinfo=timezone.utc)
    db.commit()

    def _db():
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_approval_service] = lambda: svc
    try:
        r = TestClient(app).post(f"/api/v1/approvals/{item.id}/approve", json={})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 409
    db.expire_all()
    assert db.get(ApprovalItem, item.id).status == "expired"

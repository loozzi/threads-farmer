from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from src.api.deps import get_db
from src.main import app
from src.models import Account, PersonaNotesHistory, Product
from src.persona_agent import memory
from tests.persona_agent.fakes import make_persona

NOW = datetime(2026, 11, 19, 5, tzinfo=timezone.utc)


@pytest.fixture
def client(db):
    def _db():
        yield db
    app.dependency_overrides[get_db] = _db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _account(db, username="mai"):
    acc = Account(username=username, access_token="SECRET_TKN", threads_user_id="U9",
                  token_expires_at=NOW + timedelta(days=50))
    db.add(acc)
    db.flush()
    return acc


def _product(db, name="Bình giữ nhiệt"):
    p = Product(name=name, price=100000, commission_rate=0.1, product_url="https://shopee.vn/x")
    db.add(p)
    db.flush()
    return p


def test_create_persona_defaults(client, db):
    acc = _account(db)
    r = client.post("/api/v1/personas", json={"account_id": acc.id, "core_prompt": "Tôi là Mai"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["username"] == "mai" and body["core_prompt"] == "Tôi là Mai"
    assert body["timezone"] == "Asia/Ho_Chi_Minh" and body["active_from"] == "07:00:00"
    assert body["wake_min"] == 20 and body["daily_posts"] == [1, 3] and body["paused"] is False
    assert body["product_ids"] == []


def test_create_duplicate_409(client, db):
    acc = _account(db)
    assert client.post("/api/v1/personas", json={"account_id": acc.id, "core_prompt": "a"}).status_code == 201
    assert client.post("/api/v1/personas", json={"account_id": acc.id, "core_prompt": "b"}).status_code == 409


def test_create_unknown_account_404(client):
    assert client.post("/api/v1/personas", json={"account_id": 999, "core_prompt": "a"}).status_code == 404


@pytest.mark.parametrize("patch", [
    {"wake_min": 100, "wake_max": 10},
    {"wake_max": 5},  # nhỏ hơn wake_min hiện tại (20)
    {"timezone": "Mars/X"},
    {"reflect_hour": 24},
    {"max_steps": 0},
    {"wake_min": 0},
    {"daily_posts": [3, 1]},
    {"daily_replies": [1]},
    {"daily_comments": [-1, 2]},
    {"gap_min": 50, "gap_max": 10},
    {"self_notes": "x" * 2001},
])
def test_patch_validation_422(client, db, patch):
    p = make_persona(db)
    r = client.patch(f"/api/v1/personas/{p.id}", json=patch)
    assert r.status_code == 422, r.text
    assert p.wake_min == 20


def test_create_validation_422(client, db):
    acc = _account(db)
    r = client.post("/api/v1/personas", json={"account_id": acc.id, "core_prompt": "a", "timezone": "Mars/X"})
    assert r.status_code == 422


def test_patch_updates_fields(client, db):
    p = make_persona(db)
    r = client.patch(f"/api/v1/personas/{p.id}", json={"wake_max": 120, "niche_keywords": ["sách"],
                                                       "active_to": "22:30:00"})
    assert r.status_code == 200, r.text
    assert p.wake_max == 120 and p.niche_keywords == ["sách"] and r.json()["active_to"] == "22:30:00"


def test_patch_self_notes_writes_history(client, db):
    p = make_persona(db, self_notes="cũ")
    r = client.patch(f"/api/v1/personas/{p.id}", json={"self_notes": "mới"})
    assert r.status_code == 200 and p.self_notes == "mới"
    hist = client.get(f"/api/v1/personas/{p.id}/notes-history").json()
    assert [(h["notes"], h["source"]) for h in hist] == [("cũ", "user")]


def test_resume_clears_reason(client, db):
    p = make_persona(db)
    memory.pause_persona(db, p, "AuthExpired")
    r = client.patch(f"/api/v1/personas/{p.id}", json={"paused": False})
    assert r.status_code == 200
    assert p.paused is False and p.pause_reason is None
    client.patch(f"/api/v1/personas/{p.id}", json={"paused": True})
    assert p.paused is True


def test_set_products(client, db):
    p = make_persona(db)
    a, b = _product(db, "A"), _product(db, "B")
    r = client.put(f"/api/v1/personas/{p.id}/products", json={"product_ids": [a.id, b.id]})
    assert r.status_code == 200 and sorted(r.json()["product_ids"]) == sorted([a.id, b.id])
    r = client.put(f"/api/v1/personas/{p.id}/products", json={"product_ids": [b.id]})
    assert r.json()["product_ids"] == [b.id]
    assert client.put(f"/api/v1/personas/{p.id}/products", json={"product_ids": [999]}).status_code == 404
    assert [x.id for x in p.products] == [b.id]


def test_revert_notes(client, db):
    p = make_persona(db, self_notes="v1")
    memory.set_self_notes(db, p, "v2", "agent", NOW)
    h = db.query(PersonaNotesHistory).one()
    r = client.post(f"/api/v1/personas/{p.id}/notes-history/{h.id}/revert")
    assert r.status_code == 200 and r.json()["self_notes"] == "v1"
    other = make_persona(db, "p2")
    assert client.post(f"/api/v1/personas/{other.id}/notes-history/{h.id}/revert").status_code == 404


def test_actions_filter_kind(client, db):
    p = make_persona(db)
    memory.record_action(db, p.id, "wake", now=NOW - timedelta(hours=2))
    memory.record_action(db, p.id, "post", now=NOW - timedelta(hours=1), text="a")
    memory.record_action(db, p.id, "post", now=NOW, text="b")
    r = client.get(f"/api/v1/personas/{p.id}/actions", params={"kind": "post"})
    assert [a["text"] for a in r.json()] == ["b", "a"]
    r = client.get(f"/api/v1/personas/{p.id}/actions",
                   params={"since": (NOW - timedelta(minutes=90)).isoformat(), "limit": 1})
    assert [a["text"] for a in r.json()] == ["b"]
    assert client.get(f"/api/v1/personas/{p.id}/actions", params={"limit": 201}).status_code == 422


def test_persona_out_has_no_token(client, db):
    p = make_persona(db)
    for r in (client.get("/api/v1/personas"), client.get(f"/api/v1/personas/{p.id}")):
        assert r.status_code == 200 and "SECRET_TKN" not in r.text and "access_token" not in r.text


def test_get_and_delete(client, db):
    p = make_persona(db)
    assert client.get(f"/api/v1/personas/{p.id}").json()["username"] == "p1"
    assert client.delete(f"/api/v1/personas/{p.id}").status_code == 204
    assert client.get(f"/api/v1/personas/{p.id}").status_code == 404
    assert client.patch("/api/v1/personas/999", json={}).status_code == 404

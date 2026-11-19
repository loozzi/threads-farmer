from src.api.schemas.account import AccountResponse
from src.models.account import Account


def test_account_response_hides_token(db):
    acc = Account(username="a", access_token="SECRET")
    db.add(acc)
    db.flush()
    resp = AccountResponse.model_validate(acc)
    assert "SECRET" not in resp.model_dump_json()
    assert resp.has_token is True
    assert resp.backend == "official"


def test_account_response_without_token(db):
    acc = Account(username="b")
    db.add(acc)
    db.flush()
    assert AccountResponse.model_validate(acc).has_token is False

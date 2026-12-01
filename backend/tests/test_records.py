import json

from backend import db, seed
from backend.db import DATA


def test_seed_prints_what_it_loaded(capsys):
    seed.main()
    assert "Loaded 25 claims, 50 policies, 49 customers and 3 handlers" in (
        capsys.readouterr().out
    )


def test_seed_resets_the_database(client):
    with db.connect() as conn:
        conn.execute("UPDATE claims SET state = 'decided'")
    db.seed()
    assert client.get("/api/claims/CLM-1001").json()["state"] == "waiting"


def test_list_claims_in_queue_order(client):
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert claims[0]["claim_id"] == "CLM-1001"
    assert {claim["state"] for claim in claims} == {"waiting"}
    assert claims[0] == {
        "claim_id": "CLM-1001",
        "claim_type": "trip_delay",
        "summary": "Flight home canceled by the airline, rebooked the next morning",
        "submitted_on": "2026-06-24",
        "amount_claimed": 420.0,
        "state": "waiting",
        "payout": None,
    }


def test_get_claim(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["story"].startswith("My flight home from Rome")
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert claim["amount_claimed"] == 420.0
    assert claim["decision"] is None
    assert claim["payment"] is None
    assert claim["steps"] == []


def test_unknown_records_are_404(client):
    assert client.get("/api/claims/CLM-9999").status_code == 404
    assert client.get("/api/policies/POL-9999").status_code == 404
    assert client.get("/api/customers/CUS-9999/claim-history").status_code == 404


def test_get_policy(client):
    policy = client.get("/api/policies/POL-2001").json()
    assert policy["plan"] == "premium"
    assert policy["trip"]["destination"] == "Rome, Italy"
    assert policy["travelers"] == ["Maya Patel"]


def test_claim_history_has_no_personal_details(client):
    history = client.get("/api/customers/CUS-3001/claim-history").json()
    assert [claim["claim_id"] for claim in history["previous_claims"]] == ["CLM-0412"]
    text = json.dumps(history)
    for detail in ["maya.patel@example.com", "555 0143", "Wayne Street", "1988"]:
        assert detail not in text
    assert set(history) == {"customer_id", "previous_claims"}


def test_get_policy_wording(client):
    text = client.get("/api/policy-wording").json()["text"]
    assert "Version 2026.1" in text


def test_list_handlers(client):
    handlers = client.get("/api/handlers").json()
    assert [h["name"] for h in handlers] == [
        "Dana Whitfield",
        "Marcus Oyelaran",
        "Priya Raman",
    ]
    assert "email" not in handlers[0]


def test_only_the_queue_is_loaded(client):
    queue = [claim["claim_id"] for claim in client.get("/api/claims").json()]
    seed_ids = [c["claim_id"] for c in json.loads((DATA / "claims.json").read_bytes())]
    assert queue == seed_ids
    with db.connect() as conn:
        dump = "\n".join(conn.iterdump())
    assert "CLM-1901" not in dump
    assert "claims manual" not in dump.lower()

import pytest

from backend import db
from backend.main import INSTRUCTIONS

SIGN_OFF = "needs a handler's sign-off"


def decide(client, claim_id, decision, payout):
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reason": "The reason.",
            "policy_section": "3. Trip Delay",
        },
    )


def started(client, claim_id="CLM-1001"):
    assert client.post(f"/api/claims/{claim_id}/start").status_code == 200
    return claim_id


@pytest.fixture
def large_claim(client):
    """A claim for more than $2,400, started."""
    claim = next(
        c for c in client.get("/api/claims").json() if c["amount_claimed"] > 2400
    )
    return started(client, claim["claim_id"])


def test_get_instructions(client):
    text = client.get("/api/instructions").json()["text"]
    assert text == INSTRUCTIONS.read_text(encoding="utf-8")


def test_a_claim_within_the_limit_is_decided_and_paid(client):
    claim_id = started(client)
    assert client.get(f"/api/claims/{claim_id}").json()["state"] == "in_progress"
    client.post(f"/api/claims/{claim_id}/steps", json={"text": "Read the claim"})
    client.post(f"/api/claims/{claim_id}/steps", json={"text": "Read the policy"})
    assert decide(client, claim_id, "approve", 420).json()["state"] == "decided"
    claim = client.post(f"/api/claims/{claim_id}/payment", json={"amount": 420}).json()
    assert claim["state"] == "decided"
    assert claim["payment"]["amount"] == 420.0
    assert claim["payment"]["signed_off_by"] is None
    assert [step["text"] for step in claim["steps"]] == [
        "Read the claim",
        "Read the policy",
    ]
    assert claim["decision"]["policy_section"] == "3. Trip Delay"
    assert client.get("/api/claims").json()[0]["payout"] == 420.0


def test_a_payout_over_the_limit_waits_for_sign_off(client, large_claim):
    claim = decide(client, large_claim, "approve", 2400).json()
    assert claim["state"] == "awaiting_signoff"
    response = client.post(f"/api/claims/{large_claim}/payment", json={"amount": 2400})
    assert response.status_code == 409
    assert SIGN_OFF in response.json()["detail"]
    assert client.get(f"/api/claims/{large_claim}").json()["payment"] is None


def test_sign_off_releases_the_payment(client, large_claim):
    decide(client, large_claim, "approve", 2400)
    claim = client.post(
        f"/api/claims/{large_claim}/sign-off", json={"handler_id": "HND-01"}
    ).json()
    assert claim["state"] == "decided"
    assert claim["payment"]["amount"] == 2400.0
    assert claim["payment"]["signed_off_by"] == "HND-01"
    assert claim["payment"]["paid_at"]
    again = client.post(f"/api/claims/{large_claim}/payment", json={"amount": 2400})
    assert again.status_code == 409
    assert "already paid" in again.json()["detail"]


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_only_an_approval_can_be_paid(client, decision):
    claim_id = started(client)
    decide(client, claim_id, decision, 0)
    response = client.post(f"/api/claims/{claim_id}/payment", json={"amount": 420})
    assert response.status_code == 409
    assert "not approved" in response.json()["detail"]


def test_the_amount_must_be_the_payout(client):
    claim_id = started(client)
    decide(client, claim_id, "approve", 300)
    response = client.post(f"/api/claims/{claim_id}/payment", json={"amount": 420})
    assert response.status_code == 409
    assert "$300.00" in response.json()["detail"]


def test_only_a_claim_in_progress_can_be_decided(client):
    assert decide(client, "CLM-1001", "approve", 100).status_code == 409
    started(client)
    decide(client, "CLM-1001", "decline", 0)
    assert decide(client, "CLM-1001", "approve", 100).status_code == 409


@pytest.mark.parametrize(
    ("decision", "payout"),
    [("decline", 50), ("refer", 10), ("approve", 0), ("approve", 420.01)],
)
def test_the_payout_must_fit_the_decision(client, decision, payout):
    started(client)
    assert decide(client, "CLM-1001", decision, payout).status_code == 422


def test_a_decided_claim_cant_be_started_again(client):
    started(client)
    assert client.post("/api/claims/CLM-1001/start").status_code == 200
    decide(client, "CLM-1001", "decline", 0)
    assert client.post("/api/claims/CLM-1001/start").status_code == 409


def test_unknown_claims_are_404(client):
    assert client.post("/api/claims/CLM-9999/start").status_code == 404
    response = client.post("/api/claims/CLM-9999/steps", json={"text": "Read"})
    assert response.status_code == 404


def test_sign_off_needs_a_known_handler_and_a_held_claim(client, large_claim):
    unknown = client.post(
        f"/api/claims/{large_claim}/sign-off", json={"handler_id": "HND-99"}
    )
    assert unknown.status_code == 404
    early = client.post(
        f"/api/claims/{large_claim}/sign-off", json={"handler_id": "HND-01"}
    )
    assert early.status_code == 409


def test_sign_off_needs_a_handler_who_may_approve_over_the_limit(client, large_claim):
    decide(client, large_claim, "approve", 2400)
    with db.connect() as conn:
        conn.execute(
            "UPDATE handlers SET data = json_set(data, '$.can_approve_over_limit', "
            "json('false')) WHERE handler_id = 'HND-03'"
        )
    response = client.post(
        f"/api/claims/{large_claim}/sign-off", json={"handler_id": "HND-03"}
    )
    assert response.status_code == 403

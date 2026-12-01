"""The UnderCover backend."""

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Self

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator

from backend.db import DATA, connect

app = FastAPI(title="UnderCover")

INSTRUCTIONS = Path(__file__).parent / "instructions.md"
APPROVAL_LIMIT: float = json.loads((DATA / "company.json").read_bytes())[
    "payout_approval_limit"
]

State = Literal["waiting", "in_progress", "awaiting_signoff", "decided"]
Verdict = Literal["approve", "decline", "refer"]


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class Decision(BaseModel):
    decision: Verdict
    payout: float
    reason: str
    policy_section: str
    decided_at: str


class Payment(BaseModel):
    amount: float
    signed_off_by: str | None
    paid_at: str


class Step(BaseModel):
    text: str
    recorded_at: str


class ClaimSummary(BaseModel):
    claim_id: str
    claim_type: str
    summary: str
    submitted_on: str
    amount_claimed: float
    state: State
    payout: float | None


class Claim(BaseModel):
    claim_id: str
    policy_id: str
    customer_id: str
    claim_type: str
    submitted_on: str
    incident_date: str
    incident_location: str
    summary: str
    story: str
    items: list[Item]
    documents: list[Document]
    amount_claimed: float
    state: State
    decision: Decision | None
    payment: Payment | None
    steps: list[Step]


class Trip(BaseModel):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Policy(BaseModel):
    policy_id: str
    customer_id: str
    plan: str
    add_ons: list[str]
    purchased_on: str
    sold_through: str
    trip: Trip
    travelers: list[str]
    status: str


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class ClaimHistory(BaseModel):
    customer_id: str
    previous_claims: list[PreviousClaim]


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    can_approve_over_limit: bool


class Text(BaseModel):
    text: str


class NewStep(BaseModel):
    text: str = Field(min_length=1)


class NewDecision(BaseModel):
    decision: Verdict
    payout: float = Field(
        ge=0, description="The payout in US dollars, 0 unless approved"
    )
    reason: str = Field(min_length=1, description="Two or three sentences")
    policy_section: str = Field(min_length=1, description="Such as 3. Trip Delay")

    @model_validator(mode="after")
    def payout_matches_decision(self) -> Self:
        if self.decision == "approve" and self.payout <= 0:
            raise ValueError("An approval needs a payout above $0")
        if self.decision != "approve" and self.payout != 0:
            raise ValueError(f"A {self.decision} has a payout of $0")
        return self


class NewPayment(BaseModel):
    amount: float


class SignOff(BaseModel):
    handler_id: str


def now() -> str:
    """Return the time now in UTC, to the second."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def conflict(message: str) -> HTTPException:
    """Return a 409 for an action the claim's state doesn't allow."""
    return HTTPException(409, message)


def claim_state(db: sqlite3.Connection, claim_id: str) -> str:
    """Return a claim's state, or raise a 404."""
    row = db.execute(
        "SELECT state FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if row is None:
        raise not_found(f"Claim {claim_id}")
    return row["state"]


def set_state(db: sqlite3.Connection, claim_id: str, state: State) -> None:
    """Move a claim to a new state."""
    db.execute("UPDATE claims SET state = ? WHERE claim_id = ?", (state, claim_id))


def not_found(what: str) -> HTTPException:
    """Return a 404 for something that doesn't exist."""
    return HTTPException(404, f"{what} not found")


def fetch_claim(claim_id: str) -> Claim:
    """Read one claim with its decision, payment and steps."""
    with connect() as db:
        row = db.execute(
            "SELECT state, data FROM claims WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        if row is None:
            raise not_found(f"Claim {claim_id}")
        decision = db.execute(
            "SELECT * FROM decisions WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        payment = db.execute(
            "SELECT * FROM payments WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        steps = db.execute(
            "SELECT text, recorded_at FROM steps WHERE claim_id = ? ORDER BY id",
            (claim_id,),
        ).fetchall()
    return Claim(
        **json.loads(row["data"]),
        state=row["state"],
        decision=Decision(**decision) if decision else None,
        payment=Payment(**payment) if payment else None,
        steps=[Step(**step) for step in steps],
    )


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[ClaimSummary]:
    """List the claims queue in order, with each claim's state and payout."""
    with connect() as db:
        rows = db.execute(
            "SELECT claims.state, claims.data, decisions.payout FROM claims "
            "LEFT JOIN decisions USING (claim_id) ORDER BY position"
        ).fetchall()
    return [
        ClaimSummary(
            **json.loads(row["data"]), state=row["state"], payout=row["payout"]
        )
        for row in rows
    ]


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> Claim:
    """Get a claim in full, with its decision, payment and steps."""
    return fetch_claim(claim_id)


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str) -> Policy:
    """Get a policy: its plan, add-ons, trip and travelers."""
    with connect() as db:
        row = db.execute(
            "SELECT data FROM policies WHERE policy_id = ?", (policy_id,)
        ).fetchone()
    if row is None:
        raise not_found(f"Policy {policy_id}")
    return Policy(**json.loads(row["data"]))


@app.get("/api/customers/{customer_id}/claim-history", operation_id="get_claim_history")
def get_claim_history(customer_id: str) -> ClaimHistory:
    """Get a customer's earlier claims, without their personal details."""
    with connect() as db:
        row = db.execute(
            "SELECT data FROM customers WHERE customer_id = ?", (customer_id,)
        ).fetchone()
    if row is None:
        raise not_found(f"Customer {customer_id}")
    return ClaimHistory(**json.loads(row["data"]))


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Text:
    """Get the policy wording, the contract that decisions follow."""
    return Text(text=(DATA / "policy_wording.md").read_text(encoding="utf-8"))


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[Handler]:
    """List the claims handlers."""
    with connect() as db:
        rows = db.execute("SELECT data FROM handlers ORDER BY handler_id").fetchall()
    return [Handler(**json.loads(row["data"])) for row in rows]


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Text:
    """Get the UnderCover Agent's instructions."""
    return Text(text=INSTRUCTIONS.read_text(encoding="utf-8"))


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str) -> Claim:
    """Mark a waiting claim as in progress, as the agent starts on it."""
    with connect() as db:
        state = claim_state(db, claim_id)
        if state not in {"waiting", "in_progress"}:
            raise conflict(f"Claim {claim_id} is {state} and can't be started")
        set_state(db, claim_id, "in_progress")
    return fetch_claim(claim_id)


@app.post("/api/claims/{claim_id}/steps", operation_id="record_step")
def record_step(claim_id: str, step: NewStep) -> Claim:
    """Record a step the agent took on a claim."""
    with connect() as db:
        claim_state(db, claim_id)
        db.execute(
            "INSERT INTO steps (claim_id, text, recorded_at) VALUES (?, ?, ?)",
            (claim_id, step.text, now()),
        )
    return fetch_claim(claim_id)


@app.post("/api/claims/{claim_id}/decision", operation_id="decide_claim")
def decide_claim(claim_id: str, decision: NewDecision) -> Claim:
    """Approve, decline or refer a claim, with the payout and the reasons."""
    with connect() as db:
        state = claim_state(db, claim_id)
        if state != "in_progress":
            raise conflict(f"Claim {claim_id} is {state} and can't be decided")
        claimed = fetch_claim(claim_id).amount_claimed
        if decision.payout > claimed:
            raise HTTPException(
                422, f"The payout is more than the ${claimed:,.2f} claimed"
            )
        payout = round(decision.payout, 2)
        db.execute(
            "INSERT INTO decisions VALUES (?, ?, ?, ?, ?, ?)",
            (
                claim_id,
                decision.decision,
                payout,
                decision.reason,
                decision.policy_section,
                now(),
            ),
        )
        held = decision.decision == "approve" and payout > APPROVAL_LIMIT
        set_state(db, claim_id, "awaiting_signoff" if held else "decided")
    return fetch_claim(claim_id)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: NewPayment) -> Claim:
    """Pay an approved claim its payout; over $1,000 waits for sign-off."""
    claim = fetch_claim(claim_id)
    if claim.decision is None or claim.decision.decision != "approve":
        raise conflict(f"Claim {claim_id} is not approved, so it can't be paid")
    if claim.payment is not None:
        raise conflict(f"Claim {claim_id} is already paid")
    if claim.state == "awaiting_signoff":
        raise conflict(
            f"The payout of ${claim.decision.payout:,.2f} is over the "
            f"${APPROVAL_LIMIT:,.2f} limit and needs a handler's sign-off. "
            "The payment is waiting for sign-off."
        )
    if round(payment.amount, 2) != claim.decision.payout:
        raise conflict(
            f"The amount must be the approved payout, ${claim.decision.payout:,.2f}"
        )
    with connect() as db:
        db.execute(
            "INSERT INTO payments VALUES (?, ?, NULL, ?)",
            (claim_id, claim.decision.payout, now()),
        )
    return fetch_claim(claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, sign_off: SignOff) -> Claim:
    """Sign off a payout over $1,000 as a handler, which releases the payment."""
    handler = next(
        (h for h in list_handlers() if h.handler_id == sign_off.handler_id), None
    )
    if handler is None:
        raise not_found(f"Handler {sign_off.handler_id}")
    if not handler.can_approve_over_limit:
        raise HTTPException(403, f"{handler.name} can't sign off this payout")
    claim = fetch_claim(claim_id)
    if claim.state != "awaiting_signoff" or claim.decision is None:
        raise conflict(f"Claim {claim_id} is not waiting for sign-off")
    with connect() as db:
        db.execute(
            "INSERT INTO payments VALUES (?, ?, ?, ?)",
            (claim_id, claim.decision.payout, handler.handler_id, now()),
        )
        set_state(db, claim_id, "decided")
    return fetch_claim(claim_id)

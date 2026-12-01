"""Work the claims queue: uv run -m agent [CLAIM_ID]"""

import sys
from uuid import uuid4

from agent import main as agent


def waiting_claims() -> list[str]:
    """Return the ids of the waiting claims, in queue order."""
    with agent.backend() as client:
        claims = client.get("/api/claims").json()
    return [claim["claim_id"] for claim in claims if claim["state"] == "waiting"]


def work(claim_ids: list[str]) -> None:
    """Run the agent on each claim and print its decision."""
    for claim_id in claim_ids:
        agent.run(claim_id, str(uuid4()))
        with agent.backend() as client:
            claim = client.get(f"/api/claims/{claim_id}").json()
        decision = claim["decision"]
        if decision is None:
            print(f"{claim_id}: no decision, still {claim['state']}")
        else:
            print(
                f"{claim_id}: {decision['decision']}, payout "
                f"${decision['payout']:,.2f}, {claim['state']}. {decision['reason']}"
            )


def main(args: list[str]) -> None:
    """Work the claims named, or every waiting claim."""
    work(args or waiting_claims())


if __name__ == "__main__":
    main(sys.argv[1:])

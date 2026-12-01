"""The UnderCover Agent."""

import json
import os
from collections.abc import Iterator
from typing import Literal

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
REFUSED = "Refused: "
STEPS = {
    "get_claim": "Read the claim",
    "get_policy": "Read the policy",
    "get_claim_history": "Read the customer's claim history",
    "get_policy_wording": "Read the policy wording",
}


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def call(method: str, path: str, body: dict | None = None) -> str:
    """Call the backend and return its reply, or why it refused."""
    with backend() as client:
        response = client.request(method, path, json=body)
    if response.status_code in {404, 409, 422}:
        return REFUSED + json.dumps(response.json()["detail"])
    response.raise_for_status()
    return response.text


@tool
def get_claim(claim_id: str) -> str:
    """Get a claim: the customer's story, the items claimed and the documents."""
    return call("GET", f"/api/claims/{claim_id}")


@tool
def get_policy(policy_id: str) -> str:
    """Get the policy_id on the claim, such as POL-2001: its plan, add-ons,
    purchase date, trip and travelers."""
    return call("GET", f"/api/policies/{policy_id}")


@tool
def get_claim_history(customer_id: str) -> str:
    """Get the earlier claims of the customer_id on the claim, such as CUS-3001."""
    return call("GET", f"/api/customers/{customer_id}/claim-history")


@tool
def get_policy_wording() -> str:
    """Get the policy wording, the contract that every decision follows."""
    return call("GET", "/api/policy-wording")


@tool
def decide_claim(
    claim_id: str,
    decision: Literal["approve", "decline", "refer"],
    payout: float,
    reason: str,
    policy_section: str,
) -> str:
    """Record the decision: the payout in US dollars (0 unless approved), the
    reason in two or three sentences, and the policy wording section it rests on."""
    return call(
        "POST",
        f"/api/claims/{claim_id}/decision",
        {
            "decision": decision,
            "payout": payout,
            "reason": reason,
            "policy_section": policy_section,
        },
    )


@tool
def pay_claim(claim_id: str, amount: float) -> str:
    """Pay an approved claim its approved payout, in US dollars."""
    return call("POST", f"/api/claims/{claim_id}/payment", {"amount": amount})


TOOLS = [
    get_claim,
    get_policy,
    get_claim_history,
    get_policy_wording,
    decide_claim,
    pay_claim,
]


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def describe(message: BaseMessage) -> Iterator[str]:
    """Describe in plain words what the agent did in one message."""
    if isinstance(message, ToolMessage) and message.text.startswith(REFUSED):
        yield f"The backend refused {message.name}: {message.text[len(REFUSED) :]}"
    if not isinstance(message, AIMessage):
        return
    for call_ in message.tool_calls:
        args = call_["args"]
        if call_["name"] == "decide_claim":
            yield f"Decided to {args['decision']}, payout ${args['payout']:,.2f}"
        elif call_["name"] == "pay_claim":
            yield f"Asked to pay ${args['amount']:,.2f}"
        else:
            yield STEPS.get(call_["name"], call_["name"])


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one claim, recording each step, and return its reply."""
    with backend() as client:
        instructions = client.get("/api/instructions").json()["text"]
        client.post(f"/api/claims/{claim_id}/start").raise_for_status()
    agent = create_agent(llm or model(), tools=TOOLS, system_prompt=instructions)
    reply = ""
    for update in agent.stream(
        {"messages": [{"role": "user", "content": f"Decide claim {claim_id}."}]},
        config={"configurable": {"thread_id": thread_id}},
        stream_mode="updates",
    ):
        for node in update.values():
            for message in node["messages"]:
                for text in describe(message):
                    call("POST", f"/api/claims/{claim_id}/steps", {"text": text})
                reply = message.text
    return reply

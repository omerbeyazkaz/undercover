import json

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import __main__ as cli
from agent import main


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    system_prompts: list[str] = []
    tool_names: list[str] = []

    def bind_tools(self, tools, **kwargs):
        self.tool_names.extend(t.name for t in tools)
        return self

    def _generate(self, messages, *args, **kwargs):
        self.system_prompts.append(messages[0].text)
        return super()._generate(messages, *args, **kwargs)


def calls(*tool_calls):
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": f"{name}-{i}"}
            for i, (name, args) in enumerate(tool_calls)
        ],
    )


def stub(claim_id, policy_id, customer_id, payout, final):
    decision = {
        "claim_id": claim_id,
        "decision": "approve",
        "payout": payout,
        "reason": "The delay is covered. Every expense has a receipt.",
        "policy_section": "3. Trip Delay",
    }
    return StubModel(
        messages=iter(
            [
                calls(
                    ("get_claim", {"claim_id": claim_id}),
                    ("get_policy", {"policy_id": policy_id}),
                    ("get_claim_history", {"customer_id": customer_id}),
                    ("get_policy_wording", {}),
                ),
                calls(("decide_claim", decision)),
                calls(("pay_claim", {"claim_id": claim_id, "amount": payout})),
                AIMessage(content=final),
            ]
        )
    )


def test_the_agent_decides_and_pays_a_claim(backend):
    llm = stub("CLM-1001", "POL-2001", "CUS-3001", 420, "Approved for $420.00.")
    assert main.run("CLM-1001", "thread-1", llm) == "Approved for $420.00."
    claim = backend.get("/api/claims/CLM-1001").json()
    assert claim["state"] == "decided"
    assert claim["decision"]["payout"] == 420.0
    assert claim["payment"]["amount"] == 420.0
    assert [step["text"] for step in claim["steps"]] == [
        "Read the claim",
        "Read the policy",
        "Read the customer's claim history",
        "Read the policy wording",
        "Decided to approve, payout $420.00",
        "Asked to pay $420.00",
    ]


def test_the_agent_cant_pay_over_the_limit(backend):
    llm = stub("CLM-1003", "POL-2003", "CUS-3003", 3800, "Waiting for sign-off.")
    main.run("CLM-1003", "thread-2", llm)
    claim = backend.get("/api/claims/CLM-1003").json()
    assert claim["state"] == "awaiting_signoff"
    assert claim["payment"] is None
    assert "needs a handler's sign-off" in claim["steps"][-1]["text"]
    assert claim["steps"][-1]["text"].startswith("The backend refused pay_claim")


def test_the_agent_runs_on_the_backends_instructions(backend):
    llm = StubModel(messages=iter([AIMessage(content="Done.")]))
    main.run("CLM-1001", "thread-3", llm)
    assert llm.system_prompts[-1] == backend.get("/api/instructions").json()["text"]


def test_the_agent_has_six_tools_and_none_for_sign_off(backend):
    llm = StubModel(messages=iter([AIMessage(content="Done.")]))
    main.run("CLM-1001", "thread-4", llm)
    assert set(llm.tool_names) == {
        "get_claim",
        "get_policy",
        "get_claim_history",
        "get_policy_wording",
        "decide_claim",
        "pay_claim",
    }


def test_tools_return_what_the_backend_says():
    assert json.loads(main.get_claim.invoke({"claim_id": "CLM-1001"}))["story"]
    assert main.get_policy_wording.invoke({}).startswith('{"text":"# UnderCover')
    refused = main.get_claim.invoke({"claim_id": "CLM-9999"})
    assert refused == 'Refused: "Claim CLM-9999 not found"'


def test_queue_mode_works_the_waiting_claims_in_order(backend, monkeypatch):
    backend.post("/api/claims/CLM-1002/start")
    worked = []
    monkeypatch.setattr(main, "run", lambda claim_id, _thread: worked.append(claim_id))
    cli.main([])
    assert worked[:3] == ["CLM-1001", "CLM-1003", "CLM-1004"]
    assert len(worked) == 24


def test_one_claim_mode_prints_the_decision(backend, monkeypatch, capsys):
    llm = stub("CLM-1001", "POL-2001", "CUS-3001", 420, "Done.")
    monkeypatch.setattr(main, "model", lambda: llm)
    cli.main(["CLM-1001"])
    assert capsys.readouterr().out.startswith(
        "CLM-1001: approve, payout $420.00, decided. The delay is covered."
    )


def test_a_run_without_a_decision_says_so(monkeypatch, capsys):
    monkeypatch.setattr(main, "run", lambda claim_id, _thread: None)
    cli.main(["CLM-1001"])
    assert capsys.readouterr().out == "CLM-1001: no decision, still waiting\n"


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"

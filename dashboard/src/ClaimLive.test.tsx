import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Claim } from "./api";
import { ClaimPage } from "./ClaimPage";
import { Queue } from "./Queue";
import { claim, claimRoutes, stubApi, summary } from "./testing";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const step = (text: string) => ({
  text,
  recorded_at: "2026-11-28T10:00:00+00:00",
});

const held: Claim = {
  ...claim,
  claim_id: "CLM-1001",
  amount_claimed: 2400,
  state: "awaiting_signoff",
  decision: {
    decision: "approve",
    payout: 2400,
    reason: "The cancellation is covered.",
    policy_section: "2. Trip Cancellation",
    decided_at: "2026-11-28T10:00:00+00:00",
  },
  steps: [step("Read claim CLM-1001")],
};

async function tick(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

it("polls a claim in progress, shows each step and stops once decided", async () => {
  vi.useFakeTimers();
  const versions: Claim[] = [
    { ...claim, state: "in_progress", steps: [step("Read claim CLM-1001")] },
    {
      ...claim,
      state: "in_progress",
      steps: [step("Read claim CLM-1001"), step("Read policy POL-2001")],
    },
    {
      ...claim,
      state: "decided",
      steps: [step("Read claim CLM-1001"), step("Read policy POL-2001")],
    },
  ];
  let calls = 0;
  const fetchMock = stubApi(
    claimRoutes(() => versions[Math.min(calls++, versions.length - 1)]),
  );
  render(<ClaimPage claimId="CLM-1001" />);
  await tick(0);
  expect(screen.getByText("Read claim CLM-1001")).toBeDefined();
  expect(screen.getByText("The agent is working on this claim.")).toBeDefined();
  expect(screen.queryByText("Read policy POL-2001")).toBeNull();

  await tick(2000);
  expect(screen.getByText("Read policy POL-2001")).toBeDefined();
  await tick(2000);
  expect(screen.getByText("Decided")).toBeDefined();
  expect(screen.queryByText("The agent is working on this claim.")).toBeNull();

  const claimCalls = () =>
    fetchMock.mock.calls.filter(([url]) => url === "/api/claims/CLM-1001")
      .length;
  const settled = claimCalls();
  await tick(6000);
  expect(claimCalls()).toBe(settled);
});

it("says when the agent hasn't recorded a step yet", async () => {
  stubApi(claimRoutes(() => ({ ...claim, state: "decided" })));
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText("No steps yet.")).toBeDefined();
});

it("signs off a held payout and shows the payment and the handler", async () => {
  const signed: Claim = {
    ...held,
    state: "decided",
    payment: {
      amount: 2400,
      signed_off_by: "HND-02",
      paid_at: "2026-11-28T11:00:00+00:00",
    },
  };
  const fetchMock = stubApi({
    ...claimRoutes(() => held),
    "POST /api/claims/CLM-1001/sign-off": () => signed,
  });
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText(/is held until a handler/)).toBeDefined();
  const select = await screen.findByRole("combobox", { name: "Handler" });
  fireEvent.change(select, { target: { value: "HND-02" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign off" }));

  expect(await screen.findByText("Marcus Oyelaran")).toBeDefined();
  expect(screen.getByText("Signed off by")).toBeDefined();
  expect(screen.queryByRole("button", { name: "Sign off" })).toBeNull();
  const post = fetchMock.mock.calls.find(([, init]) => init?.method === "POST");
  expect(post?.[1]?.body).toBe(JSON.stringify({ handler_id: "HND-02" }));
});

it("says when a sign-off fails", async () => {
  stubApi(claimRoutes(() => held));
  render(<ClaimPage claimId="CLM-1001" />);
  await screen.findByRole("option", { name: "Dana Whitfield" });
  fireEvent.click(screen.getByRole("button", { name: "Sign off" }));
  expect(
    await screen.findByText(
      "The sign-off didn't go through. Please try again.",
    ),
  ).toBeDefined();
});

it("shows no sign-off control on a declined claim", async () => {
  stubApi(
    claimRoutes(() => ({
      ...claim,
      state: "decided",
      decision: {
        decision: "decline",
        payout: 0,
        reason: "The loss is excluded.",
        policy_section: "8. Exclusions",
        decided_at: "2026-11-28T10:00:00+00:00",
      },
    })),
  );
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText("Declined")).toBeDefined();
  expect(screen.getByText("The loss is excluded.")).toBeDefined();
  expect(screen.queryByRole("button", { name: "Sign off" })).toBeNull();
});

it("polls the queue every five seconds", async () => {
  vi.useFakeTimers();
  let state: Claim["state"] = "waiting";
  stubApi({ "GET /api/claims": () => [{ ...summary, state }] });
  render(<Queue />);
  await tick(0);
  expect(screen.getByRole("cell", { name: "Waiting" })).toBeDefined();
  state = "in_progress";
  await tick(5000);
  expect(screen.getByRole("cell", { name: "In progress" })).toBeDefined();
});

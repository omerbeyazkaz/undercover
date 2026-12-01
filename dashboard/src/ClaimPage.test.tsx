import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Claim } from "./api";
import { ClaimPage } from "./ClaimPage";
import { claim, claimRoutes, stubApi } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the claim in full with its policy and history", async () => {
  stubApi(claimRoutes(() => claim));
  render(<ClaimPage claimId="CLM-1001" />);
  expect(
    await screen.findByText("My flight home from Rome was canceled."),
  ).toBeDefined();
  expect(screen.getByText("Airport hotel")).toBeDefined();
  expect(screen.getByText("Taxis")).toBeDefined();
  expect(screen.getByText("$420.00")).toBeDefined();
  expect(screen.getByText("Hotel receipt")).toBeDefined();
  expect(
    screen.getByText("The agent hasn't decided this claim yet."),
  ).toBeDefined();
  expect(await screen.findByText("Premium")).toBeDefined();
  expect(screen.getByText("Maya Patel")).toBeDefined();
  expect(await screen.findByText("CLM-0412")).toBeDefined();
});

it("shows the decision, its reasons and the payment", async () => {
  const decided: Claim = {
    ...claim,
    state: "decided",
    decision: {
      decision: "approve",
      payout: 420,
      reason: "The delay is covered.",
      policy_section: "3. Trip Delay",
      decided_at: "2026-11-28T10:00:00+00:00",
    },
    payment: {
      amount: 420,
      signed_off_by: null,
      paid_at: "2026-11-28T10:00:00+00:00",
    },
  };
  stubApi(claimRoutes(() => decided));
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText("Approved")).toBeDefined();
  expect(screen.getByText("The delay is covered.")).toBeDefined();
  expect(screen.getByText("3. Trip Delay")).toBeDefined();
  expect(screen.getByText("Paid")).toBeDefined();
  expect(screen.queryByText("Signed off by")).toBeNull();
});

it("shows a customer with no earlier claims", async () => {
  stubApi({
    ...claimRoutes(() => claim),
    "GET /api/customers/CUS-3001/claim-history": () => ({
      customer_id: "CUS-3001",
      previous_claims: [],
    }),
  });
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText("None.")).toBeDefined();
});

it("says when the claim can't load", async () => {
  stubApi({});
  render(<ClaimPage claimId="CLM-9999" />);
  expect(
    await screen.findByText("Couldn't load claim CLM-9999."),
  ).toBeDefined();
});

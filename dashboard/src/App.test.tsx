import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { ClaimSummary } from "./api";
import { claimRoutes, claim, stubApi, summary } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

const queue: ClaimSummary[] = [
  summary,
  {
    ...summary,
    claim_id: "CLM-1002",
    state: "awaiting_signoff",
    amount_claimed: 1150,
    payout: 1100,
  },
  { ...summary, claim_id: "CLM-1003", state: "decided", payout: 0 },
];

it("shows the queue with each claim's state and the counts", async () => {
  stubApi({ "GET /api/claims": () => queue });
  render(<App />);
  expect(await screen.findByRole("link", { name: "CLM-1002" })).toBeDefined();
  const rows = screen.getAllByRole("row");
  expect(rows).toHaveLength(4);
  expect(within(rows[2]).getByText("Waiting for sign-off")).toBeDefined();
  expect(within(rows[2]).getByText("$1,100.00")).toBeDefined();
  expect(within(rows[1]).getByText("Trip delay")).toBeDefined();
  const counts = within(screen.getByRole("list", { name: "Claims by state" }));
  expect(counts.getAllByRole("listitem").map((li) => li.textContent)).toEqual([
    "1Waiting",
    "0In progress",
    "1Waiting for sign-off",
    "1Decided",
  ]);
});

it("says when the queue can't load", async () => {
  stubApi({});
  render(<App />);
  expect(await screen.findByText("Couldn't load the queue.")).toBeDefined();
});

it("opens a claim from its link", async () => {
  stubApi({ "GET /api/claims": () => queue, ...claimRoutes(() => claim) });
  render(<App />);
  (await screen.findByRole("link", { name: "CLM-1001" })).click();
  expect(
    await screen.findByText("My flight home from Rome was canceled."),
  ).toBeDefined();
});

it("shows the agent's instructions read only", async () => {
  stubApi({
    "GET /api/instructions": () => ({ text: "You are the UnderCover Agent." }),
  });
  window.location.hash = "#/instructions";
  render(<App />);
  expect(
    await screen.findByText("You are the UnderCover Agent."),
  ).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(
    screen
      .getByRole("link", { name: "Instructions" })
      .getAttribute("aria-current"),
  ).toBe("page");
});

it("says when the instructions can't load", async () => {
  stubApi({});
  window.location.hash = "#/instructions";
  render(<App />);
  expect(
    await screen.findByText("Couldn't load the instructions."),
  ).toBeDefined();
});

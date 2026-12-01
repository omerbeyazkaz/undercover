import { vi } from "vitest";
import type { Claim, ClaimHistory, ClaimSummary, Handler, Policy } from "./api";

/** Stub fetch so that each "METHOD /api/path" answers with its body. */
export function stubApi(routes: Partial<Record<string, () => unknown>>) {
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    const route = routes[`${init?.method ?? "GET"} ${url}`];
    return Promise.resolve(
      route
        ? new Response(JSON.stringify(route()))
        : new Response("{}", { status: 404 }),
    );
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export const summary: ClaimSummary = {
  claim_id: "CLM-1001",
  claim_type: "trip_delay",
  summary: "Flight home canceled by the airline",
  submitted_on: "2026-06-24",
  amount_claimed: 420,
  state: "waiting",
  payout: null,
};

export const claim: Claim = {
  claim_id: "CLM-1001",
  policy_id: "POL-2001",
  customer_id: "CUS-3001",
  claim_type: "trip_delay",
  submitted_on: "2026-06-24",
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  summary: "Flight home canceled by the airline",
  story: "My flight home from Rome was canceled.",
  items: [
    { description: "Airport hotel", category: "accommodation", amount: 245 },
    { description: "Dinner and breakfast", category: "meals", amount: 95 },
    { description: "Taxis", category: "transport", amount: 80 },
  ],
  documents: [
    {
      name: "Hotel receipt",
      type: "receipt",
      content: "One night, $245.00.",
    },
  ],
  amount_claimed: 420,
  state: "waiting",
  decision: null,
  payment: null,
  steps: [],
};

export const policy: Policy = {
  policy_id: "POL-2001",
  plan: "premium",
  add_ons: [],
  purchased_on: "2026-04-22",
  sold_through: "Meridian Air checkout",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
  status: "active",
};

export const history: ClaimHistory = {
  customer_id: "CUS-3001",
  previous_claims: [
    {
      claim_id: "CLM-0412",
      filed_on: "2024-08-19",
      claim_type: "baggage_delay",
      summary: "Checked bag arrived 30 hours late",
      outcome: "approved",
      amount_paid: 140,
    },
  ],
};

export const handlers: Handler[] = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior Claims Handler",
    can_approve_over_limit: true,
  },
  {
    handler_id: "HND-02",
    name: "Marcus Oyelaran",
    role: "Claims Handler",
    can_approve_over_limit: true,
  },
];

/** The routes the claim page reads, for a given claim. */
export function claimRoutes(current: () => Claim) {
  return {
    "GET /api/claims/CLM-1001": current,
    "GET /api/policies/POL-2001": () => policy,
    "GET /api/customers/CUS-3001/claim-history": () => history,
    "GET /api/handlers": () => handlers,
  };
}

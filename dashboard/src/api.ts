import { useEffect, useState } from "react";

export type State = "waiting" | "in_progress" | "awaiting_signoff" | "decided";
export type Verdict = "approve" | "decline" | "refer";

export interface ClaimSummary {
  claim_id: string;
  claim_type: string;
  summary: string;
  submitted_on: string;
  amount_claimed: number;
  state: State;
  payout: number | null;
}

export interface Item {
  description: string;
  category: string;
  amount: number;
}

export interface ClaimDocument {
  name: string;
  type: string;
  content: string;
}

export interface Decision {
  decision: Verdict;
  payout: number;
  reason: string;
  policy_section: string;
  decided_at: string;
}

export interface Payment {
  amount: number;
  signed_off_by: string | null;
  paid_at: string;
}

export interface Step {
  text: string;
  recorded_at: string;
}

export interface Claim extends Omit<ClaimSummary, "payout"> {
  policy_id: string;
  customer_id: string;
  incident_date: string;
  incident_location: string;
  story: string;
  items: Item[];
  documents: ClaimDocument[];
  decision: Decision | null;
  payment: Payment | null;
  steps: Step[];
}

export interface Policy {
  policy_id: string;
  plan: string;
  add_ons: string[];
  purchased_on: string;
  sold_through: string;
  trip: {
    destination: string;
    departs_on: string;
    returns_on: string;
    trip_cost: number;
  };
  travelers: string[];
  status: string;
}

export interface PreviousClaim {
  claim_id: string;
  filed_on: string;
  claim_type: string;
  summary: string;
  outcome: string;
  amount_paid: number;
}

export interface ClaimHistory {
  customer_id: string;
  previous_claims: PreviousClaim[];
}

export interface Handler {
  handler_id: string;
  name: string;
  role: string;
  can_approve_over_limit: boolean;
}

export interface Text {
  text: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init);
  if (!response.ok) throw new Error(`${String(response.status)} from ${path}`);
  return (await response.json()) as T;
}

export function signOff(claimId: string, handlerId: string): Promise<Claim> {
  return request<Claim>(`/claims/${claimId}/sign-off`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ handler_id: handlerId }),
  });
}

export interface Loaded<T> {
  data?: T;
  error?: string;
  setData: (data: T) => void;
}

/** Load a path from the API, and again every pollMs while pollMs is set. */
export function useApi<T>(
  path: string,
  pollMs: number | null = null,
): Loaded<T> {
  const [result, setResult] = useState<{ data?: T; error?: string }>({});

  useEffect(() => {
    let active = true;
    const load = () => {
      request<T>(path).then(
        (data) => {
          if (active) setResult({ data });
        },
        (error: unknown) => {
          if (active) setResult({ error: String(error) });
        },
      );
    };
    load();
    const timer = pollMs === null ? undefined : setInterval(load, pollMs);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [path, pollMs]);

  return {
    ...result,
    setData: (data: T) => {
      setResult({ data });
    },
  };
}

import { type ClaimSummary, type State, useApi } from "./api";
import { date, label, money, STATES } from "./format";

const POLL_MS = 5000;

const ORDER: State[] = [
  "waiting",
  "in_progress",
  "awaiting_signoff",
  "decided",
];

export function StateBadge({ state }: Readonly<{ state: State }>) {
  return <span className={`badge state-${state}`}>{STATES[state]}</span>;
}

export function Queue() {
  const { data: claims, error } = useApi<ClaimSummary[]>("/claims", POLL_MS);
  if (error) return <p className="error">Couldn't load the queue.</p>;
  if (!claims) return <p>Loading the queue.</p>;

  return (
    <>
      <h1>Claims queue</h1>
      <ul className="counts" aria-label="Claims by state">
        {ORDER.map((state) => (
          <li key={state} className={`count state-${state}`}>
            <span className="number">
              {claims.filter((claim) => claim.state === state).length}
            </span>
            <span>{STATES[state]}</span>
          </li>
        ))}
      </ul>
      <section className="panel">
        <table>
          <thead>
            <tr>
              <th>Claim</th>
              <th>Type</th>
              <th>Summary</th>
              <th>Submitted</th>
              <th className="amount">Claimed</th>
              <th className="amount">Payout</th>
              <th>State</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((claim) => (
              <tr key={claim.claim_id}>
                <td className="mono">
                  <a href={`#/claims/${claim.claim_id}`}>{claim.claim_id}</a>
                </td>
                <td>{label(claim.claim_type)}</td>
                <td>{claim.summary}</td>
                <td>{date(claim.submitted_on)}</td>
                <td className="amount mono">{money(claim.amount_claimed)}</td>
                <td className="amount mono">
                  {claim.payout === null ? "" : money(claim.payout)}
                </td>
                <td>
                  <StateBadge state={claim.state} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}

import { type SubmitEvent, useState } from "react";
import {
  type Claim,
  type ClaimHistory,
  type Handler,
  type Policy,
  signOff,
  useApi,
} from "./api";
import { date, label, money, time, VERDICTS } from "./format";
import { StateBadge } from "./Queue";

const POLL_MS = 2000;

function SignOffForm({
  claim,
  handlers,
  onSignedOff,
}: Readonly<{
  claim: Claim;
  handlers: Handler[];
  onSignedOff: (claim: Claim) => void;
}>) {
  const approvers = handlers.filter(
    (handler) => handler.can_approve_over_limit,
  );
  const [handlerId, setHandlerId] = useState("");
  const [error, setError] = useState<string>();
  const chosen = handlerId || approvers[0]?.handler_id || "";

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    signOff(claim.claim_id, chosen).then(onSignedOff, () => {
      setError("The sign-off didn't go through. Please try again.");
    });
  };

  return (
    <form className="sign-off" onSubmit={submit} aria-label="Sign off">
      <p>
        The payout of{" "}
        <span className="mono">{money(claim.decision?.payout ?? 0)}</span> is
        over $1,000 and is held until a handler signs it off.
      </p>
      <label>
        Handler{" "}
        <select
          value={chosen}
          onChange={(event) => {
            setHandlerId(event.target.value);
          }}
        >
          {approvers.map((handler) => (
            <option key={handler.handler_id} value={handler.handler_id}>
              {handler.name}
            </option>
          ))}
        </select>
      </label>
      <button type="submit" disabled={!chosen}>
        Sign off
      </button>
      {error && <p className="error">{error}</p>}
    </form>
  );
}

function StepsPanel({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <section className="panel">
      <h2>What the agent did</h2>
      {claim.steps.length === 0 ? (
        <p>No steps yet.</p>
      ) : (
        <ol className="steps" aria-label="Steps">
          {claim.steps.map((step, index) => (
            <li key={`${String(index)} ${step.recorded_at}`}>
              <span>{step.text}</span>
              <span className="mono step-time">{time(step.recorded_at)}</span>
            </li>
          ))}
        </ol>
      )}
      {claim.state === "in_progress" && (
        <p className="note">The agent is working on this claim.</p>
      )}
    </section>
  );
}

function DecisionPanel({
  claim,
  handlers,
  onSignedOff,
}: Readonly<{
  claim: Claim;
  handlers: Handler[];
  onSignedOff: (claim: Claim) => void;
}>) {
  const { decision, payment } = claim;
  if (!decision) {
    return (
      <section className="panel">
        <h2>Decision</h2>
        <p>The agent hasn't decided this claim yet.</p>
      </section>
    );
  }
  const signedOffBy = handlers.find(
    (handler) => handler.handler_id === payment?.signed_off_by,
  );
  return (
    <section className="panel">
      <h2>Decision</h2>
      <p className="verdict">
        <span className={`badge verdict-${decision.decision}`}>
          {VERDICTS[decision.decision]}
        </span>
        <span className="mono payout">{money(decision.payout)}</span>
      </p>
      <p className="reason">{decision.reason}</p>
      <dl>
        <dt>Policy section</dt>
        <dd>{decision.policy_section}</dd>
        <dt>Decided</dt>
        <dd>{time(decision.decided_at)}</dd>
        {payment && (
          <>
            <dt>Paid</dt>
            <dd>
              <span className="mono">{money(payment.amount)}</span> on{" "}
              {time(payment.paid_at)}
            </dd>
          </>
        )}
        {signedOffBy && (
          <>
            <dt>Signed off by</dt>
            <dd>{signedOffBy.name}</dd>
          </>
        )}
      </dl>
      {claim.state === "awaiting_signoff" && (
        <SignOffForm
          claim={claim}
          handlers={handlers}
          onSignedOff={onSignedOff}
        />
      )}
    </section>
  );
}

function ClaimDetails({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <section className="panel">
      <h2>The claim</h2>
      <p className="lead">{claim.summary}</p>
      <dl>
        <dt>Type</dt>
        <dd>{label(claim.claim_type)}</dd>
        <dt>Incident</dt>
        <dd>
          {date(claim.incident_date)}, {claim.incident_location}
        </dd>
        <dt>Submitted</dt>
        <dd>{date(claim.submitted_on)}</dd>
      </dl>
      <h3>The customer's story</h3>
      <blockquote>{claim.story}</blockquote>
      <h3>Items claimed</h3>
      <table>
        <tbody>
          {claim.items.map((item) => (
            <tr key={item.description}>
              <td>{item.description}</td>
              <td>{label(item.category)}</td>
              <td className="amount mono">{money(item.amount)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th colSpan={2}>Total claimed</th>
            <td className="amount mono">{money(claim.amount_claimed)}</td>
          </tr>
        </tfoot>
      </table>
      <h3>Documents</h3>
      {claim.documents.map((document) => (
        <article key={document.name} className="document">
          <h4>{document.name}</h4>
          <p>{document.content}</p>
        </article>
      ))}
    </section>
  );
}

function PolicyPanel({ policyId }: Readonly<{ policyId: string }>) {
  const { data: policy } = useApi<Policy>(`/policies/${policyId}`);
  if (!policy) return null;
  return (
    <section className="panel">
      <h2>
        Policy <span className="mono">{policy.policy_id}</span>
      </h2>
      <dl>
        <dt>Plan</dt>
        <dd>{label(policy.plan)}</dd>
        <dt>Add-ons</dt>
        <dd>
          {policy.add_ons.length
            ? policy.add_ons.map(label).join(", ")
            : "None"}
        </dd>
        <dt>Bought</dt>
        <dd>
          {date(policy.purchased_on)}, through {policy.sold_through}
        </dd>
        <dt>Trip</dt>
        <dd>
          {policy.trip.destination}, {date(policy.trip.departs_on)} to{" "}
          {date(policy.trip.returns_on)}
        </dd>
        <dt>Trip cost</dt>
        <dd className="mono">{money(policy.trip.trip_cost)}</dd>
        <dt>Travelers</dt>
        <dd>{policy.travelers.join(", ")}</dd>
      </dl>
    </section>
  );
}

function HistoryPanel({ customerId }: Readonly<{ customerId: string }>) {
  const { data: history } = useApi<ClaimHistory>(
    `/customers/${customerId}/claim-history`,
  );
  if (!history) return null;
  return (
    <section className="panel">
      <h2>Earlier claims</h2>
      {history.previous_claims.length === 0 ? (
        <p>None.</p>
      ) : (
        <ul className="history">
          {history.previous_claims.map((previous) => (
            <li key={previous.claim_id}>
              <span className="mono">{previous.claim_id}</span>,{" "}
              {date(previous.filed_on)}: {previous.summary}.{" "}
              {label(previous.outcome)}, paid{" "}
              <span className="mono">{money(previous.amount_paid)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function ClaimPage({ claimId }: Readonly<{ claimId: string }>) {
  const [polling, setPolling] = useState(true);
  const {
    data: claim,
    error,
    setData,
  } = useApi<Claim>(`/claims/${claimId}`, polling ? POLL_MS : null);
  const working = claim?.state === "waiting" || claim?.state === "in_progress";
  if (claim && polling !== working) setPolling(working);
  const { data: handlers = [] } = useApi<Handler[]>("/handlers");
  if (error) return <p className="error">Couldn't load claim {claimId}.</p>;
  if (!claim) return <p>Loading claim {claimId}.</p>;

  return (
    <>
      <p>
        <a href="#/">Back to the queue</a>
      </p>
      <h1>
        <span className="mono">{claim.claim_id}</span>{" "}
        <StateBadge state={claim.state} />
      </h1>
      <div className="columns">
        <div>
          <DecisionPanel
            claim={claim}
            handlers={handlers}
            onSignedOff={setData}
          />
          <StepsPanel claim={claim} />
          <ClaimDetails claim={claim} />
        </div>
        <div>
          <PolicyPanel policyId={claim.policy_id} />
          <HistoryPanel customerId={claim.customer_id} />
        </div>
      </div>
    </>
  );
}

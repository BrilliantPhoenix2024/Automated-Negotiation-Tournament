# Alternating-offers protocol

`NegotiationSession` connects one buyer and one seller with identical public
price bounds. The buyer opens by default. Pass
`starting_role=AgentRole.SELLER` for a seller-first session.

The evaluator can call `create_message` and `submit` for each action or call
`run(buyer_policy, seller_policy)` to drive the whole session. A policy
returns a `Decision`. The session stamps it with the current routing and
sequence fields before validating it.

## Messages and lifecycle

| Message | Who can send it | Effect |
| --- | --- | --- |
| `OFFER` | Starting agent on the first turn | Opens round 1 with a price. |
| `COUNTEROFFER` | Receiver of the outstanding offer, before the final round | References and replaces that offer with a new price. The other agent responds next. |
| `ACCEPT` | Receiver of the outstanding offer | References that offer by message number. The evaluator checks both reservation constraints and calculates the final utilities. |
| `REJECT` | Receiver of the outstanding offer | References that offer and ends the session without agreement. |

Messages contain session, sender, and receiver UUIDs, a type, a message
number, a round number, and the fields applicable to that type. Only offers
and counteroffers carry a price. Every response includes the message number
of the offer it answers, scoped to the current session.

Invalid actions raise `ValueError` without changing the session or its
accepted message history. A manual caller can correct an invalid action and
resubmit. The policy runner propagates the error to the caller. A terminal
session refuses further actions.

## Counting and deadlines

- **Offer number** is the ordinal of a submitted offer or counteroffer.
- **Message number** is the one-based index of every submitted valid message,
  including the final acceptance or rejection.
- **Turn** is one agent's opportunity to send a message. Its number equals the
  message number of the valid action that completes it.
- **Round** begins when a valid offer or counteroffer is submitted. The offer
  number equals its round number. A final response belongs to the round of
  the offer it answers and adds no round.

The effective deadline is the smaller of the two maximum round counts. The
final permitted offer can still be accepted. A rejection before the limit
yields `rejected`. A rejection of the last permitted offer yields
`deadline_expired`, because no counteroffer may follow. An attempted
counteroffer at that point is invalid. With policies that return valid
actions, the run ends within the effective round limit plus one message.
Deadlines count rounds rather than elapsed time. The runner does not time
out a callable that fails to return.

## Example

```mermaid
sequenceDiagram
    participant B as Buyer
    participant S as Seller
    B->>S: 1 · round 1 · OFFER 10
    S->>B: 2 · round 2 · COUNTEROFFER 90 (reply to 1)
    B->>S: 3 · round 3 · COUNTEROFFER 50 (reply to 2)
    S->>B: 4 · round 3 · ACCEPT (reply to 3)
    Note over B,S: Agreement at 50
```

## Policy information and results

Policies receive the active role, public domain and progress, immutable
public message history, the current offer, and queries for their own utility
and reservation constraint. The evaluator performs the agreement checks
using both agents after a policy chooses acceptance. Messages contain no
private reservation values or utility functions. This is a local Python
simulation with logical information isolation.

The frozen `NegotiationResult` contains the session and participant UUIDs,
agreement flag and price, offer and round counts, both final utilities,
termination reason, and chronological message history. Disagreement has
no price and zero utilities. To serialize an evaluator result to JSON,
use `json.dumps(dataclasses.asdict(result), default=str)` to render UUIDs as
strings. Scalar result fields are available for future CSV rows.

Run independent sessions with fresh policy fixtures. Given the same inputs
and policy decisions, the sequence and outcome are deterministic. UUIDs
generated for new agents and sessions differ across runs. Reuse the same
participants and supply the same `session_id` when identical replay IDs are
needed. See the [README](../README.md) for executable demonstrations.

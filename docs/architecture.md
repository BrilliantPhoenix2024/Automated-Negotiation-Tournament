# System architecture

The CLI dispatches a local protocol, tournament, evaluation and experiment
pipeline. The simulation runs sequentially in one Python process.

```mermaid
flowchart LR
    C[CLI and TOML configuration] --> S[Round-robin scheduler]
    S --> B[Buyer policy]
    S --> V[Seller policy]
    B <--> P[Session protocol]
    V <--> P
    P --> R[Raw records and histories]
    R --> E[Independent validation and evaluation]
    E --> F[Case summaries and figures]
```

| Layer | Responsibility |
| --- | --- |
| `domain.py`, `utility.py`, `agents.py` | Validate public bounds, represent private reservation constraints, and compute normalized utility. |
| `protocol.py` | Enforce routing, sequencing, referenced offers, feasible acceptance, and the effective round deadline. |
| `strategies/` | Produce policy decisions from public history and own-agent queries. |
| `tournament.py`, `tournament_export.py` | Schedule ordered matchups, instantiate fresh state, and publish deterministic raw records with a completion manifest. |
| `evaluation.py`, `metrics.py` | Validate raw data and summarize outcomes by session, matchup, agent participation, role, and opener. |
| `experiments.py`, `visualization.py` | Reuse identical configurations, compare cases, and verify table digests before plotting. |

```mermaid
sequenceDiagram
    participant B as Buyer
    participant S as Seller
    B->>S: Round 1 OFFER 10
    S->>B: Round 2 COUNTEROFFER 90
    B->>S: Round 3 COUNTEROFFER 50
    S->>B: Round 3 ACCEPT offer at 50
    Note over B,S: Agreement after reservation and reference checks
```

```mermaid
flowchart LR
    A[Ordered strategy pair and repetition] --> B[Derive role seeds]
    B --> C[Create buyer, seller, and policies]
    C --> D[Run alternating offers]
    D --> E[Publish terminal record and history]
```

```mermaid
flowchart LR
    A[Raw CSV and JSON] --> B[Validate against schedule and histories]
    B --> C[Compute session and grouped metrics]
    C --> D[Aggregate experiment configurations]
    D --> E[Check source digests and render figures]
```

The public policy interface separates information logically. It exposes
neither the opponent's reservation nor its utility function. A separate
process or network security architecture would be needed for enforced
isolation. Round-based termination does not interrupt a non-returning policy.

# Planned Agent Architecture

This document sketches how the agent workflow is intended to fit into the full system after the planned phases. It describes the plan, not a claim that every component is already implemented.

## End-to-end flow

```text
User enters a symbol ─┐
                      ├─> Candidate stock
Daily scanner ────────┘          │
                                 v
                         Quant agent
                 Indicators, trend, volatility
                                 │
                                 v
                           Bull agent
                     Case for a price rise
                                 │
                                 v
                           Bear agent
                    Case against the trade
                                 │
                                 v
                    Portfolio manager (PM)
                 BUY / SELL / HOLD + confidence
                      /                 \
       Low confidence, within limit       Confident decision
                    |                            |
                    └──> Bull agent              v
                                         Output validation
                                                  |
                                                  v
                                             Risk checks
                                Size, stop, target, and limits
                                                  |
                                                  v
                                        Execution authorization
                                          /               \
                           Human approval required     Bot mode
                                      |                    |
                               User approves       Check configured rules
                                          \               /
                                                  v
                                           Order execution
                                                  |
                                                  v
                                  User's connected Alpaca account
                                                  |
                                                  v
                                     Trade lifecycle monitor
                                    Fills, exits, and reminders
                                                  |
                           Exit review needed ────┘

Recommendations, decisions, approvals, and trade events
                         │
                         v
                 Outcome scoring and reports
             Compare results with buy-and-hold
```

## Finding trade ideas without manual ticker entry

The user can either enter a ticker themselves or ask the app to find candidates. In scanner mode, the app starts with a defined stock universe, ranks candidates using market data, and sends a shortlist through the same analysis workflow. The user gets ranked ideas to review and approve; a ranking is not a promise of profit.

```text
                         Choose a starting path
                          /                 \
             Enter ticker                   Find ideas
                   |                            |
                   |                    Daily idea scanner
                   |                 Screen and rank stocks
                   |                            |
                   |                    Shortlist candidates
                   \                            /
                    └──────────────┬─────────────┘
                                   v
                            Quant agent
                                   v
                           Bull / Bear debate
                                   v
                         Portfolio manager
                                   v
                   Ranked recommendations with
                   reasoning, stop, and target
                                   v
                       User reviews and approves
```

The scanner automates **finding and analyzing tickers**. In the human-approval flow, it does not place a trade by itself. The later bounded-bot design can act on recommendations only when they satisfy the user's configured rules and system risk checks.

## Agent and system roles

| Role | Responsibility |
| --- | --- |
| **Quant agent** | Gathers and interprets market metrics such as price trends and volatility. |
| **Bull agent** | Builds the case for a trade, especially the reasons the price could rise. |
| **Bear agent** | Challenges the bullish case and identifies downside risks. |
| **Portfolio manager (PM)** | Weighs the evidence, then returns BUY, SELL, or HOLD with confidence and rationale. It may ask for another debate round when confidence is low, up to the configured limit. |
| **Output validation** | Checks that the recommendation is structurally and logically valid before it can continue. For example, a BUY needs valid stop and target levels and a positive quantity. |
| **Risk checks** | Applies trade sizing and safety limits before any order is authorized. |
| **Human approval** | In the normal approval flow, pauses the recommendation until the user approves or rejects it. |
| **Bot rule check** | In the planned bounded-bot flow, checks that a proposed trade fits the user's configured symbols, budget, trade-size, loss, and expiry rules. |
| **Order execution** | Sends an authorized order through the user's own connected broker account. This is an execution service, rather than an agent that decides what to trade. |
| **Trade lifecycle monitor** | Tracks fills and open positions, and can route an exit review back through validation, risk checks, and the appropriate authorization path. |
| **Outcome scorer** | Scores recommendations later and reports their performance against a buy-and-hold benchmark. It measures results; it does not automatically change the agents' strategy. |

## What is an agent versus supporting system logic?

The decision-making agents are **Quant, Bull, Bear, and PM**. Validation and risk checks constrain their recommendations. Approval, broker execution, monitoring, scanning, and outcome scoring are supporting workflow or service components. The planned bot scheduler can initiate this workflow under preset rules, but it does not remove the risk checks or configured limits.

## Important plan caveat

`PLAN_REVISIONS.md` proposes doing forward testing, output validation, stale-approval expiry, duplicate-order protection, tenant-isolation checks, and a benchmarked backtest before proceeding to later live or autonomous features. So this is the intended later design; the project should establish that recommendations have measurable value before relying on automation.

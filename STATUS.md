# Status — bootstrap

| Component | State |
|---|---|
| Native REL C / ASM | Imported reference implementation; inherited evidence only |
| Research architecture / URF / REL-O | Draft proposals |
| Analytical cost model | Imported; no empirical calibration |
| Observable quotient | Not implemented |
| URF executable engine | Not implemented |
| RESOLVE / dynamic refinement | Not implemented |
| RTL / synthesis / ASIC | Not implemented |
| Independent performance validation | Not performed |

Unresolved: baseline reproduction; exact semantics and finite oracle; literature screening and novelty audit; baseline selection and frozen workloads; quantifying analysis overhead; proof/monitor cost; numerical precision; hardware feasibility; integration boundaries. Upstream questions Q-0009, Q-0010, Q-0012, T-0002 are not closed by this import and remain NOVA's responsibility.

Next experiment X01: reproduce the baseline in a clean Linux x86-64 clone, followed by X02 exact finite observable reduction. No new release or benchmark claimed. Full research-boilerplate integration is a separate infrastructure task; these bootstrap documents are not generated records and no upstream record IDs are reused.

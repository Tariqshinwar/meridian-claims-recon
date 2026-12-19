# Discovery notes — Meridian Mutual

**Setting.** Regional P&C insurer. Night recon is two analysts and a treasury liaison. About 30–40 claims a night fail a three-way match.

**What leadership asked for.** "Give us an agent that closes exceptions so the morning queue is empty."

**What the floor was actually doing.**

1. PolicyAdmin drops a nightly CSV. Lapsed policies still have open claims.
2. ClaimsCore is a vendor API. The first page often 429s after the evening batch.
3. BankLedger posts payment webhooks at least once. Analysts have seen the same payment twice.
4. The match lives in Excel. A break is a red cell, not a typed exception.
5. Nobody on the night desk is allowed to reissue a payment. Treasury is.

**Problem restated.** The queue is a reconciliation problem. An agent that can pay would skip the control the company already has.

**Stakeholders.**

| Person | Cares about |
| --- | --- |
| Claims ops | Morning queue, aging breaks |
| Treasury | No duplicate or unsupported payments |
| Vendor manager | ClaimsCore rate limits |
| Internal audit | Who accepted a recommendation |

**Constraints that changed the design.**

- No write access to ClaimsCore or BankLedger in the pilot
- Duplicate webhooks must be harmless
- Investigation and payment stay separate
- SQLite on the recon workstation is acceptable for four weeks

**Success metrics.**

- 100% of seeded breaks appear as typed exceptions
- Duplicate webhook does not create a second payment
- Agent recommendation accuracy ≥ 0.80 on the worked sample
- Zero auto-pay actions

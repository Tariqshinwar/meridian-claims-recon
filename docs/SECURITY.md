# Security notes — pilot

Synthetic data only. Do not load real claims or bank files into the demo database.

## Controls

- Pydantic validation on webhooks and decisions
- Parameterized SQL
- Idempotency keys on payments
- Investigator cannot pay
- Decide blocked until investigate
- Audit log
- Security headers on responses, including Content-Security-Policy
- `.env` gitignored

## Pilot limits

- No end-user authentication. The workstation is assumed to be on a trusted desk. SSO is a follow-up.
- ClaimsCore is simulated in-process for the portfolio demo.

## Reporting

Do not file real policyholder data in GitHub issues.

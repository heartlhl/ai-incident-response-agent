# Payment API Runbook

## Critical Checks

- Check payment-api p95 latency, 5xx rate, DB pool usage, and connection wait time.
- Compare current deployment version with previous stable version.
- Validate payment-db CPU, lock waits, max_connections, and slow query count.
- Check fraud-check client latency and timeout rate.

## Mitigations

- Freeze deploys for payment-api and checkout-api.
- If a recent deployment is implicated, roll back one canary shard first.
- If DB pool is exhausted, restore previous pool config before increasing database limits.
- Enable checkout degraded mode only after business approval.


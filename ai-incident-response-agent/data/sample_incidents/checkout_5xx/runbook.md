# Checkout API Runbook

## Critical Checks

- Check checkout-api 5xx rate by route and customer segment.
- Check identity-api latency and token validation errors.
- Review active feature flags for auth and order submit paths.

## Mitigations

- Disable checkout_auth_cache feature flag per zone.
- Route returning customers through direct token introspection if cache is stale.
- Roll back checkout-api only if flag rollback does not recover the service.


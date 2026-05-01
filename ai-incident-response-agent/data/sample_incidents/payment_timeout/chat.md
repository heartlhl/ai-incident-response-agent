[2026-04-29T10:07:00Z] checkout-oncall: Seeing checkout timeout reports from support, mostly card payments.
[2026-04-29T10:08:00Z] pager: PaymentHighLatency fired for payment-api.
[2026-04-29T10:10:00Z] incident-commander: Bridge opened. Freeze payment and checkout deploys.
[2026-04-29T10:13:00Z] payment-owner: Recent release touched DB pool config and fraud-check timeout.
[2026-04-29T10:16:00Z] db-oncall: DB CPU is only 45%, but active connections are pinned near max for payment-api.
[2026-04-29T10:19:00Z] payment-owner: Pool wait time jumped after deployment. Preparing canary rollback.
[2026-04-29T10:26:00Z] incident-commander: Canary rollback reduced latency in one zone. Proceeding with broader rollback.


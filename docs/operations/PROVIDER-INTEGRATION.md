# SMS and Payment Provider Integration

The approved v1.1 provider selections are intentionally `none`. This repository does not select a vendor, invent credentials or represent a development fake as a real provider.

## SMS adapter contract

- Implement a class configured by `SMS_ADAPTER_CLASS` with a `send(mobile, code)` method.
- `SMS_ADAPTER=disabled` remains the safe production default until the adapter is configured.
- OTP generation, HMAC storage, expiry, purpose binding, attempt limits, lockout, resend cooldown and rate limiting remain owned by the application.
- Celery task arguments contain only the OTP challenge identifier. The worker generates the code, stores only the HMAC digest, then passes plaintext directly to the adapter in memory.
- Adapter failures must not verify or activate the account. Task retry/expiry behavior must be tested with the selected provider's failure semantics.
- Never log the code, full message body, provider credentials or authorization headers.

## Payment gateway adapter contract

Implement a class configured by `PAYMENT_GATEWAY_ADAPTER_CLASS` and select it through `PAYMENT_ADAPTER`. The adapter boundary used by the payment service supports:

- `initiate(attempt, return_url)` — start a provider transaction and return the provider reference/redirect information.
- `authenticate_callback(payload, headers)` — authenticate the provider callback signature before looking up a payment attempt.
- `verify(reference, amount_rial)` — server-to-server verification using the authoritative stored amount.
- `lookup_payment(reference, amount_rial)` — reconciliation lookup for unknown outcomes.

Provider-specific details such as amount unit, signing algorithm, callback fields, idempotency contract, reference format and verification response mapping must be implemented from that provider's official documentation; do not infer or invent them.

## Mandatory safety rules

- Development `FakeDevelopmentGateway` is allowed only when DEBUG is true. Production settings reject it.
- Browser redirect parameters are never proof of payment.
- Payment attempt and order states remain independent.
- Initiation is idempotent and recorded before external network I/O.
- Callback authentication precedes gateway-reference lookup; verification is server-to-server.
- Duplicate callbacks and idempotency-key replays must be safe.
- Unknown outcomes remain in reconciliation and keep inventory held. Do not convert transport errors into verified failure.
- Reconciliation: immediate, then 1, 5 and 15 minutes, then every 30 minutes up to 24 hours; unresolved cases are escalated to an administrator.
- Late successful payments create an auditable exception when fulfillment cannot safely proceed. Automatic refunds are outside MVP.

No live SMS or payment integration is claimed until a real provider is selected, its adapter is implemented, credentials are configured outside source control, and provider contract/integration tests pass.

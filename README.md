# target-ottimate

Singer target for the [Ottimate API](https://docs.ottimate.com), built on the Hotglue Singer SDK.

## Config

| Setting | Required | Description |
| --- | --- | --- |
| `client_id` | yes | OAuth client ID (sensitive) |
| `client_secret` | yes | OAuth client secret (sensitive) |
| `api_key` | yes | Account API key, sent as `X-API-Key` (sensitive) |
| `api_url` | no | Default `https://api.ottimate.com/v1`. Sandbox: `https://sandbox-api.ottimate.com/v1` |
| `ottimate_company_id` | no | Company for records without `ottimate_company_id`. When unset and the credentials see exactly one company, that company is used. |

## Streams

| Stream | Endpoint | Record fields |
| --- | --- | --- |
| `Dimensions` | `POST /dimensions/bulk` (upsert on `reference_id` + `erp_type`) | `erp_type`, `ottimate_type`, `name`, `code`, `reference_id`, `erp_dimension_id`, optional `ottimate_company_id` |
| `Vendors` | `POST /vendors/bulk` (upsert on `erp_vendor_id`) | `erp_vendor_id`, `erp_vendor_name`, `email`, `phone`, `net_terms`, `payment_method`, address fields, optional `ottimate_company_id` |
| `InvoiceExports` | `POST /invoices/mark-exported` | `invoice_id` (Ottimate), `export_transaction_id` (ERP bill id), optional `marked_reason` |
| `PaymentExports` | `POST /payments/payment/mark-exported` (async batch, polled) | `payment_id`, `export_transaction_id`, optional `marked_reason` |

Every record should carry `externalId`. Bulk writes go in batches of 100 per company, and each write sends an `Idempotency-Key` derived from its body, so a retried request is never applied twice.
Existing dimensions use `ottimate_type` values such as `glaccount`, `location`, and `department`, and the API accepts `glaccount` even though its spec lists `account`.

## Run

```bash
uv venv --python 3.10 --seed .venv && uv pip install --python .venv/bin/python -e .
mkdir -p .secrets && cd .secrets   # git-ignored
../.venv/bin/target-ottimate --config config.json < data.singer > target-state.json
```

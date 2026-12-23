"""Ottimate sinks."""

from __future__ import annotations

import time

from target_ottimate.client import OttimateBulkUpsertSink, OttimateRecordSink


class DimensionsSink(OttimateBulkUpsertSink):
    """GL accounts, locations, cost centers and other dimensions.

    Ottimate upserts on ``reference_id`` + ``erp_type`` within a company.
    """

    name = "Dimensions"
    endpoint = "/dimensions/bulk"
    items_key = "dimensions"
    match_key = ("reference_id", "erp_type")
    payload_fields = (
        "erp_type",
        "ottimate_type",
        "name",
        "code",
        "reference_id",
        "erp_dimension_id",
    )


class VendorsSink(OttimateBulkUpsertSink):
    """Accounting vendors. Ottimate upserts on ``erp_vendor_id`` within a company."""

    name = "Vendors"
    endpoint = "/vendors/bulk"
    items_key = "vendors"
    match_key = ("erp_vendor_id",)
    payload_fields = (
        "erp_vendor_id",
        "erp_vendor_name",
        "email",
        "phone",
        "net_terms",
        "payment_method",
        "address_line_1",
        "address_line_2",
        "city",
        "state",
        "zipcode",
    )


class InvoiceExportsSink(OttimateRecordSink):
    """Marks an Ottimate invoice exported once it is written to the ERP.

    Record: ``invoice_id`` (Ottimate), ``export_transaction_id`` (the ERP's id for the
    bill, shown on the invoice in Ottimate) and an optional ``marked_reason``.
    """

    name = "InvoiceExports"
    endpoint = "/invoices/mark-exported"

    def upsert_record(self, record: dict, _context: dict) -> tuple[str, bool, dict]:
        invoice_id = int(record["invoice_id"])
        item = {"invoice_id": invoice_id}
        for field in ("export_transaction_id", "marked_reason"):
            if record.get(field) not in (None, ""):
                item[field] = str(record[field])
        result = self.post_json(self.endpoint, {"invoices": [item]}).json()
        for failure in result.get("failed") or []:
            if int(failure["id"]) == invoice_id:
                # A rerun marks the same invoice again; Ottimate refuses, but it is done.
                if "already exported" in str(failure["error"]).lower():
                    return str(invoice_id), True, {"existing": True}
                raise Exception(failure["error"])
        if invoice_id not in [int(i) for i in result.get("updated") or []]:
            raise Exception(f"Ottimate did not confirm invoice {invoice_id}: {result}")
        return str(invoice_id), True, {}


class PaymentExportsSink(OttimateRecordSink):
    """Marks an Ottimate payment exported. Ottimate processes this as an async batch."""

    name = "PaymentExports"
    endpoint = "/payments/payment/mark-exported"
    poll_seconds = 2
    poll_attempts = 60

    def upsert_record(self, record: dict, _context: dict) -> tuple[str, bool, dict]:
        payment_id = str(record["payment_id"])
        item = {"payment_id": payment_id}
        for field in ("export_transaction_id", "marked_reason"):
            if record.get(field) not in (None, ""):
                item[field] = str(record[field])
        batch_id = self.post_json(self.endpoint, {"payments": [item]}).json()["batch_id"]

        for _ in range(self.poll_attempts):
            progress = self.request_api("GET", f"/batch/{batch_id}/progress").json()
            if progress["status"] == "completed":
                break
            time.sleep(self.poll_seconds)
        else:
            raise Exception(f"Ottimate batch {batch_id} still processing; check it before retrying")

        if progress.get("error") or progress.get("tasks_failed"):
            results = self.request_api("GET", f"/batch/{batch_id}/results").json()["results"]
            messages = [r["message"] for r in results if r.get("message")]
            raise Exception("; ".join(messages) or progress.get("error") or "Batch task failed")
        return payment_id, True, {}

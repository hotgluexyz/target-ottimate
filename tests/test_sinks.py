"""InvoiceExports sink behaviour against Ottimate's mark-exported response."""

from __future__ import annotations

import pytest

from target_ottimate.sinks import InvoiceExportsSink


class Response:
    """Stand-in for the HTTP response returned by ``post_json``."""

    def __init__(self, body: dict) -> None:
        """Keep the JSON body to return."""
        self.body = body

    def json(self) -> dict:
        """Return the JSON body."""
        return self.body


def sink_returning(body: dict) -> InvoiceExportsSink:
    """Build an InvoiceExports sink whose mark-exported call returns ``body``."""
    sink = InvoiceExportsSink.__new__(InvoiceExportsSink)
    sink.post_json = lambda *_: Response(body)  # type: ignore[method-assign]
    return sink


def test_already_exported_invoice_counts_as_existing() -> None:
    """Rerunning mark-exported for an exported invoice succeeds as existing."""
    failed = [{"id": 7, "error": "Invoice already exported"}]
    sink = sink_returning({"updated": [], "failed": failed})
    assert sink.upsert_record({"invoice_id": "7"}, {}) == ("7", True, {"existing": True})


def test_other_failures_still_fail() -> None:
    """Any other refusal from Ottimate fails the record."""
    failed = [{"id": 7, "error": "Invoice not approved"}]
    sink = sink_returning({"updated": [], "failed": failed})
    with pytest.raises(Exception, match="Invoice not approved"):
        sink.upsert_record({"invoice_id": "7"}, {})

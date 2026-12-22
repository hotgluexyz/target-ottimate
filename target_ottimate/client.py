"""HTTP client and sink base classes for Ottimate."""

from __future__ import annotations

import hashlib
import json
from typing import Any, ClassVar

from hotglue_singer_sdk.target_sdk.client import HotglueBaseSink, HotglueBatchSink, HotglueSink
from hotglue_singer_sdk.target_sdk.common import HGJSONEncoder


class OttimateSink(HotglueBaseSink):
    """Base sink: auth, base URL, and the Ottimate company to write to."""

    auth_state: ClassVar[dict] = {}

    @property
    def base_url(self) -> str:
        return self.config.get("api_url", "https://api.ottimate.com/v1").rstrip("/")

    @property
    def http_headers(self) -> dict:
        return {"X-API-Version": "1.1.0"}

    @property
    def authenticator(self) -> Any:
        # One authenticator per run, shared by all sinks, so the token is fetched once.
        target = self._target
        if getattr(target, "_ottimate_authenticator", None) is None:
            authenticator, auth_endpoint = target.access_token_support(target)
            target._ottimate_authenticator = authenticator(target, self.auth_state, auth_endpoint)
        return target._ottimate_authenticator

    def company_id(self, record: dict) -> int:
        """Return the record's company, else the configured one, else the only one visible."""
        if record.get("ottimate_company_id"):
            return int(record["ottimate_company_id"])
        if self.config.get("ottimate_company_id"):
            return int(self.config["ottimate_company_id"])
        target = self._target
        if getattr(target, "_ottimate_default_company_id", None) is None:
            companies = []
            for account in self.request_api("GET", "/accounts", params={"limit": 100}).json()[
                "results"
            ]:
                response = self.request_api(
                    "GET", f"/accounts/{account['id']}/companies", params={"limit": 100}
                )
                companies.extend(response.json()["results"])
            if len(companies) != 1:
                raise ValueError(
                    f"These credentials see {len(companies)} Ottimate companies. Set "
                    "ottimate_company_id in the config or on each record."
                )
            target._ottimate_default_company_id = int(companies[0]["id"])
        return target._ottimate_default_company_id

    def post_json(self, endpoint: str, body: dict) -> Any:
        """POST with an Idempotency-Key derived from the body, so retries never write twice."""
        key = hashlib.sha256(
            json.dumps(body, cls=HGJSONEncoder, sort_keys=True).encode()
        ).hexdigest()
        return self.request_api(
            "POST", endpoint, request_data=body, headers={"Idempotency-Key": key}
        )


class OttimateRecordSink(OttimateSink, HotglueSink):
    """Base class for sinks that write one record per request."""

    def preprocess_record(self, record: dict, _context: dict) -> dict:
        return record


class OttimateBulkUpsertSink(OttimateSink, HotglueBatchSink):
    """Upserts through a ``/bulk`` endpoint, one request per company per 100 records.

    Subclasses set ``endpoint``, ``items_key`` (the array in the request body), and
    ``match_key`` (the fields Ottimate upserts on), and list ``payload_fields``.
    """

    max_size = 100
    items_key: str
    match_key: tuple[str, ...]
    payload_fields: tuple[str, ...]

    def key_of(self, item: dict) -> tuple:
        return tuple(str(item.get(field)) for field in self.match_key)

    def process_batch_record(self, record: dict, _index: int) -> dict:
        missing = [f for f in self.match_key if record.get(f) in (None, "")]
        if missing:
            raise ValueError(f"Missing required field(s): {', '.join(missing)}")
        payload = {f: record[f] for f in self.payload_fields if record.get(f) not in (None, "")}
        return {
            "company_id": self.company_id(record),
            "externalId": record.get(self._target.EXTERNAL_ID_KEY),
            "payload": payload,
        }

    @staticmethod
    def ids(record: dict) -> dict:
        return {"externalId": record["externalId"]} if record["externalId"] else {}

    def make_batch_request(self, records: list[dict]) -> list[dict]:
        """Send each company's records and return one state per record."""
        states = []
        by_company: dict[int, list[dict]] = {}
        for record in records:
            by_company.setdefault(record["company_id"], []).append(record)

        for company_id, group in by_company.items():
            body = {
                "ottimate_company_id": company_id,
                self.items_key: [r["payload"] for r in group],
            }
            try:
                result = self.post_json(self.endpoint, body).json()
            except Exception as error:  # validation is all-or-nothing: the group failed
                states.extend({"success": False, "error": str(error), **self.ids(r)} for r in group)
                continue

            created = {self.key_of(item): item for item in result.get("created") or []}
            updated = {self.key_of(item): item for item in result.get("updated") or []}
            failed = {self.key_of(item): item for item in result.get("failures") or []}
            for record in group:
                key = self.key_of(record["payload"])
                state = self.ids(record)
                if key in created:
                    state.update(success=True, id=str(created[key]["id"]))
                elif key in updated:
                    state.update(success=True, id=str(updated[key]["id"]), is_updated=True)
                else:
                    error = failed.get(key, {}).get("error") or "Not returned by Ottimate"
                    state.update(success=False, error=error)
                states.append(state)
        return states

    def handle_batch_response(self, response: list[dict]) -> dict:
        return {"state_updates": response}

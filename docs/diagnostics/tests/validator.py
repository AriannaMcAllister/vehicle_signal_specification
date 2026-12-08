# Copyright (c) 2026 Contributors to COVESA
#
# This program and the accompanying materials are made available under the
# terms of the Mozilla Public License 2.0 which is available at
# https://www.mozilla.org/en-US/MPL/2.0/
#
# SPDX-License-Identifier: MPL-2.0

"""Validator for COVESA VSS TroubleCode envelopes and Details schemas."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

VALID_STATUSES = {"UNKNOWN", "ACTIVE", "PENDING", "INACTIVE"}
J1939_CODE_RE = re.compile(r"^(0|[1-9][0-9]*):(0|[1-9][0-9]*)$")
J2012_SHORT_CODE_RE = re.compile(r"^[PCBU][0-9A-F]{4}$")
DECIMAL_UINT8_RE = re.compile(r"^(0|[1-9][0-9]*)$")
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")

URI_J1939 = "urn:covesa:vss:diagnostics:sae-j1939:v1"
URI_J2012 = "urn:covesa:vss:diagnostics:sae-j2012:v1"
URI_WWH = "urn:covesa:vss:diagnostics:wwh-obd:v1"


class SchemaRegistry:
    """Loads COVESA Details JSON Schemas indexed by $id with sha256 digests."""

    def __init__(self, schema_dir: Path) -> None:
        self.schemas: dict[str, dict[str, Any]] = {}
        self.validators: dict[str, Draft202012Validator] = {}
        self.digests: dict[str, str] = {}

        for path in sorted(schema_dir.glob("*.schema.json")):
            raw = path.read_bytes()
            schema = json.loads(raw.decode("utf-8"))
            Draft202012Validator.check_schema(schema)
            schema_id = schema["$id"]
            if schema_id in self.schemas:
                raise ValueError(f"Duplicate schema $id: {schema_id}")
            self.schemas[schema_id] = schema
            self.validators[schema_id] = Draft202012Validator(schema)
            self.digests[schema_id] = f"sha256:{hashlib.sha256(raw).hexdigest()}"


def _parse_iso8601(value: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise ValueError("empty timestamp")
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise ValueError("timestamp missing timezone offset")
    return dt


def validate_trouble_code(
    record: dict[str, Any],
    registry: SchemaRegistry,
    signal: str | None = None,
) -> list[str]:
    """Validate one TroubleCode record and return any error messages."""
    errors: list[str] = []

    required_fields = [
        "ID",
        "ECU",
        "CodeSystem",
        "HasCode",
        "Code",
        "HasDetails",
        "DetailsSchema",
        "HasDetailsSchemaDigest",
        "DetailsSchemaDigest",
        "Details",
        "HasStatus",
        "Status",
        "HasOccurrenceCount",
        "OccurrenceCount",
        "HasLastObserved",
        "LastObserved",
    ]
    for field in required_fields:
        if field not in record:
            errors.append(f"Missing required envelope field: {field}")
    if errors:
        return errors

    for ident in ("ID", "ECU", "CodeSystem"):
        if not isinstance(record[ident], str) or not record[ident].strip():
            errors.append(f"{ident} must be a non-empty string")

    if record["HasCode"]:
        if not isinstance(record["Code"], str) or not record["Code"]:
            errors.append("Code must be non-empty when HasCode is true")
    elif record["Code"] != "":
        errors.append("Code must be empty when HasCode is false")

    if record["HasStatus"] and record["Status"] not in VALID_STATUSES:
        errors.append(
            f"Status '{record['Status']}' not in allowed enum {sorted(VALID_STATUSES)}"
        )

    if record["HasOccurrenceCount"]:
        oc = record["OccurrenceCount"]
        if not isinstance(oc, int) or isinstance(oc, bool) or oc < 0:
            errors.append("OccurrenceCount must be a non-negative integer")
    elif record["OccurrenceCount"] != 0:
        errors.append("OccurrenceCount must be 0 when HasOccurrenceCount is false")

    if record["HasLastObserved"]:
        try:
            _parse_iso8601(record["LastObserved"])
        except ValueError as exc:
            errors.append(f"LastObserved invalid ISO 8601 timestamp: {exc}")
    elif record["LastObserved"] != "":
        errors.append("LastObserved must be empty when HasLastObserved is false")

    details_obj: dict[str, Any] | None = None
    schema_uri = record["DetailsSchema"]

    if record["HasDetails"]:
        if not isinstance(schema_uri, str) or not schema_uri:
            errors.append("DetailsSchema must be non-empty when HasDetails is true")
        if not isinstance(record["Details"], str) or not record["Details"]:
            errors.append("Details must be a non-empty JSON string when HasDetails is true")
        else:
            try:
                parsed = json.loads(record["Details"])
                if not isinstance(parsed, dict):
                    errors.append("Details JSON must decode to a JSON object")
                else:
                    details_obj = parsed
            except json.JSONDecodeError as exc:
                errors.append(f"Details is not valid JSON: {exc}")

        if schema_uri in registry.validators and details_obj is not None:
            for err in registry.validators[schema_uri].iter_errors(details_obj):
                errors.append(f"Details schema ({schema_uri}) error: {err.message}")
    else:
        if schema_uri != "":
            errors.append("DetailsSchema must be empty when HasDetails is false")
        if record["Details"] != "":
            errors.append("Details must be empty when HasDetails is false")

    if record["HasDetailsSchemaDigest"]:
        digest = record["DetailsSchemaDigest"]
        if not record["HasDetails"]:
            errors.append("HasDetailsSchemaDigest cannot be true when HasDetails is false")
        elif not isinstance(digest, str) or not DIGEST_RE.match(digest):
            errors.append(f"DetailsSchemaDigest '{digest}' must match sha256:<64-hex>")
        elif schema_uri in registry.digests and digest != registry.digests[schema_uri]:
            errors.append(
                f"DetailsSchemaDigest mismatch for {schema_uri}: "
                f"got {digest}, expected {registry.digests[schema_uri]}"
            )
    elif record["DetailsSchemaDigest"] != "":
        errors.append("DetailsSchemaDigest must be empty when HasDetailsSchemaDigest is false")

    code_system = record["CodeSystem"]
    code = record["Code"]

    if code_system == "SAE-J1939":
        if not DECIMAL_UINT8_RE.match(record["ECU"]) or not (0 <= int(record["ECU"]) <= 255):
            errors.append(
                f"ECU '{record['ECU']}' must be decimal source address 0..255 for SAE-J1939"
            )
        if record["HasCode"]:
            match = J1939_CODE_RE.match(code)
            if not match:
                errors.append(f"Code '{code}' must be decimal '<SPN>:<FMI>' for SAE-J1939")
            else:
                spn_c, fmi_c = int(match.group(1)), int(match.group(2))
                if not (0 <= spn_c <= 524287 and 0 <= fmi_c <= 31):
                    errors.append(f"Code '{code}' SPN/FMI out of J1939 range")

    if code_system == "SAE-J2012" and record["HasCode"]:
        if not J2012_SHORT_CODE_RE.match(code):
            errors.append(
                f"Code '{code}' must be uppercase base short form '[P|C|B|U]XXXX' "
                "(Failure Type Byte must not be encoded in Code)"
            )

    if details_obj is not None:
        if schema_uri == URI_J1939:
            if code_system != "SAE-J1939":
                errors.append(f"DetailsSchema {URI_J1939} requires CodeSystem 'SAE-J1939'")
            if "sourceAddress" in details_obj and record["ECU"] != str(details_obj["sourceAddress"]):
                errors.append(
                    f"ECU '{record['ECU']}' must equal Details.sourceAddress "
                    f"'{details_obj['sourceAddress']}'"
                )
            if record["HasCode"] and "spn" in details_obj and "fmi" in details_obj:
                expected_code = f"{details_obj['spn']}:{details_obj['fmi']}"
                if code != expected_code:
                    errors.append(
                        f"Code '{code}' must equal '<spn>:<fmi>' ('{expected_code}')"
                    )

        elif schema_uri == URI_J2012:
            if code_system != "SAE-J2012":
                errors.append(f"DetailsSchema {URI_J2012} requires CodeSystem 'SAE-J2012'")

        elif schema_uri == URI_WWH:
            dtc_fmt = details_obj.get("dtcFormat")
            if code_system not in ("SAE-J2012", "SAE-J1939"):
                errors.append(
                    f"DetailsSchema {URI_WWH} requires CodeSystem 'SAE-J2012' or 'SAE-J1939'"
                )
            elif dtc_fmt and dtc_fmt != code_system:
                errors.append(
                    f"Details.dtcFormat '{dtc_fmt}' conflicts with envelope CodeSystem '{code_system}'"
                )
            if (
                dtc_fmt == "SAE-J1939"
                and record["HasCode"]
                and "spn" in details_obj
                and "fmi" in details_obj
            ):
                expected_code = f"{details_obj['spn']}:{details_obj['fmi']}"
                if code != expected_code:
                    errors.append(
                        f"Code '{code}' must equal '<spn>:<fmi>' ('{expected_code}')"
                    )

    if signal == "Vehicle.Diagnostics.ActiveTroubleCodes":
        if record["HasStatus"] and record["Status"] in ("INACTIVE", "PENDING"):
            errors.append(
                f"Vehicle.Diagnostics.ActiveTroubleCodes must not contain {record['Status']} codes"
            )

    return errors


def validate_snapshot(
    doc: dict[str, Any],
    registry: SchemaRegistry,
) -> list[str]:
    """Validate a mapping of {vss_signal_path: [TroubleCode, ...]}."""
    if not isinstance(doc, dict) or len(doc) != 1:
        return ["Fixture must map a single VSS signal path to a TroubleCode list"]

    signal, codes = next(iter(doc.items()))
    if not isinstance(codes, list) or not codes:
        return [f"Signal '{signal}' must map to a non-empty list"]

    errors: list[str] = []
    seen_keys: set[tuple[str, str, str]] = set()
    for idx, rec in enumerate(codes):
        rec_errors = validate_trouble_code(rec, registry, signal=signal)
        errors.extend(f"[{idx}] {e}" for e in rec_errors)
        key = (str(rec.get("ECU")), str(rec.get("CodeSystem")), str(rec.get("ID")))
        if key in seen_keys:
            errors.append(f"[{idx}] Duplicate (ECU, CodeSystem, ID): {key}")
        seen_keys.add(key)

    return errors

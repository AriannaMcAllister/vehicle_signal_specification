# Copyright (c) 2026 Contributors to COVESA
#
# This program and the accompanying materials are made available under the
# terms of the Mozilla Public License 2.0 which is available at
# https://www.mozilla.org/en-US/MPL/2.0/
#
# SPDX-License-Identifier: MPL-2.0

"""Unit tests for COVESA VSS TroubleCode Details schemas and examples."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
import yaml

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from validator import (  # noqa: E402
    SchemaRegistry,
    URI_J1939,
    URI_J2012,
    URI_WWH,
    validate_snapshot,
    validate_trouble_code,
)

SCHEMAS_DIR = TESTS_DIR.parent
EXAMPLES_DIR = SCHEMAS_DIR / "examples"
EXAMPLES_MD = SCHEMAS_DIR / "examples.md"
ACTIVE_SIGNAL = "Vehicle.Diagnostics.ActiveTroubleCodes"
YAML_BLOCK_RE = re.compile(r"```yaml\n(.*?)\n```", re.DOTALL)


@pytest.fixture(scope="session")
def registry() -> SchemaRegistry:
    return SchemaRegistry(SCHEMAS_DIR)


def _j1939_record(**overrides) -> dict:
    rec = {
        "ID": "0:1569:31",
        "ECU": "0",
        "CodeSystem": "SAE-J1939",
        "HasCode": True,
        "Code": "1569:31",
        "HasDetails": True,
        "DetailsSchema": URI_J1939,
        "HasDetailsSchemaDigest": False,
        "DetailsSchemaDigest": "",
        "Details": json.dumps(
            {
                "spn": 1569,
                "fmi": 31,
                "sourceAddress": 0,
                "lamps": {
                    "malfunction": 1,
                    "redStop": 0,
                    "amberWarning": 1,
                    "protect": 3,
                },
            }
        ),
        "HasStatus": True,
        "Status": "ACTIVE",
        "HasOccurrenceCount": True,
        "OccurrenceCount": 1,
        "HasLastObserved": True,
        "LastObserved": "2026-11-20T10:05:00Z",
    }
    rec.update(overrides)
    return rec


def _wwh_j2012_record(**overrides) -> dict:
    rec = _j1939_record(
        ID="7E8:P2380:73",
        ECU="7E8",
        CodeSystem="SAE-J2012",
        Code="P2380",
        DetailsSchema=URI_WWH,
        Details=json.dumps(
            {
                "dtcFormat": "SAE-J2012",
                "failureTypeByte": 0x49,
                "severity": {
                    "checkImmediately": True,
                    "checkAtNextHalt": False,
                    "maintenanceOnly": False,
                },
                "class": {
                    "class0": False,
                    "class1": True,
                    "class2": False,
                    "class3": False,
                    "class4": False,
                },
                "warningIndicatorRequested": True,
            }
        ),
    )
    rec.update(overrides)
    return rec


def test_schemas_loaded_and_strict(registry: SchemaRegistry) -> None:
    assert set(registry.schemas.keys()) == {URI_J1939, URI_J2012, URI_WWH}
    for uri, schema in registry.schemas.items():
        assert schema.get("type") == "object", uri
        assert schema.get("additionalProperties") is False, uri
        assert registry.digests[uri].startswith("sha256:")


@pytest.mark.parametrize(
    "fixture_path",
    sorted(EXAMPLES_DIR.glob("*.yaml")),
    ids=lambda p: p.name,
)
def test_example_yaml_files_valid(fixture_path: Path, registry: SchemaRegistry) -> None:
    doc = yaml.safe_load(fixture_path.read_text(encoding="utf-8"))
    assert validate_snapshot(doc, registry) == []


def test_examples_markdown_yaml_blocks_valid(registry: SchemaRegistry) -> None:
    blocks = YAML_BLOCK_RE.findall(EXAMPLES_MD.read_text(encoding="utf-8"))
    assert len(blocks) == 4
    for idx, block in enumerate(blocks):
        doc = yaml.safe_load(block)
        assert validate_snapshot(doc, registry) == [], f"examples.md block #{idx}"


@pytest.mark.parametrize(
    "overrides,expected",
    [
        ({"Details": json.dumps({"spn": 1569, "fmi": 31, "sourceAddress": 0})}, "lamps"),
        ({"ECU": "0x00"}, "ECU"),
        ({"Code": "1569-31"}, "Code"),
        ({"HasDetailsSchemaDigest": True, "DetailsSchemaDigest": "sha256:" + "0" * 64}, "digest"),
        ({"Status": "Active"}, "Status"),
        ({"Status": "INACTIVE"}, "ActiveTroubleCodes"),
        ({"Status": "PENDING"}, "ActiveTroubleCodes"),
    ],
    ids=[
        "j1939-missing-lamps",
        "j1939-hex-ecu-mismatch",
        "j1939-code-format",
        "bad-schema-digest",
        "mixed-case-status",
        "inactive-in-active-signal",
        "pending-in-active-signal",
    ],
)
def test_invalid_j1939_and_envelope_cases(
    overrides: dict, expected: str, registry: SchemaRegistry
) -> None:
    errors = validate_trouble_code(_j1939_record(**overrides), registry, signal=ACTIVE_SIGNAL)
    assert any(expected.lower() in e.lower() for e in errors), errors


@pytest.mark.parametrize(
    "overrides,expected",
    [
        ({"Code": "P2380-49"}, "Code"),
        ({"Code": "P238049"}, "Code"),
        ({"Code": "p2380"}, "Code"),
        ({"Details": json.dumps({"dtcFormat": "SAE-J1939", "spn": 1569, "fmi": 31})}, "dtcFormat"),
        (
            {
                "CodeSystem": "SAE-J1939",
                "ECU": "0",
                "Code": "1569:31",
                "Details": json.dumps({"dtcFormat": "SAE-J1939"}),
            },
            "spn",
        ),
        (
            {
                "CodeSystem": "SAE-J1939",
                "ECU": "0",
                "Code": "1569:31",
                "Details": json.dumps(
                    {
                        "dtcFormat": "SAE-J1939",
                        "spn": 1569,
                        "fmi": 31,
                        "lamps": {"malfunction": 1, "redStop": 0, "amberWarning": 0, "protect": 0},
                    }
                ),
            },
            "Additional properties",
        ),
        ({"CodeSystem": "https://vendor.example/dtc"}, "CodeSystem"),
    ],
    ids=[
        "ftb-hyphen-in-code",
        "ftb-concat-in-code",
        "lowercase-j2012-code",
        "codesystem-dtcformat-mismatch",
        "wwh-j1939-missing-spn-fmi",
        "wwh-j1939-forbids-dm1-lamps",
        "wwh-nonstandard-codesystem",
    ],
)
def test_invalid_wwh_cases(
    overrides: dict, expected: str, registry: SchemaRegistry
) -> None:
    errors = validate_trouble_code(_wwh_j2012_record(**overrides), registry, signal=ACTIVE_SIGNAL)
    assert any(expected.lower() in e.lower() for e in errors), errors


@pytest.mark.parametrize(
    "lamp_val,ok",
    [(0, True), (1, True), (2, True), (3, True), (-1, False), (4, False), ("on", False)],
)
def test_j1939_lamp_values(lamp_val, ok: bool, registry: SchemaRegistry) -> None:
    details = {
        "spn": 1569,
        "fmi": 31,
        "sourceAddress": 0,
        "lamps": {"malfunction": lamp_val, "redStop": 0, "amberWarning": 0, "protect": 0},
    }
    errors = validate_trouble_code(
        _j1939_record(Details=json.dumps(details)), registry, signal=ACTIVE_SIGNAL
    )
    assert (errors == []) is ok, errors


@pytest.mark.parametrize(
    "spn,fmi,ok",
    [(0, 0, True), (524287, 31, True), (524288, 0, False), (1569, 32, False)],
)
def test_j1939_spn_fmi_bounds(spn: int, fmi: int, ok: bool, registry: SchemaRegistry) -> None:
    details = {
        "spn": spn,
        "fmi": fmi,
        "sourceAddress": 0,
        "lamps": {"malfunction": 1, "redStop": 0, "amberWarning": 0, "protect": 0},
    }
    errors = validate_trouble_code(
        _j1939_record(Code=f"{spn}:{fmi}", Details=json.dumps(details)), registry
    )
    assert (errors == []) is ok, errors


@pytest.mark.parametrize("status_val", [0, "UNKNOWN", "INACTIVE"])
def test_status_ignored_when_has_status_false(status_val, registry: SchemaRegistry) -> None:
    errors = validate_trouble_code(
        _j1939_record(HasStatus=False, Status=status_val), registry, signal=ACTIVE_SIGNAL
    )
    assert errors == []

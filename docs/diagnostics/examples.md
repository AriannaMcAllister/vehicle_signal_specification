# TroubleCode Details Schemas — Examples

Examples for the `TroubleCode` proposal ([COVESA #951](https://github.com/COVESA/vehicle_signal_specification/pull/951)). Every YAML block below is validated by `pytest docs/diagnostics/tests`.

## Which `DetailsSchema` to use

| Protocol | `CodeSystem` | `DetailsSchema` | `Code` | `ECU` | `Details` fields |
| --- | --- | --- | --- | --- | --- |
| Classic J1939 DM1 (PGN 65226) | `SAE-J1939` | `urn:covesa:vss:diagnostics:sae-j1939:v1` | `"<SPN>:<FMI>"` (decimal) | Decimal SA (`"0"`) matching `sourceAddress` | Required: `spn`, `fmi`, `sourceAddress`, `lamps.*` (`0..3`). Optional: `conversionMethod`. |
| Classic OBD-II / J1979 (Mode 03/07) | `SAE-J2012` | Optional (`""` or `urn:covesa:vss:diagnostics:sae-j2012:v1`) | Base short form (`"P0420"`) | ECU ID (e.g. `"7E8"`) | Usually empty. Optional: `failureTypeByte`. |
| WWH-OBD / J1979-2 `0x19 0x42` (J2012 format `0x04`) | `SAE-J2012` | `urn:covesa:vss:diagnostics:wwh-obd:v1` | Base short form (`"P2380"`); no FTB in `Code` | ECU ID (e.g. `"7E8"`) | Required: `dtcFormat: "SAE-J2012"`. Required when available: `failureTypeByte`, `severity.*`, `class.*`, `warningIndicatorRequested`. |
| WWH-OBD / ISO 27145 `0x19 0x42` (J1939 format `0x02`) | `SAE-J1939` | `urn:covesa:vss:diagnostics:wwh-obd:v1` | `"<SPN>:<FMI>"` | Decimal SA (`"0"`) | Required: `dtcFormat: "SAE-J1939"`, `spn`, `fmi`. Required when available: `severity.*`, `class.*`, `warningIndicatorRequested`. |

**Notes**
- `Vehicle.Diagnostics.ActiveTroubleCodes` carries active/confirmed codes only. Omit permanent DTCs (Mode `0A` / WWH `0x55`) rather than mapping them to `INACTIVE`.
- `TroubleCode.Status` (`uint8`) is only significant when `HasStatus` is `true`; when `false`, its value is undefined.
- `DetailsSchemaDigest` (`sha256:<hex>`) is optional and enables local schema cache/catalog lookup.

---

## SAE-J1939 DM1

Full multi-DTC file: [examples/sae-j1939-dm1.yaml](examples/sae-j1939-dm1.yaml). DM1 lamps are message-scoped (`0`=off, `1`=on, `2`=reserved, `3`=unavailable) and repeated per DTC.

```yaml
Vehicle.Diagnostics.ActiveTroubleCodes:
  - ID: "0:1569:31"
    ECU: "0"
    CodeSystem: "SAE-J1939"
    HasCode: true
    Code: "1569:31"
    HasDetails: true
    DetailsSchema: "urn:covesa:vss:diagnostics:sae-j1939:v1"
    HasDetailsSchemaDigest: true
    DetailsSchemaDigest: "sha256:28c7dccf6bcc89e17cba676c7dd50cfeabed7e34398617fdc98859a52d197dab"
    Details: '{"spn":1569,"fmi":31,"sourceAddress":0,"conversionMethod":0,"lamps":{"malfunction":1,"redStop":0,"amberWarning":1,"protect":3}}'
    HasStatus: true
    Status: "ACTIVE"
    HasOccurrenceCount: true
    OccurrenceCount: 4
    HasLastObserved: true
    LastObserved: "2026-11-18T14:30:22Z"
```

## Classic SAE-J2012 (Mode 03)

Full file: [examples/sae-j2012-classic.yaml](examples/sae-j2012-classic.yaml). `Details` is optional for classic 2-byte DTCs.

```yaml
Vehicle.Diagnostics.ActiveTroubleCodes:
  - ID: "7E8:P0420"
    ECU: "7E8"
    CodeSystem: "SAE-J2012"
    HasCode: true
    Code: "P0420"
    HasDetails: false
    DetailsSchema: ""
    HasDetailsSchemaDigest: false
    DetailsSchemaDigest: ""
    Details: ""
    HasStatus: true
    Status: "ACTIVE"
    HasOccurrenceCount: false
    OccurrenceCount: 0
    HasLastObserved: true
    LastObserved: "2026-11-19T11:45:00Z"
```

## WWH-OBD `0x19 0x42` (J2012 3-byte format)

Full file: [examples/wwh-obd-j2012.yaml](examples/wwh-obd-j2012.yaml). Base short form stays in `Code`; Failure Type Byte (`0x49` = `73`) goes in `Details.failureTypeByte`.

```yaml
Vehicle.Diagnostics.ActiveTroubleCodes:
  - ID: "7E8:P2380:73"
    ECU: "7E8"
    CodeSystem: "SAE-J2012"
    HasCode: true
    Code: "P2380"
    HasDetails: true
    DetailsSchema: "urn:covesa:vss:diagnostics:wwh-obd:v1"
    HasDetailsSchemaDigest: true
    DetailsSchemaDigest: "sha256:795905ac1fe72a20c302643152e57e08fcdd230e00a9f52bed2abf1058927e41"
    Details: '{"dtcFormat":"SAE-J2012","failureTypeByte":73,"severity":{"checkImmediately":true,"checkAtNextHalt":false,"maintenanceOnly":false},"class":{"class0":false,"class1":true,"class2":false,"class3":false,"class4":false},"warningIndicatorRequested":true}'
    HasStatus: true
    Status: "ACTIVE"
    HasOccurrenceCount: false
    OccurrenceCount: 0
    HasLastObserved: true
    LastObserved: "2026-11-20T07:05:12Z"
```

## WWH-OBD `0x19 0x42` (J1939 format)

Full file: [examples/wwh-obd-j1939.yaml](examples/wwh-obd-j1939.yaml). Carries `spn`/`fmi` with WWH `severity`/`class` instead of DM1 lamps.

```yaml
Vehicle.Diagnostics.ActiveTroubleCodes:
  - ID: "0:1569:31"
    ECU: "0"
    CodeSystem: "SAE-J1939"
    HasCode: true
    Code: "1569:31"
    HasDetails: true
    DetailsSchema: "urn:covesa:vss:diagnostics:wwh-obd:v1"
    HasDetailsSchemaDigest: true
    DetailsSchemaDigest: "sha256:795905ac1fe72a20c302643152e57e08fcdd230e00a9f52bed2abf1058927e41"
    Details: '{"dtcFormat":"SAE-J1939","spn":1569,"fmi":31,"severity":{"checkImmediately":false,"checkAtNextHalt":true,"maintenanceOnly":false},"class":{"class0":false,"class1":false,"class2":true,"class3":false,"class4":false},"warningIndicatorRequested":true}'
    HasStatus: true
    Status: "ACTIVE"
    HasOccurrenceCount: false
    OccurrenceCount: 0
    HasLastObserved: true
    LastObserved: "2026-11-20T10:12:45Z"
```

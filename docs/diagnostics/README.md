# TroubleCode Details schemas (proposal)

COVESA-owned JSON Schemas for `TroubleCode.Details` / `DetailsSchema`.

| URI | Use |
| --- | --- |
| `urn:covesa:vss:diagnostics:sae-j1939:v1` | Classic J1939 DM1 |
| `urn:covesa:vss:diagnostics:sae-j2012:v1` | Classic J1979 Mode 03/07 (Details optional) |
| `urn:covesa:vss:diagnostics:wwh-obd:v1` | WWH-OBD / J1979-2 Service 0x19 sub-function 0x42 |

## Examples and validation tests

- Protocol mapping & examples: [examples.md](examples.md)
- Sample YAML payloads: `examples/`
- Validation tests (`pytest`, `jsonschema`, `pyyaml`):

```bash
pytest docs/diagnostics/tests -v
```

Companion to discussion on COVESA/vehicle_signal_specification#951.

# Contracts & Schema Codegen

Canonical Pydantic v2 contracts live under [packages/contracts/src/robotops_contracts/](../../packages/contracts/src/robotops_contracts/).

## Exporting Schemas & TypeScript Definitions

```bash
.venv/bin/robotops contracts-export
# Or via Python helper:
.venv/bin/robotops-export-contracts
```

This writes:
- `packages/contracts/schemas/*.schema.json` (11 model schemas)
- `packages/contracts/schemas/MissionFSM.json` (complete 16-state transition map)
- `packages/contracts/ts/contracts.ts` (strict zero-`any` TypeScript definitions imported by `web/`)

`tests/unit/test_community_enterprise_boundary.py` (`test_checked_in_contracts_match_code_generators`) verifies checked-in files match generator outputs byte-for-byte.

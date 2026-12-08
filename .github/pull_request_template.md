## Summary

## Checklist
- [ ] Changes stay strictly within Community Core (`Sensifai-BV/sensios`); no Enterprise proprietary imports or features were introduced.
- [ ] No GPL/AGPL runtime dependencies, secrets, `.env` values, binary weights, or local workstation paths were added.
- [ ] Contracts (`packages/contracts/schemas/` and `packages/contracts/ts/contracts.ts`) remain synchronized (`scripts/check_boundaries.py`).
- [ ] Documentation links and factual status tags (`VERIFIED`, `IMPLEMENTED`, `EXPERIMENTAL`, `PLANNED`, `BLOCKED`, `NOT SUPPORTED`) were verified (`scripts/check_docs.py`).
- [ ] Unit, integration, or E2E verification commands were executed and summarized accurately in this PR.

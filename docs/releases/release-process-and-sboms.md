# Release Engineering & CycloneDX SBOMs

## Versioning Policy

- Python distributions use PEP 440 identifiers matching release tags (`1.0.0rc1` -> `1.0.0-rc.1` SemVer across `web/package.json` and release bundles).
- Community dependencies are locked deterministically in `uv.lock` and exported to [deploy/requirements.community.txt](../../deploy/requirements.community.txt) for `deploy/Dockerfile.control`.
- Web dependencies are locked in [web/package-lock.json](../../web/package-lock.json).

## Generated CycloneDX SBOMs (`sbom/`)

`Sensifai-BV/sensios` includes Community-only CycloneDX SBOM files generated during RC1 verification:
- [sbom/robotops-community-control-image.cdx.json](../../sbom/robotops-community-control-image.cdx.json)
- [sbom/robotops-community-runtime.cdx.json](../../sbom/robotops-community-runtime.cdx.json)
- [sbom/robotops-web-image.cdx.json](../../sbom/robotops-web-image.cdx.json)

*(Enterprise image SBOMs live strictly inside `Sensifai-BV/sensios-enterprise/sbom/`.)*

## CI Supply-Chain Gates

- `.github/workflows/ci.yml`: Runs `ruff`, `mypy --strict`, Python tests, `pip-audit --local --skip-editable`, `npm audit --omit=dev`, Playwright + `axe-core`, and `docker compose config -q`.
- `.github/workflows/boundary-and-docs.yml`: Executes `scripts/check_boundaries.py` and `scripts/check_docs.py`.
- `.github/workflows/release-dry-run.yml`: Builds Community control (`Dockerfile.control`) and Web (`Dockerfile.web`) OCI images without publishing.

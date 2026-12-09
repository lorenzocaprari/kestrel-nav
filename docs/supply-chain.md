# Supply chain (V0-11)

Every CI run produces CycloneDX SBOMs and a CVE report once the dev image exists. The `supply-chain` job needs that image and runs beside the test jobs. A finding in the image does not change test results. The job still fails the workflow on a Critical finding that has a fix.

Artifacts stay on the workflow run for 90 days. They are not pushed to a registry, attached to a release, or signed. Release signing comes later.

## What is generated

| File | Source |
|---|---|
| `sbom/conan-root.cdx.json` | Conan 2.34 `cyclone_1.6` deployer on the root `conan.lock`, profile `gcc` |
| `sbom/conan-core-only.cdx.json` | Same deployer on `conan/core-only/conan.lock`, same profile |
| `sbom/image.cdx.json` | Syft v1.57.2 run inside the already-pulled dev image |
| `sbom/repo.cdx.json` | Syft on the repository |
| `sbom/grype-*.json` | Grype scan of each SBOM |
| `sbom/summary.md` | Counts and the failing or warning lines |

Profiles share the root lockfile's recipe revisions, so one gcc graph is enough for the Conan SBOM. The core-only lockfile is a second, smaller graph (Eigen and Catch2) and gets its own file.

Python (`kestrel_eval/uv.lock`) and Rust (`kestrel_guard/Cargo.lock`) are in the repository SBOM. Syft reads both lockfiles in one scan, and Grype already consumes that CycloneDX file, so there is no second SBOM tool.

The repository SBOM uses `anchore/sbom-action` v0.24.4. The image SBOM uses the Syft v1.57.2 binary from `anchore/syft` pinned by digest, run inside the dev image so the runner does not store a second copy of it. That scan uses Syft's image cataloger set, so it records packages installed in the image and skips lockfiles checked into the PX4 tree. Grype is `anchore/scan-action` v7.4.3 (Grype v0.122.1). The actions are pinned by commit SHA.

Conan components carry name, version, and a `pkg:conan/...` purl. The deployer records the recipe revision on `bom-ref` (`?rrev=`). `scripts/conan-sbom` copies that revision onto the purl and a `conan:recipe_revision` property. License is included when the recipe declares one.

Locally, with the dev image already pulled:

```sh
./scripts/ci-in-image "$IMAGE" ./scripts/conan-sbom sbom
```

## Where to find the artifacts

Open the workflow run, then Artifacts, then `supply-chain`. Retention is 90 days. The same summary is written to the job's step summary.

## CVE policy

`scripts/check-cve-report` fails the job when a finding is Critical and a fix version exists, unless the allow-list covers that id and package. High findings are warnings in the summary and do not fail the job. A Critical finding with no fix is reported and does not fail the job.

`scripts/check-vuln-allowlist` fails the job if an entry is missing `id`, `package`, `reason`, `owner`, or `expires`, or if `expires` is before today (UTC). An entry that expires today still passes.

## Adding an allow-list entry

Edit `security/vuln-allowlist.yaml`:

```yaml
entries:
  - id: CVE-YYYY-NNNN
    package: package-name
    reason: why this stays, and what removes it
    owner: Name
    expires: YYYY-MM-DD
```

`package` is the artifact name Grype prints, not a purl. The pull request should say why the finding is accepted and who will drop the entry. Do not add an entry to silence something that should be upgraded. An expired entry fails CI even when the CVE is gone from the scan.

## Renovate

`renovate.json` is configuration only. It does not install the Renovate app or change repository settings.

Managers: Conan (root `conanfile.py` and `conan/core-only/conanfile.py`), Dockerfile base images, Cargo, PEP 621 / uv (`kestrel_eval/pyproject.toml` and `uv.lock`), and GitHub Actions. Dockerfile updates pin `ros:jazzy` by digest. Actions stay pinned by commit SHA. Minor and patch updates are grouped per ecosystem. Nothing is automerged. The schedule is weekly (before 06:00 UTC on Monday) and the dependency dashboard is on.

Pins in the private roadmap `architecture/stack.md` are the reference. A major bump that moves one of those pins needs an ADR.

Dependabot version-update config is not in this repo, so it does not open a second set of version PRs. Leave the GitHub dependency graph and Dependabot alerts enabled.

Review a Renovate pull request like any other change. Read the changelog. When a Conan pin moves, regenerate `conan.lock` and, if Eigen or Catch2 moved, `conan/core-only/conan.lock` inside the dev image before merging. Majors that change a `stack.md` pin wait for an ADR.

## Required check

After this job has run on the repository, add `supply-chain` as a required status check in the branch rules. That is a repository setting. Do it by hand.

## Out of scope

The Cyber Resilience Act vulnerability-handling process (disclosure and reporting deadlines) is not part of V0-11. It arrives later. Signing, attestation, and publishing SBOMs are also later. `scripts/check-licenses` is unchanged.

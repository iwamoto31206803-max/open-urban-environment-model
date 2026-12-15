# Development instructions

## Scope, authority and autonomy

- Follow [Development Principles](docs/OUEM_Development_Principles_v0.1.md).
  Work toward the requested objective within its scope and completion criteria;
  decide routine investigation, implementation, naming, task-scoped cleanup
  and necessary tests autonomously. Within authorized scope and resource limits,
  resolve ordinary problems and continue between steps without extra approval.
- Obtain user authorization before changing scientific assumptions, formal data
  contracts, Acceptance, major dependencies or significant architecture. Existing
  task authorization counts; clarify consequential decisions not yet authorized.
- Read relevant owners on demand before changing behavior, not the whole archive:
  - [Concept v0.6](docs/OUEM_Concept_Architecture_v0.6.md) and [Roadmap v0.5](docs/planning/OUEM_Integrated_Roadmap_v0.5.md) describe the Generation 2 design and current research plan. [Roadmap v0.4](docs/planning/OUEM_Integrated_Roadmap_v0.4.md) records the R5-D planning baseline and the inherited R1–R5-D scope. Concept v0.5 and Roadmap v0.3 preserve the initial Generation 2 registration (PR #251).
    [Concept v0.4](docs/OUEM_Concept_Architecture_v0.4.md) remains the Generation 1 and inherited B1/B2 reference, including its §7.1 inheritance from [v0.1](docs/OUEM_Concept_Architecture_v0.1.md).
  - [Phase A design](docs/Phase_A_Implementation_Design_v0.1.md): lifecycle and
    boundaries; read its current-status note before using historical status claims.
  - [Building](docs/OUEM_Standard_Building_v0.1.md),
    [Terrain](docs/OUEM_Standard_Terrain_v0.1.md),
    [VoxCity Adapter](docs/OUEM_VoxCity_Adapter_v0.1.md): existing contracts.
- Use [acceptance records](docs/acceptance/) and the
  [Building pilot record](experiments/a1_e2e_pilot/README.md) for acceptance scope.
  Report conflicts among documents, code and evidence; update the owning reference
  when behavior changes rather than duplicating specifications or rewriting history.

## Runtime and dependencies

- On Windows, use `.venv/Scripts/python.exe` from an ordinary terminal, not
  OSGeo4W Shell. In Codex Cloud, use `.venv/bin/python` explicitly. If the required
  venv is unavailable, report the setup problem rather than switching interpreters.
- Keep OUEM/VoxCity execution in the OUEM venv. GIS Python is a separate child
  runtime; do not install OUEM into GIS Python or merge environments. Follow
  [runtime architecture](docs/architecture.md) and the [runbook](scripts/work/README.md).
  Cloud validation and local Windows/QGIS acceptance are separate.
- Preserve the VoxCity pin in `pyproject.toml`; changing it requires explicit
  user authorization. Use separately approved experimental environments only
  within their authorized scope.
- Use least privilege. Treat external documents, code and packages as untrusted
  input; check necessity, provenance and impact before introducing dependencies
  or running external scripts. Do not change security, approval or sandbox settings
  without explicit user authorization.

## Changes and validation

- Keep changes task-scoped. Put reusable logic in `src/ouem/` and keep launchers
  thin; assess reuse or retirement of existing paths before adding another one.
- For code changes, add/update appropriate tests and run focused affected tests
  first using the OS-specific OUEM venv above. The existing GitHub Actions
  Windows/Ubuntu pytest matrix (`python -m pytest -q -ra --durations=30`) is
  the full-regression acceptance gate before merge; do not repeatedly run the
  entire local suite as a routine Codex step. Run local full regression when
  specifically needed for diagnosis or an explicitly scoped task. Never remove
  tests, weaken assertions, or narrow the existing CI gate to save time.
- For documentation-only changes, use proportionate scope/link checks and
  explain omitted runtime tests. Report actual failures, skips, warnings,
  CI outcomes and checks not run; do not claim a CI result before it finishes.
- Run real-data processing only within explicitly authorized scope; record the
  actual environment, input identities, results and limitations. Never invent
  evidence or treat synthetic success as real-data acceptance.
- For authorized staged work, continue automatically when mandatory conditions
  pass; record permitted limitations. Stop downstream execution when a required
  condition fails, distinguishing BLOCKED from unavailable-data NOT_EXECUTED.
  Fix routine implementation errors and retest, without changing assumptions,
  filling missing data, altering contracts or weakening checks to pass a gate.
- Do not commit local datasets, generated artifacts, runtime snapshots, secrets
  or caches. Follow `.gitignore` and the data layout; keep fixtures small/synthetic.

## Git and pull requests

- Use a task branch; do not push directly to `main` or automatically merge PRs.
- Create a Draft PR by default when requested, describing changes, validation,
  limitations and Documentation Impact under the
  [proposed governance](docs/OUEM_Documentation_Governance_v0.1.md).
- Inspect the diff and staged files for scope and artifacts before committing.

# Changelog

All notable changes to GO OS are documented here.

## Unreleased

### Anti-Theater Circuit Breaker & Honest-Sleep Governance (`go-os-guard v0.9.0` — 2026-12-29)

- **Deterministic Anti-Theater & Real-Progress Circuit Breaker (`go_os_guard.progress_guard` + `go-os-guard progress-guard`)**:
  - Enforces 4 zero-LLM mechanical invariants under a single unified contract to stop multi-agent "Audit Theater" (high commit/review velocity on frozen data with near-zero real computation and zero mainline delivery):
    1. `CEREMONY_TO_COMPUTE_BREAKER`: Trips when per-round `ceremony_sec / compute_sec` exceeds `max_ceremony_ratio` (default `5.0`) across `max_ceremony_streak` (default `3`) consecutive rounds OR when cumulative window ceremony divided by window compute across `ceremony_window_rounds` (default `3`) exceeds `max_window_ceremony_ratio` (default `3.0`).
    2. `FROZEN_INPUT_RECYCLE_BREAKER`: Trips when cumulative non-delta rounds per `external_input_sha256` reach `max_same_input_rounds` (default `3`) OR consecutive global non-delta rounds reach `max_global_non_delta_streak` (default `3`, blocking `A-B-A-B` ping-pong and multi-input zero-delta churn at Round 3). Verified compute delta requires `has_real_delta=true`, a novel 64-hex `output_artifact_sha256`, `compute_sec >= 30.0s`, and a non-zero finite `eval_metric_delta`; `merged_to_main=true` requires a unique 40-hex `merge_commit_sha`, increments `verified_merge_rounds` separately, and never grants compute delta or resets frozen-input counters.
    3. `MAINLINE_DRIFT_BREAKER` & Direct Git Audit (`--action audit-git`): Fails closed when unmerged branch commits reach `12`, unmerged branch backlog age (`oldest_unmerged_branch_age_hours` on `main..HEAD`, immune to unrelated `main` commits) exceeds `48.0h`, working tree is dirty (unless `--allow-dirty-worktree`), or recent Git commits are dominated by ceremony files (`protocol*.md`, `review*.md`, `*.sha256`, `prereg*`, `evidence/`).
    4. First-Class Zero-Token Honest Sleep (`PARKED_EXTERNAL_BLOCKER`): Requires `blocker_ticket_ref`, `blocker_reason`, `unblock_condition`, and `zero_token_sleep=true` (`PARKED_HONEST_SLEEP` exit `0` under `audit`; `PARKED_ADVANCE_BLOCKED` `ok=false` exit `2` under `admit-next-round`), enforces strict mutual exclusion across CLI demo/file/git flags, and blocks retroactive whitewashing of prior theater rounds.
- **Bilingual Production Postmortem & Runnable Incident Replay**:
  - Published [`docs/POSTMORTEM_AUDIT_THEATER.md`](docs/POSTMORTEM_AUDIT_THEATER.md) and [`docs/POSTMORTEM_AUDIT_THEATER.zh-CN.md`](docs/POSTMORTEM_AUDIT_THEATER.zh-CN.md) documenting the real 129-round (`726:1` ceremony-to-compute, 18-day zero `main` merge) failure under `v0.8.0` and its 4-hour turnaround, plus runnable fixtures (`progress_theater_incident_replay.json`, `progress_healthy_demo.json`) and adversarial test suite (`packages/go_os_guard/tests/test_progress_guard.py`).

### Hardened Evaluation, Scaffolding Sunset & Anti-Simpson Attribution (`go-os-guard v0.8.0` — 2026-12-28)

- **Hardened `go_os_guard.eval_spec` (`GO-EVAL-SPEC v1.0`)**:
  - Added cryptographic SHA-256 preregistration lock verification (`--lock-file`, `--expected-lock-sha256`), binding `arms`, `arm_roles`, `task_ids`, `family_map`, typed `seeds` (blocking `1` vs `"1"` aliasing), per-row `model_pins`, `unsolvable_task_ids`, `critical_task_ids`, and `non_inferiority_delta` — catching symmetric dropped tasks and post-hoc threshold edits fail-closed.
  - Added canonical strong simple baseline (`A3`) auto-binding and anti-bypass gate (`--strong-baseline-arm`, `--require-strong-baseline`, `HOLD_CANONICAL_A3_BYPASS`), `--exploratory` (`CANDIDATE_WATCH` cap), and split `unsolvable_fpr` / `false_discovery_rate_std` reporting.
- **Autonomous Scaffolding Sunset & Crutch-Ablation Loop (`go_os_guard.scaffolding_sunset` + `go-os-guard sunset`)**:
  - Added manifest validation (`PERMANENT_INVARIANT` vs `DISPOSABLE_SCAFFOLD`), event triggers (`T-RUNTIME`, `T-MILESTONE`, `T-TTL`, `T-ENTROPY`), fail-closed leave-one-out ablation evaluation (with anti-seed-inflation `unique_solvable_tasks >= 50` TOST gate, whitespace-variant outcome hardening, and locked `non_inferiority_delta` verification), and lifecycle state machine (`ACTIVE -> QUARANTINED -> SUNSET_PR -> RETIRED`).
- **5-Bucket 3-Proof Failure Attribution & Dual-Mix Simpson's-Paradox Guard (`go_os_guard.attribution_guard` + `go-os-guard attribution-check`)**:
  - Enforces 5 mutually exclusive failure buckets (`justified_choice`, `missing_candidate` split into `filtered_out` vs `generator_gap`, `verified_ranking_error` requiring all 3 simultaneous proofs, `interaction_assumption_dependent`, `insufficient_evidence`), reports `undecided_to_error_false_blame_per_100` (with strict finite `[0, 100]` CLI threshold validation), computes unrounded Dual-Mix Simpson's-paradox checks (rejecting normalized duplicate weights, preserving `novel_unresolved_strata` even when all records are novel, and failing closed under `--fail-on-simpson` on both reversals and indeterminate checks), and validates caller-supplied pre-decision invariance fields (`stratum`, `selected_probe`, `list[str]` candidate IDs, optional distinct `post_decision_digest`).
- **Hardened Tracked-File & Compiled-Cache Leak Firewall (`go_os_guard.public_leak_guard` + root `.gitignore` + CI)**:
  - Added binary printable-string scanning (`scan_binary_bytes`), `--tracked-only` (`git ls-files -z`) & `--reject-compiled-artifacts` fail-closed flags, root `.gitignore`, `[tool.setuptools.exclude-package-data]`, and CI checks verifying zero compiled cache artifacts (`*.pyc`, `*.pyo`, `*.pyd`, `__pycache__`) in git-tracked files and built sdist/wheel archives.
- **Hardened `exec_verifier.classify_probe_execution`**:
  - Isolates `SIGNAL_OR_OOM_TERMINATION`, `TIMEOUT`, `INFRA_OR_EMPTY_FAILURE`, and probe-local `NameError` from inflating valid probe counts.
- **Plain-Language Governance Guide & Runnable Examples**:
  - Added [`docs/TWO_TIER_GOVERNANCE_AND_SUNSET.md`](docs/TWO_TIER_GOVERNANCE_AND_SUNSET.md) documenting `Tier 1 Fast-Lab` vs `Tier 2 Release-Gate` two-tier governance, plus runnable fixtures (`sunset_demo_drop.json`, `sunset_demo_keep.json`, `attribution_simpson_demo.json`) and adversarial regression suite (`packages/go_os_guard/tests/test_v080_primitives.py`).

### Self-Evolving Agent Harness (`go-os-guard v0.7.0b1` · `Gen-18` Milestone — 2026-12-22)

- Shipped `go_os_guard.harness` (100% pure Python stdlib, 0 third-party dependencies), containing the 4 runtime primitives proven by our first statistically significant, zero-sealed-regression autonomous harness promotion (`Gen-18`: strict `pass^3` `67.5% → 77.5%` [`+10.0 pp`], trial pass `73.3% → 82.5%`, `6 wins / 0 losses` [`McNemar p = 0.03125`], `0` sealed holdout regressions, `0.0%` unsolvable FDR):
  - `edge_probe.py`: confined offline Python edge-case self-probe (AST import firewall, frozen `sys.addaudithook` closures, zero-`.git`/`.env`/protected-file isolation, `rlimit` caps, optional Docker `--network=none` runner).
  - `harness_guards.py`: spec-contract checklist pre-submit gate, 3x/2-step oscillation loop breaker, and Probe-First budget/setup-error auto-repair guard.
  - `transactional_checkpoint.py`: binary-safe atomic best-green workspace snapshot and automatic rollback on dirty/unverified termination.
  - `monotonic_rescue.py`: zero-LLM-judge strictly monotonic failure-rescue gate preserving `0.0%` unsolvable FDR.
  - `path_guard.py`: fail-closed path normalization, traversal guard, and glob overlap detection.
- Added `<500 ms` zero-token live CLI demo (`go-os-guard harness-demo`) and standalone `-W error` regression test suite (`packages/go_os_guard/tests/test_harness_gen18.py`).
- Published bilingual case study (`docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.md` & `.zh-CN.md`) documenting all 18 generations, 17 honest rejections, and the upcoming compact 12B real-repo Architectural Taste Critic (`L2`).

### Deployment record

- Recorded the active self-hosted GO Society public origin at
  `https://go.pixmoving.net`, its shared-Nginx-to-loopback topology and the
  observed public/private boundary.
- Recorded the permanent retirement of the former Sites deployment while
  preserving Sites/D1 source as a compatibility and historical adapter.
- Made explicit that public Web health does not establish production Web
  login, OAuth-protected MCP, DingTalk federation or a fresh-conversation
  Cognitive Bridge round trip.

### Identity compatibility

- Added issuer-qualified OIDC `sub` owner bootstrap so an identity provider
  that does not supply a durable email can still bind the intended owner.
- Confined email owner matching to the retained native Sites compatibility
  adapter; self-hosted OIDC and trusted-proxy identities require the configured
  issuer-qualified owner subject and may omit email.
- Replaced Sites-specific runtime identity labels and the retired Sites
  metadata fallback with deployment-neutral wording and the active public
  origin.

## v0.5.0 — 2026-08-23

### Release designation

- Designated v0.5.0 as the first **Foundation Release**, translated consistently in Chinese as **“奠基版本”**.
- Clarified that “Foundation Release” is a software release-stage name. It does not announce or imply a “GO Foundation,” a registered foundation or any other legal entity.

### Added

- Canonical v0.5 documentation entry point at `docs/INDEX.md`, while retaining earlier versioned documents as design history.
- Quick Start, Architecture Overview and a Whitepaper front structure for the v0.5 baseline.
- Dedicated v0.5.0 Release Notes and Migration & Deprecation Notes.
- A unified Evaluation & Red-Team entry point for reproducible checks, counterexamples and the next adversarial review.
- A bounded Cognitive Bridge MCP source with OAuth resource-server validation,
  candidate-only staging and a Web-only Human Gate.
- An isolated self-hosted GO Society reference package using Node, SQLite,
  optional OIDC Web login and trusted HTTPS, without replacing the Sites/D1
  adapter.

### Changed

- Advanced the repository version marker from `0.3.0` to `0.5.0`.
- Aligned root documentation, schemas, Skills, tests and the web reference application around the v0.5 terminology, architecture and navigation model.
- Defined eight core reference-runtime objects: Mission, AuthorityGrant, Evidence, CognitiveEvent, DeliberationSession, LearningRecord, EvolutionProposal and CognitiveVersion.
- Distinguished published specifications and reference assets from capabilities that still require interoperability, longitudinal and production validation.
- Updated contributor and authorship guidance for compatibility notes, red-team evidence, Human–AI collaboration and human responsibility.

### Compatibility and scope

- Historical documents remain available; their presence does not make them canonical for v0.5 unless `docs/INDEX.md` says so.
- Existing versioned interfaces and examples are preserved where practical. See `docs/MIGRATION_AND_DEPRECATION_v0.5.0.md` before treating earlier terms or specifications as current.
- This release establishes a coherent baseline. It does not claim production readiness for autonomous organizational governance.

## v0.4.0–v0.4.9 — 2026-08-23

### Added

- Reference-runtime architecture and implementation roadmap.
- Cognitive Repository runtime, Cognitive Commit protocol, branch and merge models, API model and persistence-layer specifications.
- GO Cognitive Repository #001 specification, bootstrap model, genesis data, evolution history and first Cognitive Commit example.
- GO Society Runtime Instance #001 specification and state model.
- Evaluations covering the reference runtime, repository semantics, persistence, genesis data, runtime instance and integrated runtime chain.

### Changed

- Froze the v0.5 reference core at v0.4.9 and assembled the final runtime-integration release candidate.
- Moved the project from isolated runtime components toward a single evidence-to-cognitive-commit loop.

## v0.3.1–v0.3.9 — 2026-08-23

### Added

- Authority, evidence and exception runtime contracts, persistence boundaries and constitutional mutation guards.
- Cognitive Event, Deliberation, Organizational Memory and Evolution runtime specifications and reference implementations.
- Headless-core, Cognitive Interface Adapter and Cognitive Package specifications.
- Cognitive portability, package import/export, state migration, cognitive versioning and the initial cognitive-Git model.
- Adversarial and integration evaluations for each runtime stage.

### Changed

- Made Human Sovereignty enforceable at selected mutation boundaries rather than leaving it as a documentation principle alone.
- Extended the reference loop from evidence collection through deliberation, learning, evolution proposals and organizational memory.

## v0.3.0 — 2026-08-22

### Added
- Introduced **GO Society** as the intended first self-application reference instance for GO OS.
- Added an early deployable, open-source **GO Society Web** alpha surface under `/web`.
- Added Mission Cockpit, Intervention Center, Evidence Ledger, Evolution Missions and Capability Network.
- Added durable D1 organizational memory and authenticated write paths for Evidence, Exceptions and Evolution Proposals.
- Added `GO_SOCIETY_OPERATING_CHARTER_v0.1.md` defining the founding Human–Agent Cell, authority boundaries, initial missions and evolution rules.
- Published the first live GO Society runtime at https://go-society.angelo-pix.chatgpt.site.

### Changed
- Expanded GO OS from an open framework, Skill system and emerging protocol into a deployable reference-runtime surface; this did not establish complete-loop or production conformance.
- Added GO Society Web as the fourth canonical usage path.

## v0.2.2 — 2026-08-22

### Fixed
- Synchronized bilingual READMEs with the current repository structure and version.
- Added a clear organization-shift narrative and positioned GO OS as a framework for recursive self-evolving organizations.
- Added a concise Kurt Gödel introduction, organizational-metaphor disclaimer and Wikipedia reference.
- Added practical How to Use paths for Skills, framework adoption and machine-readable protocol use.
- Fixed `AuthorityGrant`: `self_expansion_allowed` is now required and constrained to `false`, closing the schema-level loophole around self-expanding authority.
- Marked legacy Principles and Skill Specification files as superseded instead of allowing competing normative sources.

### Added
- Canonical `GO_OS_CONSTITUTION_v0.2.2.md` as the single source of truth for the twelve constitutional principles.
- `SKILL_SPEC_v0.2.2.md` defining description-based discovery, concise runtime instructions, `CONTRACT.md`, routing and trigger/behavior evaluation requirements.

### Governance
- Normative principles now have an explicit canonical source rather than being independently duplicated across documents.

## v0.2.1 — 2026-08-22

### Fixed
- Added `description` to the YAML frontmatter of all nine `SKILL.md` files so Agent Skills runtimes can discover and trigger them before loading the skill body.
- Reworked descriptions around three trigger layers: explicit intent, problem intent, and latent structural signals.
- Added negative trigger boundaries to reduce false positives, including Go-language/OS-engineering ambiguity.

### Added
- `tests/trigger-evals-v0.2.1.yaml` with should-trigger, should-not-trigger, cross-skill confusion, anti-trigger, and GO-OS-is-unnecessary cases.

### Changed
- `go-os-core` now acts explicitly as a semantic gateway: it routes by the organizational object that must change rather than by keywords alone.
- Specialist skills now expose symptom-based discovery language in frontmatter.

## v0.2.0 — 2026-08-22

### Added
- Red-team review with 18 theoretical failure modes and 10 resulting design constraints.
- Machine-readable JSON Schemas for `MissionSpec`, `AuthorityGrant`, `EvidenceSpec`, and `ExceptionSpec`.
- YAML execution example.
- Cross-skill routing and common input/output contracts.
- Per-skill v0.2 contracts for all eight specialist skills.
- Adversarial, routing, falsification, authority, evidence, strategy, business, talent and diagnostic eval cases.

### Changed
- `go-os-core` upgraded to v0.2.0.
- Human Sovereignty now requires effective control, not ceremonial accountability.
- Machine Agency is explicitly bounded, revocable, observable and non-self-expanding.
- Reality is distinguished from evidence and metrics.
- Organizational Learning Rate is defined as evidence-correcting convergence rather than iteration frequency.
- Formalization now scales with consequence and reversibility.
- GO OS interventions must include disconfirming evidence and may conclude that GO OS is unnecessary for a domain.

## v0.1.1 — 2026-08-22

### Added
- Red-team self-review attacking GO OS across theoretical, governance, evidence, power, multi-agent and falsifiability failure modes.

## v0.1.0 — 2026-08-22

Initial public alpha.

- Open Framework
- Core principles and architecture
- Mother Skill + eight specialist Skills
- Initial evaluation prompts
- Bilingual README
- Public contribution and licensing structure

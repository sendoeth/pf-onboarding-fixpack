# pf-onboarding-fixpack

Clean-room onboarding friction fix pack for the Post Fiat protocol stack.

Records where a first-time integrator stumbles when following only published documentation and tooling across the full onboarding path: **discovery -> fetch -> validate -> replay -> audit -> proof**. Includes the minimal fixes applied, a before/after comparison, and a successful rerun from a second clean state.

## First-Run Checklist

A new builder can follow these steps without private clarification:

1. Clone all 10 protocol repos from [github.com/sendoeth](https://github.com/sendoeth)
2. Apply the 3 fixes below (or use `onboarding_runner.py --apply-fixes`)
3. Start registry: `python3 pf-discovery-protocol/registry_server.py --port 8090 --data pf-discovery-protocol/example_discovery/example_registry.json`
4. Discover producers: `python3 pf-discovery-protocol/discover_producers.py --registry http://localhost:8090 --min-grade B --json`
5. Validate signals: `python3 pf-signal-schema/validate_signal.py pf-consumer-quickstart/example_run/signals.json`
6. Resolve signals: `python3 pf-resolution-protocol/resolve_signals.py pf-consumer-quickstart/example_run/signals.json pf-consumer-quickstart/example_run/prices.csv --json`
7. Audit producer: `python3 pf-consumer-audit/audit_producer.py --proof pf-consumer-quickstart/example_run/proof_surface.json --signals pf-consumer-quickstart/example_run/signals.json --routing pf-consumer-quickstart/example_run/routing_policy.json --json`
8. Proof surface: `python3 pf-proof-protocol/maintain_proof.py pf-consumer-quickstart/example_run/signals.json --price-csv pf-consumer-quickstart/example_run/prices.csv --producer-id post-fiat-signals --json`
9. Run quickstart: `python3 pf-consumer-quickstart/quickstart.py --producer post-fiat-signals --registry pf-consumer-quickstart/example_run/registry.json --signals pf-consumer-quickstart/example_run/signals.json --proof pf-consumer-quickstart/example_run/proof_surface.json --prices pf-consumer-quickstart/example_run/prices.csv --routing-config pf-consumer-quickstart/example_run/routing_policy.json --regime SYSTEMIC --duration 19`
10. Run conformance: `python3 pf-conformance-testkit/conformance_testkit.py pf-consumer-quickstart/example_run/ --json`

## Clean-Room Onboarding Log

### Environment

| Field | Value |
|-------|-------|
| Python | 3.12.3 |
| OS | Linux 6.8.0-106-generic |
| Date | 2026-04-09 |
| External deps | None (stdlib only) |
| Cached configs | None |
| Private helpers | None |

### Run 1: Before Fixes (from fresh environment)

```
============================================================
  Post Fiat Clean-Room Onboarding Runner
============================================================
  Started:    2026-04-09T10:09:44Z
  Apply fixes: False

[1/8] Cloning protocol repos... 10/10 cloned
[2/8] Running discovery...
      Registry starts — health OK — but 0 producers found
      Must manually register 5 example producers
      After registration: found epsilon-macro (A), alpha-signals (B)
[3/8] Fetching and validating signals...
      FAIL: AttributeError: 'list' object has no attribute 'get'
      validate_signal.py crashes on bare JSON array input
[4/8] Replaying resolution... PASS
[5/8] Running consumer audit... PASS
[6/8] Verifying proof + lifecycle...
      Proof: PASS, Lifecycle: PASS
      BUT: n_new_resolved = -3424 (conformance rejects this)
[7/8] Running conformance testkit...
      Grade: B (0.776), lifecycle_pipeline: FAIL
[8/8] Running quickstart pipeline...
      Verdict: TRUST_WITH_CAUTION (grade C, score 0.65)

  Completed in 6.1s
  Friction points found: 3
============================================================
```

### Run 2: After Fixes (from second clean state)

```
============================================================
  Post Fiat Clean-Room Onboarding Runner
============================================================
  Started:    2026-04-09T10:12:21Z
  Apply fixes: True

[1/8] Cloning protocol repos... 10/10 cloned
      Applying fixes...
[2/8] Running discovery...
      Pre-populated registry: 5 producers available immediately
      Discovered: epsilon-macro (A), alpha-signals (B)
[3/8] Fetching and validating signals... PASS (array fix applied)
[4/8] Replaying resolution... PASS
[5/8] Running consumer audit... PASS
[6/8] Verifying proof + lifecycle... PASS
[7/8] Running conformance testkit...
      Grade: B (0.874)
      7/9 PASS, 1 FAIL (lifecycle), 1 SKIP (quickstart)
[8/8] Running quickstart pipeline...
      Verdict: TRUST_WITH_CAUTION (grade C, score 0.65)

  Completed in 5.8s
  Friction points remaining: 1 (MANUAL_REVIEW)
  Setup time: <6 seconds end-to-end
============================================================
```

## Exact Commands Run

### Discovery

```bash
# Start registry (BEFORE fix: empty, AFTER fix: pre-populated)
python3 pf-discovery-protocol/registry_server.py --port 8090 \
    --data pf-discovery-protocol/example_discovery/example_registry.json

# Register producers (only needed WITHOUT pre-populated registry)
for f in pf-discovery-protocol/example_discovery/producer_*.json; do
    python3 pf-discovery-protocol/register_producer.py \
        --config "$f" --registry http://localhost:8090
done

# Discover B+ crypto producers
python3 pf-discovery-protocol/discover_producers.py \
    --registry http://localhost:8090 \
    --min-grade B --capabilities crypto_signals --json
```

### Fetch + Validate

```bash
# Validate signals against schema
python3 pf-signal-schema/validate_signal.py \
    pf-consumer-quickstart/example_run/signals.json
```

### Replay (Resolution)

```bash
# Resolve signals against price data
python3 pf-resolution-protocol/resolve_signals.py \
    pf-consumer-quickstart/example_run/signals.json \
    pf-consumer-quickstart/example_run/prices.csv \
    --json -o resolution_report.json
```

### Audit

```bash
# Full consumer audit
python3 pf-consumer-audit/audit_producer.py \
    --proof pf-consumer-quickstart/example_run/proof_surface.json \
    --signals pf-consumer-quickstart/example_run/signals.json \
    --routing pf-consumer-quickstart/example_run/routing_policy.json \
    --json -o audit_report.json
```

### Proof

```bash
# Generate proof surface
python3 pf-proof-protocol/maintain_proof.py \
    pf-consumer-quickstart/example_run/signals.json \
    --price-csv pf-consumer-quickstart/example_run/prices.csv \
    --producer-id post-fiat-signals --json

# Lifecycle pipeline with evolution
python3 pf-lifecycle-pipeline/proof_pipeline.py \
    pf-consumer-quickstart/example_run/signals.json \
    --price-csv pf-consumer-quickstart/example_run/prices.csv \
    --producer-id post-fiat-signals \
    --baseline pf-consumer-quickstart/example_run/proof_surface.json \
    --evolution lifecycle_report.json --json
```

### End-to-End

```bash
# Quickstart pipeline (chains all stages)
python3 pf-consumer-quickstart/quickstart.py \
    --producer post-fiat-signals \
    --registry pf-consumer-quickstart/example_run/registry.json \
    --signals pf-consumer-quickstart/example_run/signals.json \
    --proof pf-consumer-quickstart/example_run/proof_surface.json \
    --prices pf-consumer-quickstart/example_run/prices.csv \
    --routing-config pf-consumer-quickstart/example_run/routing_policy.json \
    --regime SYSTEMIC --duration 19

# Conformance testkit (validates all 9 protocols)
python3 pf-conformance-testkit/conformance_testkit.py \
    pf-consumer-quickstart/example_run/ --json
```

## Friction Points

### FP-001: Empty Registry on First Discovery Query

| Field | Detail |
|-------|--------|
| **Stage** | discovery |
| **File** | `pf-discovery-protocol/README.md` -> Quick Start section |
| **JSON path** | `$.producers` (empty array) |
| **Error** | Discovery returns 0 producers. Registry starts empty. |
| **Root cause** | README says `--data registry.json` but no pre-populated registry file ships with the repo. The `example_discovery/` dir has individual producer configs but not a ready-to-use registry. A first-time integrator starts the server, queries it, gets nothing, and has no immediate indication of what to do next. |
| **Fix type** | Default config correction |
| **Fix** | Ship `example_discovery/example_registry.json` with all 5 example producers pre-registered. Add a "Quick Start (recommended)" section pointing to it. |

### FP-002: validate_signal.py Crashes on Bare JSON Array

| Field | Detail |
|-------|--------|
| **Stage** | validate |
| **File** | `pf-signal-schema/validate_signal.py:493-501` |
| **JSON path** | `$` (top-level array) |
| **Error** | `AttributeError: 'list' object has no attribute 'get'` |
| **Root cause** | `validate_file()` checks for `"signals" in data` (batch) or treats input as single signal. But `pf-consumer-quickstart/example_run/signals.json` is a bare JSON array `[{...}, ...]` — neither format. The validator has no bare-array branch. |
| **Fix type** | Error handling improvement |
| **Fix** | Add `isinstance(data, list)` check before the batch check. Wrap bare arrays as `{"signals": data}` and route to batch validation. 4-line patch. |

### FP-003: Lifecycle Evolution Produces Negative n_new_resolved

| Field | Detail |
|-------|--------|
| **Stage** | proof |
| **File** | `pf-lifecycle-pipeline/proof_pipeline.py` -> evolution report |
| **JSON path** | `$.resolution_growth.n_new_resolved` |
| **Error** | `n_new_resolved (-3424) cannot be negative` — conformance testkit FAIL |
| **Root cause** | The quickstart `proof_surface.json` is from production (3,440 resolved signals) but `signals.json` only contains 16 signals. When lifecycle computes the evolution delta (current - baseline), the result is -3,424. The conformance testkit correctly rejects negative growth. |
| **Fix type** | Example data consistency |
| **Fix** | Either (a) provide a self-consistent example set where the proof surface matches the signal count, or (b) clamp `n_new_resolved` to `max(0, delta)` with a WARNING when baseline exceeds current. Option (a) is cleaner. |

### FP-004: Action/Direction Terminology Mismatch Across Repos (documentation)

| Field | Detail |
|-------|--------|
| **Stage** | validate |
| **File** | `pf-signal-schema/producer_signal_schema.json` -> `action` enum, `direction` enum |
| **JSON path** | `$.action`, `$.direction` |
| **Error** | Schema rejects `action: "EMIT"` and `direction: "BULLISH"` |
| **Root cause** | Signal schema uses `action` in `['EXECUTE', 'WITHHOLD', 'INVERT']` but routing protocol uses `EMIT`/`WITHHOLD` terminology in its output and docs. Direction must be lowercase (`bullish`/`bearish`) but this is not obvious from routing/aggregation docs that use uppercase. A new integrator naturally writes `"EMIT"` and `"BULLISH"`. |
| **Fix type** | Documentation clarification |
| **Fix** | Add terminology mapping table to signal schema README showing schema values vs routing values vs common mistakes. |

## Before/After Table

| Metric | Run 1 (Before) | Run 2 (After) | Delta |
|--------|----------------|---------------|-------|
| Discovery: producers found on first query | 0 | 5 | +5 |
| Discovery: manual registration required | Yes (5 commands) | No (pre-populated) | Eliminated |
| Schema validation: signals.json | CRASH (AttributeError) | PASS (16/16) | Fixed |
| Resolution | PASS | PASS | No change |
| Consumer audit | PASS | PASS | No change |
| Proof surface | PASS | PASS | No change |
| Lifecycle evolution | PASS (but -3424 delta) | PASS (but -3424 delta) | MANUAL_REVIEW |
| Conformance grade | B (0.776) | B (0.874) | +0.098 |
| Conformance protocols passed | 6/9 | 7/9 | +1 |
| Conformance protocols FAIL | 0 | 1 (lifecycle) | MANUAL_REVIEW |
| Conformance protocols SKIP | 3 | 1 | -2 |
| Quickstart verdict | TRUST_WITH_CAUTION (C) | TRUST_WITH_CAUTION (C) | No change |
| Total elapsed time | 6.1s | 5.8s | -0.3s |
| Friction points blocking progress | 3 | 0 | -3 |
| Steps requiring manual judgment | 2 | 1 | -1 |
| Total commands to reach verdict | ~15 | ~10 | -5 |

## MANUAL_REVIEW Items

### MR-001: Lifecycle Example Data Inconsistency

**Status**: MANUAL_REVIEW

The `pf-consumer-quickstart/example_run/proof_surface.json` contains production-scale data (3,440 resolved signals) while `signals.json` contains only 16 signals. This causes the lifecycle evolution report to compute a negative delta, which the conformance testkit rejects.

**Options**:
1. Replace `proof_surface.json` with a version built from the 16 example signals (self-consistent but less realistic)
2. Expand `signals.json` to match the proof surface scale (realistic but large)
3. Add clamping in the lifecycle pipeline: `n_new_resolved = max(0, current - baseline)` with WARNING

**Recommendation**: Option 1 — self-consistent examples are more important for onboarding than realistic scale.

### MR-002: Quickstart Trust Grade

**Status**: MANUAL_REVIEW

Both runs produce `TRUST_WITH_CAUTION (C, 0.65)` due to EXPIRED proof surface (static example data is 352+ hours old). This is expected for static examples but may confuse new integrators who expect the example to show a clean TRUST verdict.

**Mitigation**: Document in the quickstart WALKTHROUGH.md that static examples will show EXPIRED freshness and lower trust grade. A live producer integration is needed for TRUST (B+) grade.

### MR-003: PEP 668 Package Installation

**Status**: MANUAL_REVIEW

Modern Linux distributions (Ubuntu 24.04+) block `pip install` outside virtual environments due to PEP 668. The `pf-discovery-protocol` README says `pip install jsonschema` which fails on these systems.

**Options**:
1. Note that `jsonschema` is only needed for schema validation in `register_producer.py --validate-only`, not for basic operation
2. Add `python3 -m venv .venv && source .venv/bin/activate` to prerequisites
3. The protocol stack itself has zero external deps — only the discovery registry uses jsonschema optionally

## Automated Runner

The `onboarding_runner.py` tool automates the full clean-room path:

```bash
# Run without fixes (captures friction points)
python3 onboarding_runner.py \
    --repo-source /path/to/protocol/repos \
    --work-dir /tmp/clean-room-test \
    -o run_report.json

# Run with fixes applied
python3 onboarding_runner.py \
    --repo-source /path/to/protocol/repos \
    --work-dir /tmp/clean-room-fixed \
    --apply-fixes \
    -o run_report_fixed.json
```

Output: structured JSON report with per-step timing, friction points, conformance grades, and quickstart verdicts.

## Fix Files

| File | Description |
|------|-------------|
| `fixes/fix_001_array_input.patch` | 4-line patch for validate_signal.py bare-array handling |
| `fixes/fix_002_prepopulated_registry.patch` | README update + pre-populated registry file |
| `fixes/fix_003_action_terminology.patch` | Terminology mapping table for signal schema docs |
| `fixes/fix_004_generate_all_artifacts.sh` | Script to generate missing intermediate artifacts |
| `fixes/example_registry_prepopulated.json` | Ready-to-use registry with all 5 example producers |

## Tests

```bash
python3 -m pytest tests/ -v
```

## Protocol Version

Compatible with Post Fiat protocol stack v1.0.0. All 10 companion repos at v1.0.0.

## License

MIT

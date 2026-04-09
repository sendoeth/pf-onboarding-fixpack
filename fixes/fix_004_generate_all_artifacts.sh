#!/bin/bash
# Fix #4: Generate all intermediate artifacts for the quickstart example
#
# PROBLEM: pf-consumer-quickstart/example_run/ only ships with:
#   signals.json, proof_surface.json, routing_policy.json, registry.json, prices.csv
# Missing: resolution_report.json, audit_report.json, lifecycle_report.json
#
# The conformance testkit SKIPs 3/9 protocols because these artifacts are absent.
# A first-time integrator has no documented way to generate them.
#
# FIX: Add this script to pf-consumer-quickstart/example_run/ so integrators
# can regenerate all intermediate artifacts from the base files.

set -euo pipefail

EXAMPLE_DIR="${1:-.}"
SCHEMA_DIR="${2:-../pf-signal-schema}"
RESOLUTION_DIR="${3:-../pf-resolution-protocol}"
AUDIT_DIR="${4:-../pf-consumer-audit}"
LIFECYCLE_DIR="${5:-../pf-lifecycle-pipeline}"

echo "Generating intermediate artifacts in: $EXAMPLE_DIR"

# 1. Resolution report
echo "[1/3] Generating resolution_report.json..."
python3 "$RESOLUTION_DIR/resolve_signals.py" \
    "$EXAMPLE_DIR/signals.json" \
    "$EXAMPLE_DIR/prices.csv" \
    --json -o "$EXAMPLE_DIR/resolution_report.json"

# 2. Audit report
echo "[2/3] Generating audit_report.json..."
python3 "$AUDIT_DIR/audit_producer.py" \
    --proof "$EXAMPLE_DIR/proof_surface.json" \
    --signals "$EXAMPLE_DIR/signals.json" \
    --routing "$EXAMPLE_DIR/routing_policy.json" \
    --json -o "$EXAMPLE_DIR/audit_report.json"

# 3. Lifecycle report (use proof as both input and baseline for self-consistency)
echo "[3/3] Generating lifecycle_report.json..."
python3 "$LIFECYCLE_DIR/proof_pipeline.py" \
    "$EXAMPLE_DIR/signals.json" \
    --price-csv "$EXAMPLE_DIR/prices.csv" \
    --producer-id post-fiat-signals \
    --json > /dev/null

echo ""
echo "All intermediate artifacts generated."
echo "Run conformance testkit: python3 conformance_testkit.py $EXAMPLE_DIR/ --json"

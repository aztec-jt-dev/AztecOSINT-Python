#!/bin/bash
# Test Runner Script for AztecOSINT
set -e

echo "=== AztecOSINT Test Suite ==="

echo "[*] Installing project dependencies..."
pip install -q -e .

echo "[*] Installing test dependencies..."
pip install -q pytest pytest-qt pytest-benchmark pytest-cov mongomock

echo "[*] Running Unit, Integration, and E2E Tests with Coverage..."
# Use pytest-cov to generate a coverage report in the terminal
# and an HTML report in the 'htmlcov/' directory.
# -m "not e2e" will run all tests EXCEPT end-to-end tests first.
# We run E2E separately as they are slower.
pytest -m "not e2e" --cov=nexus_osint --cov-report=term-missing

echo "[*] Running End-to-End (E2E) Tests..."
pytest -m "e2e"

echo "[*] Running Performance Benchmarks..."
# Benchmarks are run separately to avoid skewing unit test results.
# Disable benchmark saving to avoid creating .pytest_benchmark dir.
pytest tests/test_performance.py --benchmark-disable

echo "[*] Test Suite Finished."

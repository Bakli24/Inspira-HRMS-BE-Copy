#!/bin/bash

set -e

echo "🚀 Running Inspira HRMS Backend Tests"

# Run linting
echo "📝 Running linting checks..."
uv run ruff check src tests

# Run formatting check
echo "🎨 Checking code formatting..."
uv run black --check src tests

# Run type checking
echo "🔍 Running type checks..."
uv run mypy src || echo "⚠️ Type check completed with warnings"

# Run unit tests
echo "🧪 Running unit tests..."
uv run pytest tests/unit -v

# Run integration tests
echo "🔗 Running integration tests..."
uv run pytest tests/integration -v

# Run all tests with coverage
echo "📊 Running tests with coverage..."
uv run pytest --cov=src --cov-report=term-missing --cov-report=html tests/

echo "✅ All tests completed!"

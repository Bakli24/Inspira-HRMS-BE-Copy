#!/bin/bash

set -e

echo "🚀 Starting Inspira HRMS Backend Development Server"

# Check if .env file exists
if [ ! -f .env ]; then
    echo "⚠️ .env file not found, copying from .env.example"
    cp .env.example .env
    echo "📝 Please update .env file with your configuration"
fi

# Install dependencies
echo "📦 Installing dependencies..."
uv sync

# Start the development server
echo "🌟 Starting development server..."
uv run uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
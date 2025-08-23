#!/bin/bash

# Production Docker Registry Push Script
# This script pushes the built image to the Docker registry

set -e

# Configuration
IMAGE_NAME="oneinspira-be"
VERSION="v22.08.25"
LOCAL_TAG="${IMAGE_NAME}:${VERSION}"

# Docker registry configuration (update these as per your registry)
REGISTRY_HOST="${DOCKER_REGISTRY_HOST:-your-registry.com}"
REGISTRY_ORG="${DOCKER_REGISTRY_ORG:-oneinspira}"
REMOTE_TAG="${REGISTRY_HOST}/${REGISTRY_ORG}/${IMAGE_NAME}:${VERSION}"

echo "🚀 Starting Docker registry push process..."
echo "Local tag: ${LOCAL_TAG}"
echo "Remote tag: ${REMOTE_TAG}"

# Check if image exists locally
if ! docker image inspect "${LOCAL_TAG}" >/dev/null 2>&1; then
    echo "❌ Error: Image ${LOCAL_TAG} not found locally"
    echo "Please build the image first using: docker build -t ${LOCAL_TAG} ."
    exit 1
fi

# Login to registry (if credentials are provided)
if [[ -n "${DOCKER_REGISTRY_USERNAME}" && -n "${DOCKER_REGISTRY_PASSWORD}" ]]; then
    echo "🔐 Logging in to Docker registry..."
    echo "${DOCKER_REGISTRY_PASSWORD}" | docker login "${REGISTRY_HOST}" -u "${DOCKER_REGISTRY_USERNAME}" --password-stdin
fi

# Tag for registry
echo "🏷️  Tagging image for registry..."
docker tag "${LOCAL_TAG}" "${REMOTE_TAG}"

# Push to registry
echo "📤 Pushing image to registry..."
docker push "${REMOTE_TAG}"

# Also tag and push as latest
REMOTE_LATEST_TAG="${REGISTRY_HOST}/${REGISTRY_ORG}/${IMAGE_NAME}:latest"
echo "🏷️  Tagging as latest..."
docker tag "${LOCAL_TAG}" "${REMOTE_LATEST_TAG}"

echo "📤 Pushing latest tag..."
docker push "${REMOTE_LATEST_TAG}"

# Cleanup local registry tags
echo "🧹 Cleaning up local registry tags..."
docker rmi "${REMOTE_TAG}" "${REMOTE_LATEST_TAG}" || true

echo "✅ Successfully pushed image to registry!"
echo "Available tags:"
echo "  - ${REMOTE_TAG}"
echo "  - ${REMOTE_LATEST_TAG}"

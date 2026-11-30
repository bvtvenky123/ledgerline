#!/usr/bin/env sh
# Build the static frontend and place it where FastAPI serves it.
set -e
cd "$(dirname "$0")/../frontend"
npm ci --no-audit --no-fund
NEXT_TELEMETRY_DISABLED=1 npm run build
rm -rf ../app/static && cp -r out ../app/static

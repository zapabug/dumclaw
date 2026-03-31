#!/bin/bash

echo "================================"
echo "Starting Dumclaw..."
echo "================================"

DUMCLAW_DIR="/home/lfg/Git/dumclaw"

echo "Dumclaw dir: $DUMCLAW_DIR"

################################
# Activate Python venv
################################
echo "Activating Python venv..."
cd "$DUMCLAW_DIR" || exit
source venv/bin/activate
echo "Python in use: $(which python)"

################################
# Start Dumclaw Web UI
################################
echo "Starting Dumclaw Web UI on localhost:8080..."
python -m dumclaw.main web

echo ""
echo "================================"
echo "Dumclaw started"
echo "================================"
echo ""
echo "Web UI: http://localhost:8080"
echo ""

#!/bin/bash

echo "================================"
echo "Stopping Dumclaw..."
echo "================================"

echo "Stopping Gerald listener..."
pkill -f "listener.py"

echo "Stopping bridge.py..."
pkill -f "bridge.py"

echo "Stopping strfry monitor..."
pkill -f "strfry_monitor.py"

echo "Stopping strfry relay..."
pkill -f "strfry relay"

echo "Stopping Blossom..."
pkill -f "deno.*main.ts"

echo "Stopping Tor..."
pkill -f "tor "

echo "Stopping Ollama..."
pkill -f "ollama serve"

echo ""
echo "================================"
echo "Dumclaw stopped"
echo "================================"

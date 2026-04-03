#!/bin/bash

echo "================================"
echo "Stopping previous Dumclaw processes..."
echo "================================"

# Stop all services first
echo "Stopping all services..."
pkill -f listener.py 2>/dev/null
pkill -f bridge.py 2>/dev/null
pkill -f "strfry sync" 2>/dev/null
pkill -f "strfry relay" 2>/dev/null
pkill -f strfry_monitor.py 2>/dev/null
pkill -f ollama 2>/dev/null
pkill -f "deno.*main.ts" 2>/dev/null
pkill -f "tor " 2>/dev/null

sleep 2

echo ""
echo "================================"
echo "Starting Dumclaw..."
echo "================================"

STRFRY_DIR="/home/tugajoe/strfry"
DUMCLAW_DIR="/home/tugajoe/develop/dumclaw"
BLOSSOM_DIR="/home/tugajoe/blossom"
PUBKEY="a706b9fc4cf02962e8760b6a9609c749d226a643529b31bb198b95cca6a5bee9"

echo "Dumclaw dir: $DUMCLAW_DIR"
echo "Strfry dir: $STRFRY_DIR"
echo "Blossom dir: $BLOSSOM_DIR"

################################
# Start Tor (for Blossom .onion access)
################################
echo "Starting Tor..."
mkdir -p $DUMCLAW_DIR/logs/tor
tor --daemonize --Log "$DUMCLAW_DIR/logs/tor/tor.log" 2>/dev/null || echo "Tor already running"
sleep 5

################################
# Start Ollama
################################
echo "Starting Ollama..."
ollama serve > $DUMCLAW_DIR/logs/ollama.log 2>&1 &
sleep 2

################################
# Activate Python venv
################################
echo "Activating Python venv..."
cd $DUMCLAW_DIR || exit
source venv/bin/activate
echo "Python in use: $(which python)"

################################
# 1. Start strfry relay
################################
echo "Starting strfry relay..."
cd $STRFRY_DIR || exit
./strfry relay > $DUMCLAW_DIR/logs/strfry_relay.log 2>&1 &
sleep 3

################################
# 2. Start bridge.py (syncs DMs from public relay to local strfry)
################################
echo "Starting bridge.py..."
cd $DUMCLAW_DIR || exit
source venv/bin/activate
python3 -u bridge.py > logs/bridge.log 2>&1 &

sleep 2

################################
# 3. Start strfry monitor (auto-restart strfry and listener)
################################
echo "Starting strfry monitor..."
cd $DUMCLAW_DIR || exit
source venv/bin/activate
python3 -u strfry_monitor.py > logs/strfry_monitor.log 2>&1 &

sleep 2

################################
# 4. Start Blossom server (file storage)
################################
echo "Starting Blossom..."
cd $BLOSSOM_DIR || exit
/home/tugajoe/.deno/bin/deno run -A main.ts config.yml > $DUMCLAW_DIR/logs/blossom.log 2>&1 &
BLOSSOM_PID=$!
sleep 2

################################
# 5. Start Gerald listener (receives DMs, posts, replies)
#    Now started by strfry_monitor when it detects listener not running
################################
# echo "Starting Gerald listener..."
# cd $DUMCLAW_DIR || exit
# source venv/bin/activate
# python3 -u listener.py > logs/listener.log 2>&1 &

sleep 2

# Get Blossom .onion address
echo ""
echo "Getting Blossom .onion address..."
sleep 3
ONION_ADDR=$(sudo cat /var/lib/tor/blossom/hostname 2>/dev/null || echo "not available yet")
echo "Blossom .onion: $ONION_ADDR"

echo ""
echo "================================"
echo "Dumclaw started"
echo "================================"
echo ""
echo "Start order:"
echo "  1. Tor (SOCKS proxy for Blossom)"
echo "  2. strfry relay (private local relay)"
echo "  3. bridge.py (syncs DMs from public relay)"
echo "  4. strfry_monitor.py (auto-restart strfry + listener)"
echo "  5. Blossom (file storage via Tor)"
echo ""
echo "Blossom .onion: $ONION_ADDR"
echo ""
echo "GMSTR: use system crontab (not scheduler.py)"
echo "  0 9,21 * * * /home/tugajoe/develop/dumclaw/skills/gmstr/gmstr_cron.sh"
echo ""
echo "Logs in: $DUMCLAW_DIR/logs"
echo "================================"

wait
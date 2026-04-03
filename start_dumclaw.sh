#!/bin/bash
echo "Stopping previous Dumclaw processes..."

pkill -f listener.py
pkill -f bridge.py
pkill -f "strfry sync"
pkill -f "strfry relay"
pkill -f strfry_monitor.py
pkill -f ollama

sleep 2

echo "================================"
echo "Starting Dumclaw..."
echo "================================"

STRFRY_DIR="/home/tugajoe/strfry"
DUMCLAW_DIR="/home/tugajoe/develop/dumclaw"
PUBKEY="a706b9fc4cf02962e8760b6a9609c749d226a643529b31bb198b95cca6a5bee9"

echo "Dumclaw dir: $DUMCLAW_DIR"
echo "Strfry dir: $STRFRY_DIR"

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
# 3. Start Gerald listener (receives DMs, posts, replies)
#    Now started by strfry_monitor when it detects listener not running
################################
# echo "Starting Gerald listener..."
# cd $DUMCLAW_DIR || exit
# source venv/bin/activate
# python3 -u listener.py > logs/listener.log 2>&1 &

sleep 2

echo ""
echo "================================"
echo "Dumclaw started"
echo "================================"
echo ""
echo "Start order:"
echo "  1. strfry relay (private local relay)"
echo "  2. bridge.py (syncs DMs from public relay)"
echo "  3. strfry_monitor.py (auto-restart strfry + listener)"
echo ""
echo "GMSTR: use system crontab (not scheduler.py)"
echo "  0 9,21 * * * /home/tugajoe/develop/dumclaw/skills/gmstr/gmstr_cron.sh"
echo ""
echo "Logs in: $DUMCLAW_DIR/logs"
echo "================================"

wait
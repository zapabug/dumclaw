#!/bin/bash
# gmstr cron job - runs independently of Dumclaw
# Schedule: 9 AM and 9 PM daily
# 0 9,21 * * * /home/tugajoe/develop/dumclaw/venv/bin/python /home/tugajoe/develop/dumclaw/skills/gmstr/gmstr.py >> /home/tugajoe/develop/dumclaw/logs/gmstr.log 2>&1

cd /home/tugajoe/develop/dumclaw
source venv/bin/activate

if [ "$(date +%H)" -lt 12 ]; then
    python -u skills/gmstr/gmstr.py gm
else
    python -u skills/gmstr/gmstr.py gn
fi

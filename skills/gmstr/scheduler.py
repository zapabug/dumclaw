"""
Gmstr Scheduler - Runs gmstr skill twice daily
- gm: 9:00 AM
- gn: 21:00 (9 PM)
"""

import logging
import sys
from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

sys.path.insert(0, str(__file__).rsplit("/", 2)[0])

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("gmstr_scheduler")


def run_gm():
    from skills.gmstr import gmstr
    logger.info(f"[{datetime.now()}] Running gm post...")
    try:
        result = gmstr.runGmstr("gm")
        logger.info(f"Gm done: {result}")
    except Exception as e:
        logger.error(f"Gm failed: {e}")


def run_gn():
    from skills.gmstr import gmstr
    logger.info(f"[{datetime.now()}] Running gn post...")
    try:
        result = gmstr.runGmstr("gn")
        logger.info(f"Gn done: {result}")
    except Exception as e:
        logger.error(f"Gn failed: {e}")


def main():
    scheduler = BlockingScheduler()

    scheduler.add_job(
        run_gm,
        CronTrigger(hour=9, minute=0),
        id="gm_job",
        name="Good Morning Post",
        replace_existing=True
    )

    scheduler.add_job(
        run_gn,
        CronTrigger(hour=21, minute=0),
        id="gn_job",
        name="Good Night Post",
        replace_existing=True
    )

    logger.info("Gmstr Scheduler started")
    logger.info("gm: 09:00 | gn: 21:00")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped")


if __name__ == "__main__":
    main()

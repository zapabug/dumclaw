#!/usr/bin/env python3
import os
import sys
import time
import signal
import subprocess
import socket
import logging
from datetime import datetime

STRFRY_DIR = "/home/tugajoe/strfry"
STRFRY_BIN = os.path.join(STRFRY_DIR, "strfry")
DUMCLAW_DIR = "/home/tugajoe/develop/dumclaw"
LOG_FILE = os.path.join(DUMCLAW_DIR, "logs", "strfry_monitor.log")
STRFRY_LOG = os.path.join(DUMCLAW_DIR, "logs", "strfry_relay.log")
LISTENER_SCRIPT = os.path.join(DUMCLAW_DIR, "listener.py")
LISTENER_LOG = os.path.join(DUMCLAW_DIR, "logs", "listener.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ],
)

logging.getLogger().setLevel(logging.DEBUG)


def check_port_listening(port: int = 7777) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2):
            return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False


def check_strfry_process() -> bool:
    try:
        result = subprocess.run(
            ["pgrep", "-f", "strfry relay"],
            capture_output=True,
            text=True,
        )
        return result.returncode == 0
    except Exception:
        return False


def check_listener_process() -> bool:
    try:
        result = subprocess.run(
            ["pgrep", "-f", "listener.py"],
            capture_output=True,
            text=True,
        )
        return result.returncode == 0
    except Exception:
        return False


def start_strfry():
    logging.info("Starting strfry relay...")
    with open(STRFRY_LOG, "a") as f:
        subprocess.Popen(
            [STRFRY_BIN, "relay"],
            cwd=STRFRY_DIR,
            stdout=f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    time.sleep(3)
    if check_port_listening():
        logging.info("strfry relay started successfully")
    else:
        logging.error("Failed to start strfry relay")


def start_listener():
    logging.info("Starting listener.py...")
    env = os.environ.copy()
    env["PATH"] = f"{DUMCLAW_DIR}/venv/bin:" + env.get("PATH", "")
    with open(LISTENER_LOG, "a") as f:
        subprocess.Popen(
            [sys.executable, "-u", "listener.py"],
            cwd=DUMCLAW_DIR,
            env=env,
            stdout=f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    time.sleep(2)
    if check_listener_process():
        logging.info("listener.py started successfully")
    else:
        logging.error("Failed to start listener.py")


def stop_strfry():
    try:
        subprocess.run(["pkill", "-f", "strfry relay"], check=False)
    except Exception:
        pass


def stop_listener():
    try:
        subprocess.run(["pkill", "-f", "listener.py"], check=False)
    except Exception:
        pass


def main():
    logging.info("strfry_monitor started")
    running = True

    def signal_handler(sig, frame):
        nonlocal running
        logging.info("strfry_monitor shutting down...")
        running = False

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    restart_count = 0
    max_restarts = 5

    while running:
        strfry_ok = check_strfry_process() and check_port_listening()
        listener_ok = check_listener_process()
        logging.debug(f"Health check: strfry={strfry_ok}, listener={listener_ok}")

        if not strfry_ok:
            logging.warning("strfry not responding, restarting...")
            stop_strfry()
            time.sleep(1)
            start_strfry()
            restart_count += 1
            if restart_count >= max_restarts:
                logging.error(f"Too many strfry restarts ({max_restarts}), stopping monitor")
                break

        if not listener_ok and strfry_ok:
            logging.warning("listener.py not running, restarting...")
            start_listener()

        time.sleep(10)

    logging.info("strfry_monitor stopped")


if __name__ == "__main__":
    main()
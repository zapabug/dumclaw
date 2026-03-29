import json
import time
import websocket
import threading
from config import PUBLIC_KEY

RELAY_PUBLIC = "wss://nos.lol"
RELAY_LOCAL  = "ws://127.0.0.1:7777"

RECONNECT_DELAY = 5

publisher_ws = None


def connect_publisher():
    """Connect to local strfry for republishing events."""
    global publisher_ws

    def on_open(ws):
        print("Bridge: connected to local strfry")

    def on_close(ws, *a):
        print("Bridge: local disconnected")

    ws = websocket.WebSocketApp(
        RELAY_LOCAL,
        on_open=on_open,
        on_close=on_close
    )

    threading.Thread(
        target=ws.run_forever,
        daemon=True,
        kwargs={"ping_interval": 20}
    ).start()

    time.sleep(1)
    publisher_ws = ws


def forward_event(event):
    """Republish event to strfry."""
    try:
        msg = json.dumps(["EVENT", event])
        publisher_ws.send(msg)
        print(f"REPUBLISHED: kind={event.get('kind')} id={event.get('id','')[:16]}...")
    except Exception as e:
        print(f"Forward failed: {e}")


def start_bridge():
    """Bridge DMs from public relays to local strfry."""
    print("=== Gerald Live Bridge Starting ===")
    print(f"Public: {RELAY_PUBLIC} | Local: {RELAY_LOCAL}")
    print("Policy: strfry whitelist filters events")

    connect_publisher()

    def on_open(ws):
        print("Bridge: subscribed to nos.lol")
        since = int(time.time()) - 172800  # 2 days back

        req = [
            "REQ",
            "bridge-dms",
            {
                "kinds": [4, 1059],
                "#p": [PUBLIC_KEY],
                "since": since
            }
        ]
        ws.send(json.dumps(req))

    def on_message(ws, message):
        try:
            data = json.loads(message)
            if len(data) >= 3 and data[0] == "EVENT":
                event = data[2]
                if event.get("pubkey") == PUBLIC_KEY:
                    return
                if event.get("kind") in (4, 1059):
                    forward_event(event)
        except Exception as e:
            print("Bridge parse error:", e)

    while True:
        ws = websocket.WebSocketApp(
            RELAY_PUBLIC,
            on_open=on_open,
            on_message=on_message,
            on_error=lambda ws, err: print(f"Bridge error: {err}"),
            on_close=lambda ws, *a: print("Bridge closed, reconnecting...")
        )
        ws.run_forever(ping_interval=30, ping_timeout=10)
        time.sleep(RECONNECT_DELAY)


if __name__ == "__main__":
    start_bridge()

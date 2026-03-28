import websocket
import threading
import time
from config import PRIVATE_KEY, PUBLIC_KEY

RELAY_PUBLIC = "wss://relay.snort.social"

publisher_ws = None
publisher_connected = False
connected_event = threading.Event()


def on_open(ws):
    global publisher_connected
    print("Publisher connected")
    publisher_connected = True
    connected_event.set()


def on_close(ws, close_status_code, close_msg):
    global publisher_connected
    print(f"Publisher disconnected: {close_status_code} - {close_msg}")
    publisher_connected = False
    connected_event.clear()


def on_error(ws, error):
    print(f"Publisher error: {error}")


def on_message(ws, message):
    print(f"Publisher received: {message[:60]}...")


def publisher_loop():
    global publisher_ws, publisher_connected
    
    while True:
        try:
            print(f"Publisher connecting → {RELAY_PUBLIC}")
            
            # Create WebSocketApp with keepalive
            publisher_ws = websocket.WebSocketApp(
                RELAY_PUBLIC,
                on_open=on_open,
                on_close=on_close,
                on_error=on_error,
                on_message=on_message
            )
            
            # Start the WebSocketApp with ping_interval for keepalive
            publisher_ws.run_forever(
                ping_interval=30,  # Send ping every 30 seconds to prevent idle timeout
                ping_timeout=10
            )
            
        except Exception as e:
            print("Publisher error:", e)
            publisher_connected = False
            connected_event.clear()
            
            try:
                if publisher_ws:
                    publisher_ws.close()
            except:
                pass
                
            time.sleep(3)
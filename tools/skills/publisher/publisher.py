import threading
from websocket_handler import publisher_loop
from queue_manager import queue_consumer


def start_publisher():
    # Start the publisher loop thread
    publisher_thread = threading.Thread(
        target=publisher_loop,
        daemon=True
    )
    publisher_thread.start()
    
    # Start the queue consumer thread
    consumer_thread = threading.Thread(
        target=queue_consumer,
        daemon=True
    )
    consumer_thread.start()


def publish_event(event_dict):
    from websocket_handler import connected_event
    
    publish_queue.put(event_dict)
    
    # Wait until connected before returning
    connected_event.wait(timeout=5)


def send_note(text):
    from event_builder import create_note_event
    
    event = create_note_event(text)
    publish_event(event.to_dict())
    print("NOTE SENT:", text)


def send_note_tagged(text, tagged_pubkey):
    from event_builder import create_tagged_note_event
    
    event = create_tagged_note_event(text, tagged_pubkey)
    publish_event(event.to_dict())
    print("NOTE SENT (tagged):", text)


def send_dm(recipient_pubkey, text, reply_to=None):
    from event_builder import create_dm_event
    
    event = create_dm_event(recipient_pubkey, text, reply_to)
    publish_event(event.to_dict())
    print("NIP17 DM SENT →", recipient_pubkey)
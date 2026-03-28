import queue
import threading
import time

publish_queue = queue.Queue()


def queue_consumer():
    """Thread that consumes the publish_queue and sends events to the WebSocket."""
    while True:
        try:
            # Wait for an event to be available
            event = publish_queue.get()
            
            # Convert event to JSON format expected by the relay
            msg = json.dumps(["EVENT", event])
            
            try:
                # Send the message
                publisher_ws.send(msg)
                print("EVENT SENT:", event["id"][:16])
                publish_queue.task_done()
                
            except Exception as send_error:
                print("Send failed, requeueing:", send_error)
                
                # Put event back so it isn't lost
                publish_queue.put(event)
                
                # Close the WebSocket to trigger reconnect
                try:
                    publisher_ws.close()
                except:
                    pass
                    
        except Exception as e:
            print("Queue consumer error:", e)
            time.sleep(1)
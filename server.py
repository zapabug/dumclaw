import time

from flask import Flask, request, jsonify, render_template
from flask_socketio import SocketIO, emit

from llm import decide_tool, gerald_reply
from tools.skills.weather import execute
from tools.skills.publisher.execute import execute
from events import (
    log_event,
    get_events,
    get_realtime_events,
    get_tool_decisions,
    get_recent_events
)

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# Publisher mode toggle
publisher_mode = False

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/chat", methods=["POST"])
def chat():
    message = request.json["message"]
    print("USER:", message)
    log_event("ui_message", message)
    
    global publisher_mode
    
    if publisher_mode:
        # Publisher mode: execute publisher skill
        result = execute(message)
        log_event("publisher_result", result)
        return jsonify({"reply": result})
    else:
        # Normal mode: use LLM routing
        decision = decide_tool(message)
        log_event("tool_decision", decision)
        
        if decision == "weather":
            result = get_weather()
            log_event("weather_result", result)
            enriched = f"""
The weather right now is {result}.

User asked: {message}
"""
            reply = gerald_reply(enriched)
            log_event("reply", reply)
            return jsonify({"reply": reply})
        
        reply = gerald_reply(f"User: {message}")
        log_event("reply", reply)
        return jsonify({"reply": reply})

@app.route("/toggle-publisher", methods=["POST"])
def toggle_publisher():
    global publisher_mode
    publisher_mode = not publisher_mode
    return jsonify({"publisher_mode": publisher_mode})

@app.route("/status")
def status():
    return jsonify({
        "bot": "gerald",
        "status": "running",
        "publisher_mode": publisher_mode
    })

@app.route("/events")
def events():
    return jsonify(get_events())

@app.route("/realtime")
def realtime():
    return jsonify(get_realtime_events())

@app.route("/tool-decisions")
def tool_decisions():
    return jsonify(get_tool_decisions())

@app.route("/recent")
def recent():
    return jsonify(get_recent_events())

@socketio.on("connect")
def handle_connect():
    print("Client connected")
    emit("status", {"status": "connected"})

@socketio.on("disconnect")
def handle_disconnect():
    print("Client disconnected")

@socketio.on("request_updates")
def handle_request_updates():
    """Send recent events to client on request."""
    emit("events_update", get_realtime_events())

@socketio.on("request_tool_decisions")
def handle_request_tool_decisions():
    """Send tool decisions to client on request."""
    emit("tool_decisions_update", get_tool_decisions())


def send_realtime_update(event_type, data):
    """Send realtime update to all connected clients."""
    socketio.emit("realtime_event", {
        "type": event_type,
        "data": data,
        "time": time.strftime("%H:%M:%S", time.localtime(time.time()))
    })


def send_tool_decision_update(decision):
    """Send tool decision update to all connected clients."""
    socketio.emit("tool_decision_event", {
        "decision": decision,
        "time": time.strftime("%H:%M:%S", time.localtime(time.time()))
    })


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, allow_unsafe_werkzeug=True, debug=True)

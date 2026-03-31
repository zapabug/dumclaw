import { ref, onUnmounted } from "vue";
import type { WebSocketMessage } from "../types/api";

export function useWebSocket() {
  const ws = ref<WebSocket | null>(null);
  const connected = ref(false);
  const reconnectAttempts = ref(0);
  const maxReconnectAttempts = 5;
  const messageHandlers = ref<((msg: WebSocketMessage) => void)[]>([]);
  let reconnectTimeout: ReturnType<typeof setTimeout> | null = null;

  function connect() {
    if (ws.value?.readyState === WebSocket.OPEN) return;

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws`;

    try {
      ws.value = new WebSocket(wsUrl);

      ws.value.onopen = () => {
        connected.value = true;
        reconnectAttempts.value = 0;
        console.log("[WS] Connected");
      };

      ws.value.onclose = () => {
        connected.value = false;
        console.log("[WS] Disconnected");
        scheduleReconnect();
      };

      ws.value.onerror = (error) => {
        console.error("[WS] Error:", error);
      };

      ws.value.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data);
          messageHandlers.value.forEach((handler) => handler(message));
        } catch (e) {
          console.error("[WS] Failed to parse message:", e);
        }
      };
    } catch (e) {
      console.error("[WS] Failed to connect:", e);
      scheduleReconnect();
    }
  }

  function scheduleReconnect() {
    if (reconnectAttempts.value >= maxReconnectAttempts) {
      console.log("[WS] Max reconnect attempts reached");
      return;
    }

    if (reconnectTimeout) {
      clearTimeout(reconnectTimeout);
    }

    reconnectAttempts.value++;
    const delay = Math.min(1000 * Math.pow(2, reconnectAttempts.value), 30000);

    reconnectTimeout = setTimeout(() => {
      console.log(`[WS] Reconnecting (attempt ${reconnectAttempts.value})...`);
      connect();
    }, delay);
  }

  function disconnect() {
    if (reconnectTimeout) {
      clearTimeout(reconnectTimeout);
      reconnectTimeout = null;
    }

    if (ws.value) {
      ws.value.close();
      ws.value = null;
    }
    connected.value = false;
  }

  function send(data: unknown) {
    if (ws.value?.readyState === WebSocket.OPEN) {
      ws.value.send(JSON.stringify(data));
    }
  }

  function ping() {
    send({ type: "ping" });
  }

  function onMessage(handler: (msg: WebSocketMessage) => void) {
    messageHandlers.value.push(handler);
    return () => {
      const index = messageHandlers.value.indexOf(handler);
      if (index > -1) {
        messageHandlers.value.splice(index, 1);
      }
    };
  }

  onUnmounted(() => {
    disconnect();
  });

  return {
    ws,
    connected,
    connect,
    disconnect,
    send,
    ping,
    onMessage,
  };
}

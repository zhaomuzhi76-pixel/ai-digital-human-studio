import { useEffect, useRef, useState, useCallback } from "react";

/**
 * 🚀 Production-grade WebSocket Hook
 * - EventBus style
 * - Multi-event subscription
 * - Workflow isolation support
 * - Auto reconnect
 * - Safe cleanup
 */

export default function useWS(url = "ws://localhost:8000/ws") {

  // =========================
  // WS instance
  // =========================
  const wsRef = useRef(null);

  // =========================
  // Event listeners registry
  // Map<eventType, Set<callback>>
  // =========================
  const listenersRef = useRef(new Map());

  // =========================
  // connection state
  // =========================
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState(null);
  const [reconnectCount, setReconnectCount] = useState(0);

  const reconnectTimer = useRef(null);
  const heartbeatTimer = useRef(null);

  // =========================
  // safe emit to listeners
  // =========================
  const emit = useCallback((event) => {

    const { type } = event;

    setLastEvent(event);

    const listeners = listenersRef.current.get(type);

    if (listeners && listeners.size > 0) {
      listeners.forEach((fn) => {
        try {
          fn(event);
        } catch (err) {
          console.error("Event handler error:", err);
        }
      });
    }
  }, []);

  // =========================
  // connect WS
  // =========================
  const connect = useCallback(() => {

    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      console.log("🟢 WS connected");
      setConnected(true);
      setReconnectCount(0);

      // heartbeat
      heartbeatTimer.current = setInterval(() => {
        if (ws.readyState === 1) {
          ws.send(JSON.stringify({ type: "ping" }));
        }
      }, 5000);
    };

    ws.onmessage = (msg) => {
      try {
        const data = JSON.parse(msg.data);
        emit(data);
      } catch (e) {
        console.error("WS parse error:", e);
      }
    };

    ws.onclose = () => {
      console.log("🔴 WS disconnected");
      setConnected(false);

      if (heartbeatTimer.current) {
        clearInterval(heartbeatTimer.current);
      }

      // auto reconnect
      reconnectTimer.current = setTimeout(() => {
        setReconnectCount((c) => c + 1);
        connect();
      }, Math.min(3000 + reconnectCount * 1000, 10000));
    };

    ws.onerror = (err) => {
      console.error("WS error:", err);
    };

  }, [url, reconnectCount, emit]);

  // =========================
  // init connect
  // =========================
  useEffect(() => {
    connect();

    return () => {
      if (wsRef.current) wsRef.current.close();
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      if (heartbeatTimer.current) clearInterval(heartbeatTimer.current);
    };
  }, [connect]);

  // =========================
  // subscribe event
  // =========================
  const on = useCallback((eventType, callback) => {

    if (!listenersRef.current.has(eventType)) {
      listenersRef.current.set(eventType, new Set());
    }

    listenersRef.current.get(eventType).add(callback);

    // unsubscribe
    return () => {
      const set = listenersRef.current.get(eventType);
      if (set) {
        set.delete(callback);
      }
    };

  }, []);

  // =========================
  // send message
  // =========================
  const send = useCallback((msg) => {

    if (wsRef.current && connected) {
      wsRef.current.send(JSON.stringify(msg));
    } else {
      console.warn("WS not connected");
    }

  }, [connected]);

  // =========================
  // workflow helper (VERY IMPORTANT)
  // =========================
  const subscribeWorkflow = useCallback((workflowId, eventType, callback) => {

    return on(eventType, (event) => {

      // only accept workflow events
      if (!workflowId || event.workflow_id === workflowId) {
        callback(event);
      }

    });

  }, [on]);

  // =========================
  // return API
  // =========================
  return {
    connected,
    lastEvent,
    reconnectCount,

    send,
    on,
    subscribeWorkflow
  };
}

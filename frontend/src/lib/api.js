import { useEffect, useRef, useState } from "react";

export async function apiFetch(path, { method = "GET", body = null, token = null } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const resp = await fetch(path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : null,
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `Request failed (${resp.status})`);
  }
  return data;
}

export function getPortalAuth(role) {
  try {
    const raw = localStorage.getItem(`sr_auth_${role}`);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function savePortalAuth(role, authData) {
  localStorage.setItem(`sr_auth_${role}`, JSON.stringify(authData));
}

export function clearPortalAuth(role) {
  localStorage.removeItem(`sr_auth_${role}`);
}

export function usePortalWebSocket(channel, onEvent) {
  const [connected, setConnected] = useState(false);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    let ws;
    let closedByUser = false;
    let retryTimer;
    let pingTimer;

    function connect() {
      const protocol = window.location.protocol === "https:" ? "wss" : "ws";
      const url = `${protocol}://${window.location.host}/ws/${channel}`;
      ws = new WebSocket(url);

      ws.onopen = () => {
        setConnected(true);
        pingTimer = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send("ping");
          }
        }, 25000);
      };

      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (onEventRef.current) {
            onEventRef.current(msg);
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        setConnected(false);
        clearInterval(pingTimer);
        if (!closedByUser) {
          retryTimer = setTimeout(connect, 2500);
        }
      };

      ws.onerror = () => {
        ws.close();
      };
    }

    connect();

    return () => {
      closedByUser = true;
      clearTimeout(retryTimer);
      clearInterval(pingTimer);
      if (ws) ws.close();
    };
  }, [channel]);

  return connected;
}

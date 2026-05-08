import { useCallback, useRef } from 'react';
import { useTopology } from '../store/topologyStore';
import { useToasts } from '../components/Toasts';

const API_BASE = '';
const WS_BASE = `ws://${window.location.host}`;

export interface LocatorEvent {
  type: string;
  data: Record<string, unknown>;
}

export interface LocatorParams {
  gateways: { ip: string; label: string; vendor: string }[];
  username: string;
  password: string;
  enable_secret: string;
  neighbor_protocol: string;
}

export interface LocatorCallbacks {
  onEvent: (ev: LocatorEvent) => void;
  onDone: () => void;
}

export function useLocatorWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const setLocatorActive = useTopology((s) => s.setLocatorActive);
  const addLocatorPath = useTopology((s) => s.addLocatorPath);
  const clearLocator = useTopology((s) => s.clearLocator);
  const addToast = useToasts((s) => s.add);

  const locate = useCallback(
    async (query: string, params: LocatorParams, callbacks: LocatorCallbacks) => {
      wsRef.current?.close();
      clearLocator();

      const res = await fetch(`${API_BASE}/api/locate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query,
          gateways: params.gateways,
          username: params.username,
          password: params.password,
          enable_secret: params.enable_secret,
          neighbor_protocol: params.neighbor_protocol,
        }),
      });

      if (!res.ok) {
        addToast({ kind: 'error', message: 'Failed to start locate job' });
        callbacks.onDone();
        return;
      }

      const { job_id } = await res.json();
      const ws = new WebSocket(`${WS_BASE}/ws/locate/${job_id}`);
      wsRef.current = ws;

      ws.onmessage = (msg) => {
        const ev: LocatorEvent = JSON.parse(msg.data);
        callbacks.onEvent(ev);

        // Update canvas highlight state
        if (ev.type === 'hop_start') {
          setLocatorActive(ev.data.device as string);
          addLocatorPath(ev.data.device as string);
        } else if (ev.type === 'found') {
          setLocatorActive(null);
          addLocatorPath(ev.data.device as string);
          addToast({
            kind: 'success',
            message: `Found! ${ev.data.device} → port ${ev.data.port} (VLAN ${ev.data.vlan})`,
          });
          callbacks.onDone();
          ws.close();
        } else if (ev.type === 'not_found') {
          setLocatorActive(null);
          addToast({ kind: 'error', message: 'Device not found in topology' });
          callbacks.onDone();
          ws.close();
        } else if (ev.type === 'error') {
          setLocatorActive(null);
          addToast({ kind: 'error', message: `Locator error: ${ev.data.reason ?? ev.data.detail}` });
          callbacks.onDone();
          ws.close();
        }
      };

      ws.onerror = () => {
        setLocatorActive(null);
        addToast({ kind: 'error', message: 'Locator WebSocket connection lost' });
        callbacks.onDone();
      };
    },
    [clearLocator, setLocatorActive, addLocatorPath, addToast],
  );

  const cancel = useCallback(() => {
    wsRef.current?.close();
    wsRef.current = null;
    clearLocator();
  }, [clearLocator]);

  return { locate, cancel };
}

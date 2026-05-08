import { useCallback, useRef } from 'react';
import { useTopology } from '../store/topologyStore';
import { useToasts } from '../components/Toasts';
import type { WSEvent } from '../lib/types';

const API_BASE = '';
const WS_BASE = `ws://${window.location.host}`;

export function useDiscoveryWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const reset = useTopology((s) => s.reset);
  const setStatus = useTopology((s) => s.setStatus);
  const addDevice = useTopology((s) => s.addDevice);
  const addLink = useTopology((s) => s.addLink);
  const addIssue = useTopology((s) => s.addIssue);
  const setProgress = useTopology((s) => s.setProgress);
  const markSeed = useTopology((s) => s.markSeed);
  const addToast = useToasts((s) => s.add);

  const start = useCallback(
    async (params: {
      seeds: string[];
      username: string;
      password: string;
      enable_secret?: string;
      depth: number;
      protocol: 'ssh' | 'telnet' | 'auto';
      device_type: string;
    }) => {
      reset();
      setStatus('discovering');

      const res = await fetch(`${API_BASE}/api/discovery`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          seeds: params.seeds,
          credentials: {
            username: params.username,
            password: params.password,
            enable_secret: params.enable_secret || null,
          },
          depth: params.depth,
          protocol: params.protocol,
          device_type: params.device_type,
          concurrency: 10,
        }),
      });

      if (!res.ok) {
        setStatus('error');
        addIssue({ ip: '*', reason: 'job_creation_failed', detail: await res.text(), timestamp: new Date().toISOString() });
        addToast({ kind: 'error', message: 'Failed to start discovery job' });
        return;
      }

      const { job_id } = await res.json();
      const ws = new WebSocket(`${WS_BASE}/ws/discovery/${job_id}`);
      wsRef.current = ws;

      ws.onmessage = (msg) => {
        const ev: WSEvent = JSON.parse(msg.data);
        switch (ev.type) {
          case 'started':
            break;
          case 'device_discovered':
            addDevice(ev.data);
            if (ev.data.discovered_via === 'seed') markSeed(ev.data.id);
            addToast({ kind: 'success', message: `Discovered ${ev.data.hostname} (${ev.data.mgmt_ip})` });
            break;
          case 'neighbor_link':
            addLink(ev.data);
            break;
          case 'progress':
            setProgress(ev.data);
            break;
          case 'warning':
            addIssue(ev.data);
            addToast({ kind: 'error', message: `${ev.data.ip}: ${ev.data.reason}` });
            break;
          case 'error':
            addIssue({ ip: '*', reason: ev.data.reason, detail: ev.data.detail, timestamp: new Date().toISOString() });
            setStatus('error');
            addToast({ kind: 'error', message: ev.data.reason });
            break;
          case 'complete':
            setStatus('complete');
            const d = (ev.data as any);
            addToast({ kind: 'success', message: `Complete — ${d.total_devices} devices, ${d.total_links} links in ${d.duration_s}s` });
            break;
        }
      };

      ws.onerror = () => {
        setStatus('error');
        addToast({ kind: 'error', message: 'WebSocket connection lost' });
      };
    },
    [reset, setStatus, addDevice, addLink, addIssue, setProgress, markSeed, addToast],
  );

  const stop = useCallback(() => {
    wsRef.current?.close();
    wsRef.current = null;
  }, []);

  return { start, stop };
}

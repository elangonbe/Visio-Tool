import { useEffect, useMemo, useState, useCallback } from 'react';
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  ReactFlowProvider,
  useReactFlow,
  ConnectionMode,
  type Node,
  type Edge,
  type Connection,
} from '@xyflow/react';
import { motion } from 'framer-motion';
import { Search, X, Maximize2, Plus } from 'lucide-react';
import { useTopology } from '../../store/topologyStore';
import { DeviceNode } from './DeviceNode';
import { InterfaceEdge } from './InterfaceEdge';
import { applyDagreLayout, applyCircularLayout } from '../../hooks/useLayout';
import { DEVICE_COLORS } from '../../lib/icons';
import type { Device } from '../../lib/types';

const nodeTypes = { device: DeviceNode };
const edgeTypes = { interface: InterfaceEdge };

type LayoutMode = 'TB' | 'LR' | 'circular';

function CanvasInner() {
  const devices = useTopology((s) => s.devices);
  const links = useTopology((s) => s.links);
  const seedIds = useTopology((s) => s.seedIds);
  const status = useTopology((s) => s.status);
  const addDevice = useTopology((s) => s.addDevice);
  const addLink = useTopology((s) => s.addLink);
  const selectDevice = useTopology((s) => s.selectDevice);
  const selectLink = useTopology((s) => s.selectLink);

  const [layoutMode, setLayoutMode] = useState<LayoutMode>('TB');
  const [search, setSearch] = useState('');
  const [fullscreen, setFullscreen] = useState(false);

  const { fitView, screenToFlowPosition } = useReactFlow();

  const { nodes, edges } = useMemo(() => {
    const q = search.toLowerCase().trim();

    const ns: Node[] = Array.from(devices.values()).map((d) => {
      const matched =
        !q ||
        d.hostname.toLowerCase().includes(q) ||
        d.mgmt_ip.includes(q) ||
        (d.model ?? '').toLowerCase().includes(q) ||
        (d.serial ?? '').toLowerCase().includes(q);

      return {
        id: d.id,
        type: 'device',
        position: { x: 0, y: 0 },
        data: { device: d, isSeed: seedIds.has(d.id) && status === 'discovering' },
        style: q && !matched ? { opacity: 0.15, pointerEvents: 'none' as const } : undefined,
      };
    });

    const es: Edge[] = Array.from(links.values()).map((l) => ({
      id: l.id,
      source: l.src_device_id,
      target: l.dst_device_id,
      type: 'interface',
      data: {
        srcInterface: l.src_interface,
        dstInterface: l.dst_interface,
        protocol: l.discovery_protocol,
        linkId: l.id,
      },
    }));

    if (layoutMode === 'circular') {
      return applyCircularLayout(ns, es);
    }
    return applyDagreLayout(ns, es, layoutMode);
  }, [devices, links, seedIds, status, layoutMode, search]);

  useEffect(() => {
    const t = setTimeout(() => fitView({ padding: 0.15, duration: 500 }), 50);
    return () => clearTimeout(t);
  }, [layoutMode, fitView]);

  useEffect(() => {
    if (status === 'complete') {
      setTimeout(() => fitView({ padding: 0.15, duration: 600 }), 100);
    }
  }, [status, fitView]);

  const isEmpty = devices.size === 0;

  const toggleFullscreen = useCallback(() => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen().then(() => setFullscreen(true));
    } else {
      document.exitFullscreen().then(() => setFullscreen(false));
    }
  }, []);

  const handleAddDevice = useCallback(() => {
    const center = screenToFlowPosition({ x: window.innerWidth / 2, y: window.innerHeight / 2 });
    const newDevice: Device = {
      id: crypto.randomUUID(),
      hostname: 'New Device',
      mgmt_ip: '0.0.0.0',
      device_type: 'unknown',
      vendor: 'Unknown',
      interfaces: [],
      discovered_via: 'seed',
      discovered_at: new Date().toISOString(),
    };
    addDevice(newDevice);
    setTimeout(() => selectDevice(newDevice.id), 50);
  }, [addDevice, selectDevice, screenToFlowPosition]);

  const onConnect = useCallback(
    (params: Connection) => {
      if (!params.source || !params.target || params.source === params.target) return;
      const newLink = {
        id: crypto.randomUUID(),
        src_device_id: params.source,
        dst_device_id: params.target,
        src_interface: '',
        dst_interface: '',
        discovery_protocol: 'cdp' as const,
      };
      addLink(newLink);
      setTimeout(() => selectLink(newLink.id), 50);
    },
    [addLink, selectLink],
  );

  return (
    <div className="relative w-full h-full bg-grid">
      {isEmpty && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="absolute inset-0 flex items-center justify-center pointer-events-none z-10"
        >
          <div className="text-center">
            <div className="text-slate-400 text-sm">No topology yet</div>
            <div className="text-slate-300 text-xs mt-1">
              Enter seed IPs and start discovery, or add a device manually
            </div>
          </div>
        </motion.div>
      )}

      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        onConnect={onConnect}
        fitView
        fitViewOptions={{ padding: 0.2, duration: 600 }}
        proOptions={{ hideAttribution: true }}
        defaultEdgeOptions={{ type: 'interface' }}
        connectionRadius={50}
        connectionMode={ConnectionMode.Loose}
        elevateEdgesOnSelect
      >
        <Background gap={40} size={1} color="#cbd5e1" />
        <Controls position="bottom-right" />
        <MiniMap
          position="bottom-left"
          nodeColor={(n) => {
            const d = (n.data as any)?.device;
            return d ? DEVICE_COLORS[d.device_type as keyof typeof DEVICE_COLORS] : '#94a3b8';
          }}
          maskColor="rgba(248, 250, 252, 0.7)"
          style={{ background: '#ffffff', border: '1px solid #e2e8f0' }}
          pannable
          zoomable
        />
      </ReactFlow>

      {/* Top toolbar */}
      <div className="absolute top-4 right-4 flex items-center gap-2">
        {/* Search */}
        <div
          className="flex items-center gap-1.5 rounded-lg px-2.5 py-1.5"
          style={{ background: '#ffffff', border: '1px solid #e2e8f0', boxShadow: '0 1px 4px rgba(15,23,42,0.07)' }}
        >
          <Search size={12} className="text-slate-400 shrink-0" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search devices…"
            className="bg-transparent text-xs text-slate-700 placeholder-slate-400 outline-none w-32"
          />
          {search && (
            <button onClick={() => setSearch('')} className="text-slate-400 hover:text-slate-600 transition">
              <X size={11} />
            </button>
          )}
        </div>

        {/* Layout toggle */}
        <div
          className="flex gap-1 rounded-lg p-1"
          style={{ background: '#ffffff', border: '1px solid #e2e8f0', boxShadow: '0 1px 4px rgba(15,23,42,0.07)' }}
        >
          {(['TB', 'LR', 'circular'] as const).map((m) => (
            <button
              key={m}
              onClick={() => setLayoutMode(m)}
              className={`px-2.5 py-1 rounded text-xs font-medium transition ${
                layoutMode === m
                  ? 'bg-blue-500 text-white'
                  : 'text-slate-500 hover:text-slate-800 hover:bg-slate-100'
              }`}
            >
              {m === 'TB' ? 'Top↓' : m === 'LR' ? 'Left→' : '○'}
            </button>
          ))}
        </div>

        {/* Add Device */}
        <button
          onClick={handleAddDevice}
          title="Add device manually"
          className="flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium text-white bg-blue-500 hover:bg-blue-600 transition shadow-sm"
        >
          <Plus size={13} />
          Add Device
        </button>

        {/* Fullscreen */}
        <button
          onClick={toggleFullscreen}
          title="Toggle fullscreen"
          className="rounded-lg p-1.5 text-slate-500 hover:text-slate-800 hover:bg-slate-100 transition"
          style={{ background: '#ffffff', border: '1px solid #e2e8f0', boxShadow: '0 1px 4px rgba(15,23,42,0.07)' }}
        >
          <Maximize2 size={14} />
        </button>
      </div>
    </div>
  );
}

export function TopologyCanvas() {
  return (
    <ReactFlowProvider>
      <CanvasInner />
    </ReactFlowProvider>
  );
}

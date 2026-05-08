import { useState, useRef, useCallback, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  MapPin, Search, Terminal, ChevronRight, CheckCircle2, AlertCircle,
  ArrowRight, Loader2, X, Wifi, Lock, Plus, Trash2, ChevronDown,
  Server, Globe, Radio,
} from 'lucide-react';
import { useLocatorWebSocket, type LocatorEvent } from '../../hooks/useLocatorWebSocket';
import { useTopology } from '../../store/topologyStore';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface Gateway {
  id: string;
  ip: string;
  label: string;
  vendor: string;
}

type HopStep =
  | { kind: 'locate_start'; query: string; start_device: string; gateways?: string[] }
  | { kind: 'arp_probe'; target_ip: string; gateways: string[]; detail: string }
  | { kind: 'arp_resolved'; ip: string; mac: string; gateway: string; detail: string }
  | { kind: 'mac_direct'; mac: string; start_gateway: string; detail: string }
  | { kind: 'vendor_detected'; device: string; vendor: string }
  | { kind: 'hop_start'; hop: number; device: string; ip: string; vendor: string }
  | { kind: 'hop_command'; hop: number; device: string; command: string }
  | { kind: 'hop_output'; hop: number; device: string; output: string; highlight: string }
  | { kind: 'hop_result'; hop: number; device: string; type: string; detail: string; port?: string; vlan?: string; next_device?: string }
  | { kind: 'hop_move'; from_device: string; to_device: string; to_ip: string; hop: number }
  | { kind: 'found'; device: string; device_ip: string; port: string; vlan: string; mac: string; ip?: string; hops: number }
  | { kind: 'not_found'; reason: string }
  | { kind: 'error'; reason: string };

const VENDOR_OPTIONS = [
  { value: 'auto',           label: 'Auto-detect' },
  { value: 'cisco_ios',      label: 'Cisco IOS' },
  { value: 'cisco_xe',       label: 'Cisco IOS-XE' },
  { value: 'cisco_nxos',     label: 'Cisco NX-OS' },
  { value: 'cisco_asa',      label: 'Cisco ASA / FTD' },
  { value: 'aruba_os',       label: 'Aruba OS / ProVision' },
  { value: 'aruba_cx',       label: 'Aruba CX' },
  { value: 'hp_procurve',    label: 'HP ProCurve' },
  { value: 'juniper_junos',  label: 'Juniper EX (JunOS)' },
  { value: 'fortinet',       label: 'Fortinet' },
];

// ---------------------------------------------------------------------------
// Step renderers
// ---------------------------------------------------------------------------

function VendorBadge({ vendor }: { vendor: string }) {
  const opt = VENDOR_OPTIONS.find((o) => o.value === vendor);
  return (
    <span className="px-1.5 py-0.5 rounded text-[9px] font-bold tracking-wide bg-violet-50 text-violet-600 border border-violet-100">
      {opt?.label.split(' ')[0] ?? vendor.toUpperCase()}
    </span>
  );
}

function OutputBlock({ output, highlight }: { output: string; highlight: string }) {
  const hlParts = highlight.split(/\s{2,}/)[0];
  return (
    <pre className="text-[10px] font-mono leading-relaxed whitespace-pre-wrap bg-slate-900 text-slate-300 rounded-md p-2.5 mt-1 overflow-x-auto max-h-40">
      {output.split('\n').map((line, i) => (
        <span key={i} className={hlParts && line.includes(hlParts) ? 'text-emerald-400 font-semibold' : ''}>
          {line}{'\n'}
        </span>
      ))}
    </pre>
  );
}

function StepCard({ children }: { children: React.ReactNode }) {
  return (
    <motion.div initial={{ opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }}>
      {children}
    </motion.div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function DeviceLocator() {
  const [query, setQuery] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [enableSecret, setEnableSecret] = useState('');
  const [protocol, setProtocol] = useState<'both' | 'cdp' | 'lldp'>('both');
  const [gateways, setGateways] = useState<Gateway[]>([
    { id: '1', ip: '', label: 'HQ Gateway', vendor: 'auto' },
  ]);
  const [credsOpen, setCredsOpen] = useState(true);
  const [running, setRunning] = useState(false);
  const [steps, setSteps] = useState<HopStep[]>([]);
  const [started, setStarted] = useState(false);

  const clearLocator = useTopology((s) => s.clearLocator);
  const logRef = useRef<HTMLDivElement>(null);
  const { locate, cancel } = useLocatorWebSocket();

  const appendStep = useCallback((step: HopStep) => {
    setSteps((prev) => [...prev, step]);
  }, []);

  useEffect(() => {
    setTimeout(() => {
      logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: 'smooth' });
    }, 60);
  }, [steps.length]);

  const addGateway = () => {
    setGateways((g) => [...g, { id: Date.now().toString(), ip: '', label: `Site ${g.length + 1}`, vendor: 'auto' }]);
  };

  const removeGateway = (id: string) => {
    setGateways((g) => g.filter((gw) => gw.id !== id));
  };

  const updateGateway = (id: string, field: keyof Gateway, value: string) => {
    setGateways((g) => g.map((gw) => (gw.id === id ? { ...gw, [field]: value } : gw)));
  };

  const validGateways = gateways.filter((g) => g.ip.trim());
  const isMockMode = !username || validGateways.length === 0;

  const handleLocate = useCallback(() => {
    if (!query.trim() || running) return;
    setSteps([]);
    setStarted(true);
    setRunning(true);

    const gatewayPayload = validGateways.map((g) => ({
      ip: g.ip.trim(),
      label: g.label.trim(),
      vendor: g.vendor,
    }));

    locate(
      query.trim(),
      {
        gateways: gatewayPayload,
        username,
        password,
        enable_secret: enableSecret,
        neighbor_protocol: protocol,
      },
      {
        onEvent: (ev: LocatorEvent) => {
          const d = ev.data as Record<string, unknown>;
          switch (ev.type) {
            case 'locate_start':
              appendStep({ kind: 'locate_start', query: d.query as string, start_device: '', gateways: d.gateways as string[] });
              break;
            case 'arp_probe':
              appendStep({ kind: 'arp_probe', target_ip: d.target_ip as string, gateways: d.gateways as string[], detail: d.detail as string });
              break;
            case 'arp_resolved':
              appendStep({ kind: 'arp_resolved', ip: d.ip as string, mac: d.mac as string, gateway: d.gateway as string, detail: d.detail as string });
              break;
            case 'mac_direct':
              appendStep({ kind: 'mac_direct', mac: d.mac as string, start_gateway: d.start_gateway as string, detail: d.detail as string });
              break;
            case 'vendor_detected':
              appendStep({ kind: 'vendor_detected', device: d.device as string, vendor: d.vendor as string });
              break;
            case 'hop_start':
              appendStep({ kind: 'hop_start', hop: d.hop as number, device: d.device as string, ip: d.ip as string, vendor: d.vendor as string });
              break;
            case 'hop_command':
              appendStep({ kind: 'hop_command', hop: d.hop as number, device: d.device as string, command: d.command as string });
              break;
            case 'hop_output':
              appendStep({ kind: 'hop_output', hop: d.hop as number, device: d.device as string, output: d.output as string, highlight: d.highlight as string });
              break;
            case 'hop_result':
              appendStep({ kind: 'hop_result', hop: d.hop as number, device: d.device as string, type: d.type as string, detail: d.detail as string, port: d.port as string | undefined, vlan: d.vlan as string | undefined, next_device: d.next_device as string | undefined });
              break;
            case 'hop_move':
              appendStep({ kind: 'hop_move', from_device: d.from_device as string, to_device: d.to_device as string, to_ip: d.to_ip as string, hop: d.hop as number });
              break;
            case 'found':
              appendStep({ kind: 'found', device: d.device as string, device_ip: d.device_ip as string, port: d.port as string, vlan: d.vlan as string, mac: d.mac as string, ip: d.ip as string | undefined, hops: d.hops as number });
              break;
            case 'not_found':
              appendStep({ kind: 'not_found', reason: d.reason as string });
              break;
            case 'error':
              appendStep({ kind: 'error', reason: (d.reason ?? d.detail) as string });
              break;
          }
        },
        onDone: () => setRunning(false),
      },
    );
  }, [query, running, username, password, enableSecret, protocol, validGateways, locate, appendStep]);

  const handleCancel = () => { cancel(); setRunning(false); };
  const handleReset = () => { cancel(); setRunning(false); setStarted(false); setSteps([]); clearLocator(); };

  const canStart = !!query.trim() && !running;

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  return (
    <div className="h-full flex flex-col bg-white">

      {/* ── Config section (scrollable top half) ── */}
      <div className="flex-shrink-0 overflow-y-auto border-b border-slate-100" style={{ maxHeight: started ? '0px' : '100%', transition: 'max-height 0.3s ease' }}>

        {/* Header */}
        <div className="px-4 pt-4 pb-3">
          <div className="flex items-center gap-2.5 mb-3">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center shadow-sm shrink-0">
              <MapPin size={15} className="text-white" />
            </div>
            <div>
              <div className="font-bold text-slate-800 text-sm">MAC / IP Locator</div>
              <div className="text-[10px] text-slate-400 uppercase tracking-widest">Endpoint Finder</div>
            </div>
          </div>

          {/* Query input */}
          <div className="flex gap-1.5 mb-3">
            <div className="flex-1 relative">
              <Wifi size={11} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleLocate()}
                placeholder="10.1.5.50  or  aa:bb:cc:55:00:50"
                disabled={running}
                className="w-full pl-7 pr-2 py-2 bg-white border border-slate-200 rounded-lg text-[11px] text-slate-700 placeholder-slate-300 focus:outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-400/20 transition font-mono disabled:opacity-50"
              />
            </div>
            <button
              onClick={running ? handleCancel : handleLocate}
              disabled={!canStart && !running}
              className={`px-3 py-1.5 rounded-lg text-[11px] font-semibold transition flex items-center gap-1 shrink-0 ${
                running
                  ? 'bg-rose-500 text-white hover:bg-rose-600'
                  : 'bg-violet-500 text-white hover:bg-violet-600 disabled:opacity-40 disabled:cursor-not-allowed'
              }`}
            >
              {running ? <><Loader2 size={11} className="animate-spin" />Stop</> : <><Search size={11} />Locate</>}
            </button>
          </div>

          {isMockMode && (
            <div className="text-[10px] text-amber-600 bg-amber-50 border border-amber-200 rounded px-2 py-1.5 mb-3">
              <strong>Demo mode</strong> — add gateway IPs + credentials below to trace your real network.
            </div>
          )}
        </div>

        {/* Gateway devices */}
        <div className="px-4 pb-3">
          <div className="flex items-center justify-between mb-2">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
              <Server size={10} />
              Site Gateways (L3 switches / routers)
            </div>
            <button
              onClick={addGateway}
              className="flex items-center gap-1 px-2 py-0.5 text-[10px] text-violet-600 hover:bg-violet-50 rounded transition"
            >
              <Plus size={10} />Add
            </button>
          </div>

          <div className="space-y-1.5">
            {gateways.map((gw) => (
              <div key={gw.id} className="flex gap-1 items-start">
                <div className="flex-1 min-w-0 space-y-1">
                  <div className="flex gap-1">
                    <input
                      value={gw.label}
                      onChange={(e) => updateGateway(gw.id, 'label', e.target.value)}
                      placeholder="Label (e.g. HQ, Branch-A)"
                      className="w-28 px-2 py-1 bg-white border border-slate-200 rounded text-[10px] text-slate-600 focus:outline-none focus:border-violet-400 placeholder-slate-300"
                    />
                    <input
                      value={gw.ip}
                      onChange={(e) => updateGateway(gw.id, 'ip', e.target.value)}
                      placeholder="Gateway IP"
                      className="flex-1 px-2 py-1 bg-white border border-slate-200 rounded text-[10px] font-mono text-slate-700 focus:outline-none focus:border-violet-400 placeholder-slate-300"
                    />
                  </div>
                  <select
                    value={gw.vendor}
                    onChange={(e) => updateGateway(gw.id, 'vendor', e.target.value)}
                    className="w-full px-2 py-1 bg-white border border-slate-200 rounded text-[10px] text-slate-600 focus:outline-none focus:border-violet-400"
                  >
                    {VENDOR_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>{o.label}</option>
                    ))}
                  </select>
                </div>
                {gateways.length > 1 && (
                  <button
                    onClick={() => removeGateway(gw.id)}
                    className="mt-1 p-1 text-slate-300 hover:text-rose-400 transition shrink-0"
                  >
                    <Trash2 size={12} />
                  </button>
                )}
              </div>
            ))}
          </div>

          <p className="text-[9px] text-slate-400 mt-1.5">
            Add one gateway per site. ARP is probed on ALL gateways in parallel — whichever has the entry wins.
          </p>
        </div>

        {/* Credentials */}
        <div className="px-4 pb-3">
          <button
            onClick={() => setCredsOpen((o) => !o)}
            className="w-full flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5 hover:text-slate-700 transition"
          >
            <span className="flex items-center gap-1.5"><Lock size={10} />SSH Credentials</span>
            <ChevronDown size={12} className={`transition-transform ${credsOpen ? 'rotate-180' : ''}`} />
          </button>
          <AnimatePresence initial={false}>
            {credsOpen && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                className="overflow-hidden space-y-1.5"
              >
                <input
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="SSH Username"
                  autoComplete="off"
                  className="w-full px-2.5 py-1.5 bg-white border border-slate-200 rounded text-[11px] text-slate-700 focus:outline-none focus:border-violet-400 placeholder-slate-300"
                />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="SSH Password"
                  autoComplete="new-password"
                  className="w-full px-2.5 py-1.5 bg-white border border-slate-200 rounded text-[11px] text-slate-700 focus:outline-none focus:border-violet-400 placeholder-slate-300"
                />
                <input
                  type="password"
                  value={enableSecret}
                  onChange={(e) => setEnableSecret(e.target.value)}
                  placeholder="Enable secret (optional)"
                  autoComplete="new-password"
                  className="w-full px-2.5 py-1.5 bg-white border border-slate-200 rounded text-[11px] text-slate-700 focus:outline-none focus:border-violet-400 placeholder-slate-300"
                />
                <div className="flex items-center gap-1.5">
                  <Radio size={10} className="text-slate-400 shrink-0" />
                  <span className="text-[10px] text-slate-500">Neighbor protocol:</span>
                  {(['both', 'cdp', 'lldp'] as const).map((p) => (
                    <button
                      key={p}
                      onClick={() => setProtocol(p)}
                      className={`px-2 py-0.5 rounded text-[10px] font-medium transition ${protocol === p ? 'bg-violet-500 text-white' : 'text-slate-400 hover:text-slate-600 hover:bg-slate-100'}`}
                    >
                      {p.toUpperCase()}
                    </button>
                  ))}
                </div>
                <p className="text-[9px] text-slate-400">Credentials used for SSH only. Never stored on disk.</p>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {/* ── Trace log ── */}
      {started && (
        <div className="shrink-0 flex items-center justify-between px-4 py-1.5 border-b border-slate-100 bg-slate-50">
          <span className="text-[10px] font-semibold text-slate-500 uppercase tracking-wider">Trace Log</span>
          <button onClick={handleReset} className="flex items-center gap-1 text-[10px] text-slate-400 hover:text-slate-600 transition">
            <X size={10} />Reset
          </button>
        </div>
      )}

      <div ref={logRef} className="flex-1 overflow-y-auto px-4 py-3 space-y-1 min-h-0">
        <AnimatePresence initial={false}>
          {steps.map((step, i) => {
            switch (step.kind) {

              case 'locate_start':
                return (
                  <StepCard key={i}>
                    <div className="text-[10px] text-slate-400 flex items-center gap-1.5 py-1">
                      <Globe size={10} />
                      Tracing <span className="font-mono font-semibold text-slate-700">{step.query}</span>
                      {step.gateways?.length ? ` across ${step.gateways.length} gateway(s)` : ''}
                    </div>
                  </StepCard>
                );

              case 'arp_probe':
                return (
                  <StepCard key={i}>
                    <div className="flex items-center gap-2 py-1.5 px-2.5 rounded-lg bg-blue-50 border border-blue-100 text-[10px] text-blue-700">
                      <Loader2 size={10} className="animate-spin shrink-0" />
                      <span>ARP probe on <strong>{step.gateways.join(', ')}</strong> for {step.target_ip}</span>
                    </div>
                  </StepCard>
                );

              case 'arp_resolved':
                return (
                  <StepCard key={i}>
                    <div className="flex items-center gap-2 py-1.5 px-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-[10px] text-emerald-700">
                      <CheckCircle2 size={10} className="shrink-0" />
                      <span>{step.ip} → <span className="font-mono font-bold">{step.mac}</span> via <strong>{step.gateway}</strong></span>
                    </div>
                  </StepCard>
                );

              case 'mac_direct':
                return (
                  <StepCard key={i}>
                    <div className="text-[10px] text-slate-500 py-1 flex items-center gap-1.5">
                      <ChevronRight size={10} />
                      MAC provided directly — walking from <strong>{step.start_gateway}</strong>
                    </div>
                  </StepCard>
                );

              case 'vendor_detected':
                return (
                  <StepCard key={i}>
                    <div className="text-[10px] text-slate-400 flex items-center gap-1.5 py-0.5 ml-6">
                      <span>Auto-detected:</span>
                      <VendorBadge vendor={step.vendor} />
                      <span>on {step.device}</span>
                    </div>
                  </StepCard>
                );

              case 'hop_start':
                return (
                  <StepCard key={i}>
                    <div className="flex items-center gap-2.5 py-2 mt-1">
                      <div className="w-6 h-6 rounded-full bg-violet-500 flex items-center justify-center shrink-0 text-white text-[10px] font-bold shadow">
                        {step.hop}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-semibold text-slate-800 text-xs">{step.device}</span>
                          <span className="font-mono text-[10px] text-slate-400">{step.ip}</span>
                          <VendorBadge vendor={step.vendor} />
                        </div>
                        <div className="text-[10px] text-slate-400 mt-0.5">SSHing in…</div>
                      </div>
                    </div>
                  </StepCard>
                );

              case 'hop_command':
                return (
                  <StepCard key={i}>
                    <div className="ml-8">
                      <div className="flex items-center gap-1.5 text-[10px] text-slate-400 mb-0.5">
                        <Terminal size={9} />Running
                      </div>
                      <code className="block bg-slate-800 text-emerald-300 text-[10px] font-mono rounded px-2.5 py-1.5">
                        <span className="text-slate-500 select-none">{step.device}# </span>{step.command}
                      </code>
                    </div>
                  </StepCard>
                );

              case 'hop_output':
                return (
                  <StepCard key={i}>
                    <div className="ml-8">
                      <OutputBlock output={step.output} highlight={step.highlight} />
                    </div>
                  </StepCard>
                );

              case 'hop_result': {
                const isUplink = step.type === 'uplink_found';
                const isMac = step.type === 'mac_on_port';
                const isAccess = step.type === 'access_port' || step.type === 'endpoint_confirmed';
                const isBad = step.type === 'mac_not_found';
                const color = isUplink ? '#92400e' : isAccess ? '#166534' : isBad ? '#991b1b' : '#1e40af';
                const bg = isUplink ? '#fffbeb' : isAccess ? '#f0fdf4' : isBad ? '#fff5f5' : '#eff6ff';
                const border = isUplink ? '#fde68a' : isAccess ? '#bbf7d0' : isBad ? '#fecaca' : '#bfdbfe';
                return (
                  <StepCard key={i}>
                    <div className="ml-8 flex items-start gap-1.5 rounded px-2 py-1.5 text-[10px] border mt-0.5"
                      style={{ background: bg, borderColor: border, color }}>
                      {isAccess ? <CheckCircle2 size={10} className="mt-0.5 shrink-0" /> :
                       isBad    ? <AlertCircle  size={10} className="mt-0.5 shrink-0" /> :
                                  <ArrowRight   size={10} className="mt-0.5 shrink-0" />}
                      <span className="flex-1">{step.detail}</span>
                      {(isMac || isUplink) && step.port && (
                        <span className="font-mono font-bold shrink-0">{step.port}</span>
                      )}
                    </div>
                  </StepCard>
                );
              }

              case 'hop_move':
                return (
                  <StepCard key={i}>
                    <div className="flex items-center gap-2 my-2">
                      <div className="h-px flex-1 bg-gradient-to-r from-violet-200 to-violet-400" />
                      <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-violet-500 text-white text-[10px] font-semibold shadow-sm shrink-0">
                        <ArrowRight size={9} />
                        {step.to_device}
                        <span className="opacity-70 font-mono">{step.to_ip}</span>
                      </div>
                      <div className="h-px flex-1 bg-gradient-to-r from-violet-400 to-violet-200" />
                    </div>
                  </StepCard>
                );

              case 'found':
                return (
                  <StepCard key={i}>
                    <motion.div
                      initial={{ scale: 0.94, opacity: 0 }}
                      animate={{ scale: 1, opacity: 1 }}
                      transition={{ type: 'spring', stiffness: 300, damping: 22 }}
                      className="my-3 rounded-xl overflow-hidden shadow-md"
                    >
                      <div className="bg-gradient-to-br from-emerald-500 to-teal-600 px-4 py-3 text-white">
                        <div className="flex items-center gap-2 mb-2.5">
                          <CheckCircle2 size={16} />
                          <span className="font-bold text-sm">Device Located!</span>
                          <span className="ml-auto text-xs opacity-80">{step.hops} hop{step.hops !== 1 ? 's' : ''}</span>
                        </div>
                        <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-[11px]">
                          <div>
                            <div className="opacity-70 text-[9px] uppercase tracking-wider mb-0.5">Switch</div>
                            <div className="font-semibold">{step.device}</div>
                            <div className="opacity-80 font-mono text-[10px]">{step.device_ip}</div>
                          </div>
                          <div>
                            <div className="opacity-70 text-[9px] uppercase tracking-wider mb-0.5">Port</div>
                            <div className="font-semibold font-mono">{step.port}</div>
                            <div className="opacity-80 font-mono text-[10px]">VLAN {step.vlan}</div>
                          </div>
                          <div>
                            <div className="opacity-70 text-[9px] uppercase tracking-wider mb-0.5">MAC</div>
                            <div className="font-mono text-[10px]">{step.mac}</div>
                          </div>
                          {step.ip && (
                            <div>
                              <div className="opacity-70 text-[9px] uppercase tracking-wider mb-0.5">IP</div>
                              <div className="font-mono text-[10px]">{step.ip}</div>
                            </div>
                          )}
                        </div>
                      </div>
                    </motion.div>
                  </StepCard>
                );

              case 'not_found':
                return (
                  <StepCard key={i}>
                    <div className="my-3 rounded-xl bg-rose-50 border border-rose-200 px-4 py-3">
                      <div className="flex items-center gap-2 text-rose-700 mb-1">
                        <AlertCircle size={14} />
                        <span className="font-semibold text-sm">Device Not Found</span>
                      </div>
                      <p className="text-[11px] text-rose-600">{step.reason}</p>
                    </div>
                  </StepCard>
                );

              case 'error':
                return (
                  <StepCard key={i}>
                    <div className="my-1 rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-[11px] text-rose-700">
                      Error: {step.reason}
                    </div>
                  </StepCard>
                );

              default: return null;
            }
          })}
        </AnimatePresence>

        {running && steps.length > 0 && (
          <motion.div
            animate={{ opacity: [0.5, 1, 0.5] }}
            transition={{ repeat: Infinity, duration: 1.4 }}
            className="flex items-center gap-2 text-[10px] text-slate-400 py-2 ml-8"
          >
            <Loader2 size={9} className="animate-spin" />
            Querying…
          </motion.div>
        )}

        {!started && (
          <div className="flex flex-col items-center justify-center h-24 text-center">
            <MapPin size={24} className="text-slate-200 mb-2" />
            <div className="text-[11px] text-slate-400">Configure gateways above, then enter an IP or MAC</div>
          </div>
        )}
      </div>
    </div>
  );
}

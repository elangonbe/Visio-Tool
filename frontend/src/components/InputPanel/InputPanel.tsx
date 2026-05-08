import { useState } from 'react';
import { motion } from 'framer-motion';
import { Network, Lock, ChevronDown, Sparkles, Loader2 } from 'lucide-react';
import { useDiscoveryWebSocket } from '../../hooks/useDiscoveryWebSocket';
import { useTopology } from '../../store/topologyStore';

function parseSeeds(raw: string): string[] {
  return Array.from(
    new Set(
      raw
        .split(/[\s,]+/)
        .map((s) => s.trim())
        .filter(Boolean),
    ),
  );
}

export function InputPanel() {
  const [seedRaw, setSeedRaw] = useState('10.1.0.1');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [enableSecret, setEnableSecret] = useState('');
  const [protocol, setProtocol] = useState<'ssh' | 'telnet' | 'auto'>('auto');
  const [deviceType, setDeviceType] = useState('auto');
  const [depth, setDepth] = useState(2);
  const [credsOpen, setCredsOpen] = useState(true);

  const status = useTopology((s) => s.status);
  const progress = useTopology((s) => s.progress);
  const { start } = useDiscoveryWebSocket();

  const seeds = parseSeeds(seedRaw);
  const isRunning = status === 'discovering';
  const canStart = seeds.length > 0 && !isRunning;

  const handleStart = () => {
    if (!canStart) return;
    start({
      seeds,
      username,
      password,
      enable_secret: enableSecret,
      depth,
      protocol,
      device_type: deviceType,
    });
  };

  return (
    <div className="h-full overflow-y-auto p-5 space-y-5 bg-white">
      {/* Brand */}
      <div className="flex items-center gap-3 pb-2 border-b border-slate-100">
        <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-blue-500 to-blue-600 flex items-center justify-center shadow-sm">
          <Network size={20} className="text-white" />
        </div>
        <div>
          <div className="font-bold text-slate-800">NetTopo</div>
          <div className="text-[10px] text-slate-400 uppercase tracking-widest">Auto-Discovery</div>
        </div>
      </div>

      {/* Seeds */}
      <div>
        <label className="block text-xs font-semibold text-slate-600 mb-2 uppercase tracking-wider">
          Seed IPs / Hostnames
        </label>
        <textarea
          value={seedRaw}
          onChange={(e) => setSeedRaw(e.target.value)}
          rows={4}
          placeholder="10.1.0.1&#10;10.1.0.2, 10.1.0.3&#10;core-sw-01"
          className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm text-slate-700 placeholder-slate-300 focus:outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-400/20 transition font-mono resize-none"
        />
        <div className="mt-1.5 text-[11px] text-slate-400">
          {seeds.length} unique {seeds.length === 1 ? 'target' : 'targets'}
        </div>
      </div>

      {/* Credentials */}
      <div className="rounded-lg border border-slate-200 overflow-hidden">
        <button
          onClick={() => setCredsOpen((o) => !o)}
          className="w-full px-4 py-2.5 flex items-center justify-between text-sm font-medium text-slate-700 hover:bg-slate-50 transition bg-white"
        >
          <span className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <Lock size={12} />
            Credentials
          </span>
          <ChevronDown size={14} className={`text-slate-400 transition-transform ${credsOpen ? 'rotate-180' : ''}`} />
        </button>
        <motion.div
          initial={false}
          animate={{ height: credsOpen ? 'auto' : 0 }}
          className="overflow-hidden"
        >
          <div className="px-4 pb-4 pt-2 space-y-2.5 bg-slate-50/60">
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Username"
              className="panel-input"
              autoComplete="off"
            />
            <input
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              type="password"
              placeholder="Password"
              className="panel-input"
              autoComplete="new-password"
            />
            <input
              value={enableSecret}
              onChange={(e) => setEnableSecret(e.target.value)}
              type="password"
              placeholder="Enable secret (optional)"
              className="panel-input"
              autoComplete="new-password"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                value={protocol}
                onChange={(e) => setProtocol(e.target.value as any)}
                className="panel-input"
              >
                <option value="auto">Auto</option>
                <option value="ssh">SSH</option>
                <option value="telnet">Telnet</option>
              </select>
              <select
                value={deviceType}
                onChange={(e) => setDeviceType(e.target.value)}
                className="panel-input"
              >
                <option value="auto">Auto-detect</option>
                <option value="cisco_ios">Cisco IOS</option>
                <option value="cisco_xe">Cisco IOS-XE</option>
                <option value="cisco_nxos">Cisco NX-OS</option>
                <option value="cisco_wlc">Cisco WLC</option>
                <option value="aruba_os">Aruba OS</option>
              </select>
            </div>
            <div className="text-[10px] text-slate-400">
              Credentials are kept in memory only; never written to disk.
            </div>
          </div>
        </motion.div>
      </div>

      {/* Depth */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
            Discovery Depth
          </label>
          <span className="text-xs font-mono font-semibold text-blue-600">{depth} hop{depth > 1 ? 's' : ''}</span>
        </div>
        <input
          type="range"
          min={1}
          max={5}
          value={depth}
          onChange={(e) => setDepth(Number(e.target.value))}
          className="w-full accent-blue-500"
        />
        <div className="flex justify-between text-[10px] text-slate-400 mt-1">
          <span>Seeds only</span>
          <span>Deep walk</span>
        </div>
      </div>

      {/* Discover button */}
      <motion.button
        whileTap={{ scale: 0.97 }}
        whileHover={canStart ? { scale: 1.02 } : {}}
        onClick={handleStart}
        disabled={!canStart}
        className={`w-full relative overflow-hidden rounded-lg px-4 py-3 font-semibold text-sm transition-all ${
          canStart
            ? 'bg-blue-500 text-white shadow-md shadow-blue-500/25 hover:bg-blue-600'
            : 'bg-slate-100 text-slate-400 cursor-not-allowed'
        }`}
      >
        <div className="relative flex items-center justify-center gap-2">
          {isRunning ? (
            <>
              <Loader2 size={16} className="animate-spin" />
              Discovering…
            </>
          ) : (
            <>
              <Sparkles size={16} />
              Start Discovery
            </>
          )}
        </div>
        {canStart && (
          <div className="absolute inset-0 progress-shimmer opacity-20 pointer-events-none" />
        )}
      </motion.button>

      {/* Live progress */}
      {(isRunning || status === 'complete') && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-3"
        >
          <div className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">Live Progress</div>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div>
              <div className="text-xl font-bold text-emerald-500">{progress.discovered}</div>
              <div className="text-[10px] text-slate-400">Discovered</div>
            </div>
            <div>
              <div className="text-xl font-bold text-blue-500">{progress.queued}</div>
              <div className="text-[10px] text-slate-400">Queued</div>
            </div>
            <div>
              <div className="text-xl font-bold text-rose-500">{progress.failed}</div>
              <div className="text-[10px] text-slate-400">Failed</div>
            </div>
          </div>
        </motion.div>
      )}

      <style>{`
        .panel-input {
          width: 100%;
          padding: 7px 10px;
          background: #ffffff;
          border: 1px solid #e2e8f0;
          border-radius: 6px;
          font-size: 13px;
          color: #0f172a;
          outline: none;
          transition: border-color 0.15s;
        }
        .panel-input:focus {
          border-color: #3b82f6;
          box-shadow: 0 0 0 2px #3b82f620;
        }
        select.panel-input { cursor: pointer; }
      `}</style>
    </div>
  );
}

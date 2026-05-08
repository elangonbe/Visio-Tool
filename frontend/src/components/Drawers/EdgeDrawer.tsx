import { AnimatePresence, motion } from 'framer-motion';
import { useState, useEffect } from 'react';
import { X, ArrowLeftRight, Pencil, Check, Trash2 } from 'lucide-react';
import { useTopology } from '../../store/topologyStore';
import type { Link } from '../../lib/types';

export function EdgeDrawer() {
  const selectedId = useTopology((s) => s.selectedLinkId);
  const links = useTopology((s) => s.links);
  const devices = useTopology((s) => s.devices);
  const select = useTopology((s) => s.selectLink);
  const updateLink = useTopology((s) => s.updateLink);
  const removeLink = useTopology((s) => s.removeLink);

  const link = selectedId ? links.get(selectedId) : null;
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Link | null>(null);

  useEffect(() => {
    setEditing(false);
    setDraft(null);
  }, [selectedId]);

  // Auto-open edit for new manual links (no interface names)
  useEffect(() => {
    if (link && link.src_interface === '' && !editing) {
      setEditing(true);
      setDraft({ ...link });
    }
  }, [link?.id]);

  const startEdit = () => {
    if (!link) return;
    setDraft({ ...link });
    setEditing(true);
  };

  const cancelEdit = () => {
    setEditing(false);
    setDraft(null);
  };

  const saveEdit = () => {
    if (!draft || !selectedId) return;
    updateLink(selectedId, draft);
    setEditing(false);
    setDraft(null);
  };

  const handleDelete = () => {
    if (!selectedId) return;
    removeLink(selectedId);
  };

  const srcDevice = link ? devices.get(link.src_device_id) : null;
  const dstDevice = link ? devices.get(link.dst_device_id) : null;
  const l = editing ? draft : link;

  return (
    <AnimatePresence>
      {link && (
        <motion.div
          initial={{ x: 400, opacity: 0 }}
          animate={{ x: 0, opacity: 1 }}
          exit={{ x: 400, opacity: 0 }}
          transition={{ type: 'spring', stiffness: 300, damping: 30 }}
          className="absolute right-0 top-0 bottom-0 w-[380px] z-20 overflow-y-auto"
          style={{ background: '#ffffff', borderLeft: '1px solid #e2e8f0', boxShadow: '-4px 0 20px rgba(15,23,42,0.08)' }}
        >
          {/* Header */}
          <div
            className="sticky top-0 z-10 px-5 py-3 flex items-center justify-between"
            style={{ background: '#ffffff', borderBottom: '1px solid #e2e8f0' }}
          >
            <div className="flex items-center gap-2 min-w-0 flex-1">
              <ArrowLeftRight size={14} className="text-blue-500 shrink-0" />
              <div className="min-w-0">
                <div className="font-semibold text-slate-800 text-sm">Link Detail</div>
                <div className="text-[11px] text-slate-500 font-mono truncate">
                  {link.src_interface || '?'} ↔ {link.dst_interface || '?'}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-1.5 ml-2 shrink-0">
              {editing ? (
                <>
                  <button
                    onClick={saveEdit}
                    className="flex items-center gap-1 px-2.5 py-1.5 rounded-md bg-blue-500 text-white text-xs font-medium hover:bg-blue-600 transition"
                  >
                    <Check size={12} /> Save
                  </button>
                  <button
                    onClick={cancelEdit}
                    className="flex items-center gap-1 px-2.5 py-1.5 rounded-md bg-slate-100 text-slate-600 text-xs font-medium hover:bg-slate-200 transition"
                  >
                    Cancel
                  </button>
                </>
              ) : (
                <button
                  onClick={startEdit}
                  className="flex items-center gap-1 px-2.5 py-1.5 rounded-md bg-slate-100 text-slate-600 text-xs font-medium hover:bg-slate-200 transition"
                >
                  <Pencil size={12} /> Edit
                </button>
              )}
              <button
                onClick={handleDelete}
                className="p-1.5 rounded-md text-rose-400 hover:bg-rose-50 hover:text-rose-600 transition"
                title="Delete link"
              >
                <Trash2 size={14} />
              </button>
              <button
                onClick={() => select(null)}
                className="p-1.5 rounded-md text-slate-400 hover:bg-slate-100 transition"
              >
                <X size={15} />
              </button>
            </div>
          </div>

          <div className="p-5 space-y-5">
            {/* Protocol */}
            <div className="flex items-center gap-2">
              <span className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">Protocol</span>
              {editing && draft ? (
                <select
                  value={draft.discovery_protocol}
                  onChange={(e) => setDraft({ ...draft, discovery_protocol: e.target.value as Link['discovery_protocol'] })}
                  className="text-[11px] px-2 py-1 rounded border border-slate-200 text-slate-700 outline-none focus:border-blue-400"
                  style={{ background: '#ffffff' }}
                >
                  <option value="cdp">CDP</option>
                  <option value="lldp">LLDP</option>
                  <option value="both">Both</option>
                </select>
              ) : (
                <span
                  className="text-[10px] px-2 py-0.5 rounded-full font-medium"
                  style={{
                    background: link.discovery_protocol === 'cdp' ? '#eff6ff' : link.discovery_protocol === 'lldp' ? '#f0fdf4' : '#f0f9ff',
                    color: link.discovery_protocol === 'cdp' ? '#1d4ed8' : link.discovery_protocol === 'lldp' ? '#15803d' : '#0369a1',
                    border: `1px solid ${link.discovery_protocol === 'cdp' ? '#bfdbfe' : link.discovery_protocol === 'lldp' ? '#bbf7d0' : '#bae6fd'}`,
                  }}
                >
                  {link.discovery_protocol.toUpperCase()}
                </span>
              )}
            </div>

            {/* Interface names edit */}
            {editing && draft && (
              <div
                className="rounded-lg p-4 space-y-3"
                style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}
              >
                <div className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">Interface Names</div>
                <div>
                  <div className="text-[10px] text-slate-500 mb-1">
                    {srcDevice?.hostname ?? 'Source'} interface
                  </div>
                  <input
                    value={draft.src_interface}
                    onChange={(e) => setDraft({ ...draft, src_interface: e.target.value })}
                    placeholder="e.g. GigabitEthernet0/1"
                    className="input-field font-mono text-[11px]"
                  />
                </div>
                <div>
                  <div className="text-[10px] text-slate-500 mb-1">
                    {dstDevice?.hostname ?? 'Destination'} interface
                  </div>
                  <input
                    value={draft.dst_interface}
                    onChange={(e) => setDraft({ ...draft, dst_interface: e.target.value })}
                    placeholder="e.g. GigabitEthernet0/2"
                    className="input-field font-mono text-[11px]"
                  />
                </div>
              </div>
            )}

            {/* Endpoint A */}
            <EndpointCard
              label={`${srcDevice?.hostname ?? 'Source'}`}
              intf={l?.src_interface || '—'}
              device={srcDevice}
            />

            <div className="flex items-center gap-3">
              <div className="flex-1 h-px" style={{ background: '#e2e8f0' }} />
              <ArrowLeftRight size={12} className="text-slate-400" />
              <div className="flex-1 h-px" style={{ background: '#e2e8f0' }} />
            </div>

            {/* Endpoint B */}
            <EndpointCard
              label={`${dstDevice?.hostname ?? 'Destination'}`}
              intf={l?.dst_interface || '—'}
              device={dstDevice}
            />

            <div>
              <div className="text-[10px] uppercase tracking-wider text-slate-400 mb-1">Link ID</div>
              <div className="font-mono text-[10px] text-slate-400 break-all">{link.id}</div>
            </div>
          </div>

          <style>{`
            .input-field {
              width: 100%;
              padding: 5px 8px;
              background: #ffffff;
              border: 1px solid #e2e8f0;
              border-radius: 6px;
              font-size: 12px;
              color: #0f172a;
              outline: none;
              transition: border-color 0.15s;
            }
            .input-field:focus {
              border-color: #3b82f6;
              box-shadow: 0 0 0 2px #3b82f620;
            }
          `}</style>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

function EndpointCard({
  label,
  intf,
  device,
}: {
  label: string;
  intf: string;
  device: ReturnType<typeof useTopology['getState']>['devices'] extends Map<string, infer D> ? D | null | undefined : never;
}) {
  return (
    <div className="rounded-lg p-4" style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}>
      <div className="flex items-center justify-between mb-3">
        <span className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">{label}</span>
        <span
          className="font-mono text-[11px] px-2 py-0.5 rounded"
          style={{ background: '#eff6ff', color: '#1d4ed8', border: '1px solid #bfdbfe' }}
        >
          {intf}
        </span>
      </div>
      {device ? (
        <div className="space-y-1.5 text-xs">
          <div className="flex justify-between">
            <span className="text-slate-500">IP</span>
            <span className="text-slate-700 font-mono">{device.mgmt_ip}</span>
          </div>
          {device.model && (
            <div className="flex justify-between">
              <span className="text-slate-500">Model</span>
              <span className="text-slate-700">{device.model}</span>
            </div>
          )}
          <div className="flex justify-between">
            <span className="text-slate-500">Type</span>
            <span className="text-slate-700 capitalize">{device.device_type.replace('_', ' ')}</span>
          </div>
        </div>
      ) : (
        <div className="text-xs text-slate-400">Device info unavailable</div>
      )}
    </div>
  );
}

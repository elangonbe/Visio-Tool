import { AnimatePresence, motion } from 'framer-motion';
import { useState, useEffect } from 'react';
import { X, Pencil, Check, Trash2, Plus } from 'lucide-react';
import { useTopology } from '../../store/topologyStore';
import type { Device, Interface, DeviceType } from '../../lib/types';

const DEVICE_TYPES: DeviceType[] = [
  'router', 'l3_switch', 'l2_switch', 'wlc', 'ap', 'firewall', 'phone', 'server', 'unknown',
];

export function DeviceDrawer() {
  const selectedId = useTopology((s) => s.selectedDeviceId);
  const devices = useTopology((s) => s.devices);
  const select = useTopology((s) => s.selectDevice);
  const updateDevice = useTopology((s) => s.updateDevice);
  const removeDevice = useTopology((s) => s.removeDevice);

  const device = selectedId ? devices.get(selectedId) : null;
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Device | null>(null);

  // When a new device is selected, reset edit mode
  useEffect(() => {
    setEditing(false);
    setDraft(null);
  }, [selectedId]);

  // Auto-open edit mode for brand new manual devices
  useEffect(() => {
    if (device && device.hostname === 'New Device' && !editing) {
      setEditing(true);
      setDraft({ ...device });
    }
  }, [device?.id]);

  const startEdit = () => {
    if (!device) return;
    setDraft({ ...device, interfaces: device.interfaces.map((i) => ({ ...i })) });
    setEditing(true);
  };

  const cancelEdit = () => {
    setEditing(false);
    setDraft(null);
  };

  const saveEdit = () => {
    if (!draft || !selectedId) return;
    updateDevice(selectedId, draft);
    setEditing(false);
    setDraft(null);
  };

  const handleDelete = () => {
    if (!selectedId) return;
    if (confirm('Delete this device and all its connections?')) {
      removeDevice(selectedId);
    }
  };

  const addInterface = () => {
    if (!draft) return;
    const newIface: Interface = {
      name: `GigabitEthernet${draft.interfaces.length + 1}/0`,
      short_name: `Gi${draft.interfaces.length + 1}/0`,
      status: 'up',
    };
    setDraft({ ...draft, interfaces: [...draft.interfaces, newIface] });
  };

  const updateIface = (idx: number, key: keyof Interface, value: string) => {
    if (!draft) return;
    const updated = draft.interfaces.map((iface, i) =>
      i === idx ? { ...iface, [key]: value } : iface,
    );
    setDraft({ ...draft, interfaces: updated });
  };

  const removeIface = (idx: number) => {
    if (!draft) return;
    setDraft({ ...draft, interfaces: draft.interfaces.filter((_, i) => i !== idx) });
  };

  const d = editing ? draft : device;

  return (
    <AnimatePresence>
      {device && (
        <motion.div
          initial={{ x: 400, opacity: 0 }}
          animate={{ x: 0, opacity: 1 }}
          exit={{ x: 400, opacity: 0 }}
          transition={{ type: 'spring', stiffness: 300, damping: 30 }}
          className="absolute right-0 top-0 bottom-0 w-[400px] z-20 overflow-y-auto"
          style={{ background: '#ffffff', borderLeft: '1px solid #e2e8f0', boxShadow: '-4px 0 20px rgba(15,23,42,0.08)' }}
        >
          {/* Header */}
          <div
            className="sticky top-0 z-10 px-5 py-3 flex items-center justify-between"
            style={{ background: '#ffffff', borderBottom: '1px solid #e2e8f0' }}
          >
            <div className="min-w-0 flex-1">
              <div className="font-semibold text-slate-800 truncate text-sm">{device.hostname}</div>
              <div className="text-[11px] text-slate-500 font-mono">{device.mgmt_ip}</div>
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
                title="Delete device"
              >
                <Trash2 size={14} />
              </button>
              <button
                onClick={() => select(null)}
                className="p-1.5 rounded-md text-slate-400 hover:bg-slate-100 hover:text-slate-600 transition"
              >
                <X size={15} />
              </button>
            </div>
          </div>

          <div className="p-5 space-y-5">
            {/* Device Info */}
            <section>
              <div className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold mb-3">Device Info</div>
              {editing && draft ? (
                <div className="space-y-2.5">
                  <Field label="Hostname">
                    <input
                      value={draft.hostname}
                      onChange={(e) => setDraft({ ...draft, hostname: e.target.value })}
                      className="input-field"
                    />
                  </Field>
                  <Field label="Management IP">
                    <input
                      value={draft.mgmt_ip}
                      onChange={(e) => setDraft({ ...draft, mgmt_ip: e.target.value })}
                      className="input-field font-mono"
                    />
                  </Field>
                  <Field label="Device Type">
                    <select
                      value={draft.device_type}
                      onChange={(e) => setDraft({ ...draft, device_type: e.target.value as DeviceType })}
                      className="input-field"
                    >
                      {DEVICE_TYPES.map((t) => (
                        <option key={t} value={t}>{t.replace('_', ' ')}</option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Vendor">
                    <input
                      value={draft.vendor}
                      onChange={(e) => setDraft({ ...draft, vendor: e.target.value })}
                      className="input-field"
                    />
                  </Field>
                  <Field label="Model">
                    <input
                      value={draft.model ?? ''}
                      onChange={(e) => setDraft({ ...draft, model: e.target.value || null })}
                      className="input-field"
                      placeholder="e.g. Catalyst 9300"
                    />
                  </Field>
                  <Field label="Serial">
                    <input
                      value={draft.serial ?? ''}
                      onChange={(e) => setDraft({ ...draft, serial: e.target.value || null })}
                      className="input-field font-mono"
                      placeholder="Serial number"
                    />
                  </Field>
                  <Field label="OS Version">
                    <input
                      value={draft.os_version ?? ''}
                      onChange={(e) => setDraft({ ...draft, os_version: e.target.value || null })}
                      className="input-field"
                      placeholder="e.g. 16.12.4"
                    />
                  </Field>
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <ReadField label="Vendor" value={d?.vendor ?? '—'} />
                  <ReadField label="Model" value={d?.model || '—'} />
                  <ReadField label="Serial" value={d?.serial || '—'} mono />
                  <ReadField label="OS" value={d?.os_version || '—'} />
                  <ReadField label="Type" value={d?.device_type.replace('_', ' ') ?? '—'} />
                  <ReadField label="Discovered via" value={d?.discovered_via ?? '—'} />
                </div>
              )}
            </section>

            {/* Interfaces */}
            <section>
              <div className="flex items-center justify-between mb-3">
                <div className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">
                  Interfaces · {(editing ? draft : device)?.interfaces.length ?? 0}
                </div>
                {editing && (
                  <button
                    onClick={addInterface}
                    className="flex items-center gap-1 text-[10px] text-blue-500 hover:text-blue-700 transition font-medium"
                  >
                    <Plus size={11} /> Add Interface
                  </button>
                )}
              </div>

              {editing && draft ? (
                <div className="space-y-2">
                  {draft.interfaces.map((iface, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg p-3 space-y-2"
                      style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-[10px] uppercase text-slate-400 font-semibold">Interface {idx + 1}</span>
                        <button
                          onClick={() => removeIface(idx)}
                          className="text-rose-400 hover:text-rose-600 transition"
                        >
                          <X size={12} />
                        </button>
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <Field label="Name">
                          <input
                            value={iface.name}
                            onChange={(e) => {
                              updateIface(idx, 'name', e.target.value);
                              updateIface(idx, 'short_name', e.target.value);
                            }}
                            className="input-field font-mono text-[11px]"
                          />
                        </Field>
                        <Field label="Short Name">
                          <input
                            value={iface.short_name}
                            onChange={(e) => updateIface(idx, 'short_name', e.target.value)}
                            className="input-field font-mono text-[11px]"
                          />
                        </Field>
                        <Field label="Status">
                          <select
                            value={iface.status}
                            onChange={(e) => updateIface(idx, 'status', e.target.value)}
                            className="input-field text-[11px]"
                          >
                            <option value="up">up</option>
                            <option value="down">down</option>
                            <option value="admin-down">admin-down</option>
                            <option value="unknown">unknown</option>
                          </select>
                        </Field>
                        <Field label="VLAN">
                          <input
                            value={iface.vlan ?? ''}
                            onChange={(e) => updateIface(idx, 'vlan', e.target.value)}
                            className="input-field text-[11px]"
                            placeholder="e.g. 10"
                          />
                        </Field>
                        <Field label="IP Address">
                          <input
                            value={iface.ip_address ?? ''}
                            onChange={(e) => updateIface(idx, 'ip_address', e.target.value)}
                            className="input-field font-mono text-[11px]"
                            placeholder="10.0.0.1/24"
                          />
                        </Field>
                        <Field label="Description">
                          <input
                            value={iface.description ?? ''}
                            onChange={(e) => updateIface(idx, 'description', e.target.value)}
                            className="input-field text-[11px]"
                            placeholder="uplink to core"
                          />
                        </Field>
                      </div>
                    </div>
                  ))}
                  {draft.interfaces.length === 0 && (
                    <div className="text-xs text-slate-400 text-center py-4">
                      No interfaces — click Add Interface to create one
                    </div>
                  )}
                </div>
              ) : (
                <div style={{ border: '1px solid #e2e8f0', borderRadius: 8, overflow: 'hidden' }}>
                  <table className="w-full text-[11px]">
                    <thead style={{ background: '#f8fafc' }}>
                      <tr className="text-slate-500">
                        <th className="text-left px-3 py-2 font-medium">Interface</th>
                        <th className="text-left px-3 py-2 font-medium">Status</th>
                        <th className="text-left px-3 py-2 font-medium">VLAN</th>
                        <th className="text-left px-3 py-2 font-medium">IP</th>
                      </tr>
                    </thead>
                    <tbody>
                      {device.interfaces.map((i, idx) => (
                        <tr key={idx} style={{ borderTop: '1px solid #e2e8f0' }}>
                          <td className="px-3 py-2 font-mono text-slate-700">{i.short_name}</td>
                          <td className="px-3 py-2">
                            <span
                              className="inline-block w-1.5 h-1.5 rounded-full mr-1.5"
                              style={{ background: i.status === 'up' ? '#10b981' : '#94a3b8' }}
                            />
                            <span className="text-slate-500">{i.status}</span>
                          </td>
                          <td className="px-3 py-2 text-slate-500">{i.vlan || '—'}</td>
                          <td className="px-3 py-2 font-mono text-slate-500">{i.ip_address || '—'}</td>
                        </tr>
                      ))}
                      {device.interfaces.length === 0 && (
                        <tr>
                          <td colSpan={4} className="px-3 py-4 text-center text-slate-400">
                            No interface data
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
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
            select.input-field {
              cursor: pointer;
            }
          `}</style>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wider text-slate-400 mb-1">{label}</div>
      {children}
    </div>
  );
}

function ReadField({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wider text-slate-400 mb-0.5">{label}</div>
      <div className={`text-slate-700 text-xs ${mono ? 'font-mono' : ''} truncate`}>{value}</div>
    </div>
  );
}

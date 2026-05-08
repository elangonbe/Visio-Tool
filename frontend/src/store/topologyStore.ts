import { create } from 'zustand';
import type { Device, Link, Issue } from '../lib/types';

interface TopologyState {
  devices: Map<string, Device>;
  links: Map<string, Link>;
  issues: Issue[];
  status: 'idle' | 'discovering' | 'complete' | 'error';
  progress: { discovered: number; queued: number; failed: number };
  seedIds: Set<string>;
  selectedDeviceId: string | null;
  selectedLinkId: string | null;
  // Locator: hostname of the device currently being queried (for canvas pulse)
  locatorActiveDevice: string | null;
  // Locator: hostnames of all devices visited so far in the trace
  locatorPath: string[];

  reset: () => void;
  setStatus: (s: TopologyState['status']) => void;
  addDevice: (d: Device) => void;
  addLink: (l: Link) => void;
  updateDevice: (id: string, updates: Partial<Device>) => void;
  updateLink: (id: string, updates: Partial<Link>) => void;
  removeDevice: (id: string) => void;
  removeLink: (id: string) => void;
  addIssue: (i: Issue) => void;
  setProgress: (p: TopologyState['progress']) => void;
  markSeed: (id: string) => void;
  selectDevice: (id: string | null) => void;
  selectLink: (id: string | null) => void;
  setLocatorActive: (hostname: string | null) => void;
  addLocatorPath: (hostname: string) => void;
  clearLocator: () => void;
}

export const useTopology = create<TopologyState>((set) => ({
  devices: new Map(),
  links: new Map(),
  issues: [],
  status: 'idle',
  progress: { discovered: 0, queued: 0, failed: 0 },
  seedIds: new Set(),
  selectedDeviceId: null,
  selectedLinkId: null,
  locatorActiveDevice: null,
  locatorPath: [],

  reset: () =>
    set({
      devices: new Map(),
      links: new Map(),
      issues: [],
      status: 'idle',
      progress: { discovered: 0, queued: 0, failed: 0 },
      seedIds: new Set(),
      selectedDeviceId: null,
      selectedLinkId: null,
    }),
  setStatus: (status) => set({ status }),
  addDevice: (d) =>
    set((state) => {
      const next = new Map(state.devices);
      next.set(d.id, d);
      return { devices: next };
    }),
  addLink: (l) =>
    set((state) => {
      const next = new Map(state.links);
      next.set(l.id, l);
      return { links: next };
    }),
  updateDevice: (id, updates) =>
    set((state) => {
      const existing = state.devices.get(id);
      if (!existing) return {};
      const next = new Map(state.devices);
      next.set(id, { ...existing, ...updates });
      return { devices: next };
    }),
  updateLink: (id, updates) =>
    set((state) => {
      const existing = state.links.get(id);
      if (!existing) return {};
      const next = new Map(state.links);
      next.set(id, { ...existing, ...updates });
      return { links: next };
    }),
  removeDevice: (id) =>
    set((state) => {
      const nextDevices = new Map(state.devices);
      nextDevices.delete(id);
      const nextLinks = new Map(state.links);
      for (const [lid, l] of nextLinks) {
        if (l.src_device_id === id || l.dst_device_id === id) nextLinks.delete(lid);
      }
      return { devices: nextDevices, links: nextLinks, selectedDeviceId: null };
    }),
  removeLink: (id) =>
    set((state) => {
      const next = new Map(state.links);
      next.delete(id);
      return { links: next, selectedLinkId: null };
    }),
  addIssue: (i) => set((state) => ({ issues: [...state.issues, i] })),
  setProgress: (progress) => set({ progress }),
  markSeed: (id) =>
    set((state) => {
      const next = new Set(state.seedIds);
      next.add(id);
      return { seedIds: next };
    }),
  selectDevice: (selectedDeviceId) => set({ selectedDeviceId, selectedLinkId: null }),
  selectLink: (selectedLinkId) => set({ selectedLinkId, selectedDeviceId: null }),
  setLocatorActive: (hostname) => set({ locatorActiveDevice: hostname }),
  addLocatorPath: (hostname) =>
    set((state) => ({
      locatorPath: state.locatorPath.includes(hostname)
        ? state.locatorPath
        : [...state.locatorPath, hostname],
    })),
  clearLocator: () => set({ locatorActiveDevice: null, locatorPath: [] }),
}));

export type DeviceType =
  | 'router'
  | 'l3_switch'
  | 'l2_switch'
  | 'wlc'
  | 'ap'
  | 'firewall'
  | 'phone'
  | 'server'
  | 'unknown';

export interface Interface {
  name: string;
  short_name: string;
  status: 'up' | 'down' | 'admin-down' | 'unknown';
  description?: string | null;
  vlan?: string | null;
  speed?: string | null;
  duplex?: string | null;
  ip_address?: string | null;
}

export interface Device {
  id: string;
  hostname: string;
  mgmt_ip: string;
  model?: string | null;
  serial?: string | null;
  os_version?: string | null;
  device_type: DeviceType;
  vendor: string;
  interfaces: Interface[];
  discovered_via: 'seed' | 'cdp' | 'lldp';
  discovered_at: string;
}

export interface Link {
  id: string;
  src_device_id: string;
  src_interface: string;
  dst_device_id: string;
  dst_interface: string;
  discovery_protocol: 'cdp' | 'lldp' | 'both';
  src_hostname?: string;
  dst_hostname?: string;
}

export interface Issue {
  ip: string;
  reason: string;
  detail?: string | null;
  timestamp: string;
}

export type WSEvent =
  | { type: 'started'; data: { seeds: string[]; mock?: boolean } }
  | { type: 'device_discovered'; data: Device }
  | { type: 'neighbor_link'; data: Link }
  | { type: 'progress'; data: { discovered: number; queued: number; failed: number } }
  | { type: 'warning'; data: Issue }
  | { type: 'error'; data: { reason: string; detail?: string } }
  | { type: 'complete'; data: { total_devices: number; total_links: number; duration_s: number } };

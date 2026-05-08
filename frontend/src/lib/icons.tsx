import type { DeviceType } from './types';

interface IconProps {
  type: DeviceType;
  size?: number;
  className?: string;
}

const COLORS: Record<DeviceType, string> = {
  router: '#3b82f6',
  l3_switch: '#06b6d4',
  l2_switch: '#10b981',
  wlc: '#a855f7',
  ap: '#f59e0b',
  firewall: '#f43f5e',
  phone: '#94a3b8',
  server: '#64748b',
  unknown: '#94a3b8',
};

export function DeviceIcon({ type, size = 36, className = '' }: IconProps) {
  const color = COLORS[type];

  switch (type) {
    case 'router':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" className={className}>
          <circle cx="24" cy="24" r="18" fill={color} fillOpacity="0.18" stroke={color} strokeWidth="1.5" />
          <path d="M14 24h6l3-6 3 12 3-9 3 3h6" fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M16 14l4-4M32 38l4-4M14 32l4 4M34 14l-4-4" stroke={color} strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      );
    case 'l3_switch':
    case 'l2_switch':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" className={className}>
          <rect x="6" y="14" width="36" height="20" rx="3" fill={color} fillOpacity="0.18" stroke={color} strokeWidth="1.5" />
          <path d="M12 22h6M22 22h6M32 22l4 4M16 26l-4-4M26 26h6M36 22l-4 4" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          {type === 'l3_switch' && (
            <text x="24" y="34" textAnchor="middle" fontSize="6" fill={color} fontWeight="bold">L3</text>
          )}
        </svg>
      );
    case 'wlc':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" className={className}>
          <rect x="8" y="18" width="32" height="16" rx="2" fill={color} fillOpacity="0.18" stroke={color} strokeWidth="1.5" />
          <path d="M16 14a8 8 0 0116 0M20 14a4 4 0 018 0" fill="none" stroke={color} strokeWidth="1.5" strokeLinecap="round" />
          <circle cx="24" cy="14" r="1.4" fill={color} />
          <text x="24" y="30" textAnchor="middle" fontSize="6" fill={color} fontWeight="bold">WLC</text>
        </svg>
      );
    case 'ap':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" className={className}>
          <circle cx="24" cy="30" r="6" fill={color} fillOpacity="0.18" stroke={color} strokeWidth="1.5" />
          <path d="M14 22a14 14 0 0120 0M18 26a8 8 0 0112 0" fill="none" stroke={color} strokeWidth="1.5" strokeLinecap="round" />
          <circle cx="24" cy="30" r="1.6" fill={color} />
        </svg>
      );
    case 'firewall':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" className={className}>
          <rect x="8" y="10" width="32" height="28" rx="3" fill={color} fillOpacity="0.18" stroke={color} strokeWidth="1.5" />
          <path d="M8 18h32M8 26h32M14 14v4M22 14v4M30 14v4M38 14v4M10 22v4M18 22v4M26 22v4M34 22v4M14 30v4M22 30v4M30 30v4M38 30v4" stroke={color} strokeWidth="1.2" />
        </svg>
      );
    case 'phone':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" className={className}>
          <rect x="12" y="8" width="24" height="32" rx="3" fill={color} fillOpacity="0.18" stroke={color} strokeWidth="1.5" />
          <rect x="16" y="14" width="16" height="10" rx="1" fill="none" stroke={color} strokeWidth="1.2" />
          <circle cx="24" cy="34" r="2" fill={color} />
        </svg>
      );
    case 'server':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" className={className}>
          <rect x="8" y="10" width="32" height="10" rx="2" fill={color} fillOpacity="0.18" stroke={color} strokeWidth="1.5" />
          <rect x="8" y="22" width="32" height="10" rx="2" fill={color} fillOpacity="0.18" stroke={color} strokeWidth="1.5" />
          <circle cx="14" cy="15" r="1.2" fill={color} />
          <circle cx="14" cy="27" r="1.2" fill={color} />
        </svg>
      );
    default:
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" className={className}>
          <circle cx="24" cy="24" r="16" fill={color} fillOpacity="0.18" stroke={color} strokeWidth="1.5" strokeDasharray="3 3" />
          <text x="24" y="29" textAnchor="middle" fontSize="14" fill={color} fontWeight="bold">?</text>
        </svg>
      );
  }
}

export const DEVICE_COLORS = COLORS;

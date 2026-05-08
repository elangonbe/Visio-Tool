import { memo } from 'react';
import { Handle, Position, NodeProps } from '@xyflow/react';
import { motion } from 'framer-motion';
import { DeviceIcon, DEVICE_COLORS } from '../../lib/icons';
import type { Device } from '../../lib/types';
import { useTopology } from '../../store/topologyStore';

interface DeviceNodeData {
  device: Device;
  isSeed?: boolean;
}

function DeviceNodeComp({ data, selected }: NodeProps) {
  const { device, isSeed } = data as unknown as DeviceNodeData;
  const select = useTopology((s) => s.selectDevice);
  const locatorActive = useTopology((s) => s.locatorActiveDevice);
  const locatorPath = useTopology((s) => s.locatorPath);
  const color = DEVICE_COLORS[device.device_type];

  const isLocatorActive = locatorActive === device.hostname;
  const isLocatorPath = locatorPath.includes(device.hostname);

  const borderColor = isLocatorActive
    ? '#8b5cf6'
    : isLocatorPath
    ? '#10b981'
    : selected
    ? color
    : '#e2e8f0';

  const borderWidth = isLocatorActive || isLocatorPath || selected ? 2 : 1.5;

  const boxShadow = isLocatorActive
    ? `0 0 0 4px #8b5cf640, 0 4px 20px rgba(139,92,246,0.25)`
    : isLocatorPath
    ? `0 0 0 3px #10b98130, 0 4px 16px rgba(16,185,129,0.15)`
    : selected
    ? `0 0 0 3px ${color}22, 0 4px 16px rgba(15,23,42,0.10)`
    : '0 2px 8px rgba(15,23,42,0.08)';

  return (
    <motion.div
      initial={{ scale: 0, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      transition={{ type: 'spring', stiffness: 260, damping: 18 }}
      onClick={() => select(device.id)}
      className="relative cursor-pointer"
      style={{
        background: '#ffffff',
        border: `${borderWidth}px solid ${borderColor}`,
        borderRadius: 10,
        boxShadow,
        minWidth: 176,
        padding: '10px 14px',
        transition: 'box-shadow 0.2s, border 0.2s',
      }}
    >
      {isSeed && <div className="radar-ping absolute inset-0 rounded-xl pointer-events-none" />}
      {isLocatorActive && <div className="locator-ping absolute inset-0 rounded-xl pointer-events-none" />}

      {/* All 4 handles — connectionMode="loose" lets any connect to any */}
      <Handle type="target" position={Position.Top} style={{ top: -7 }} />
      <Handle type="source" position={Position.Bottom} style={{ bottom: -7 }} />
      <Handle type="source" position={Position.Left} id="left" style={{ left: -7, top: '50%', transform: 'translateY(-50%)' }} />
      <Handle type="source" position={Position.Right} id="right" style={{ right: -7, top: '50%', transform: 'translateY(-50%)' }} />

      <div className="flex items-center gap-3">
        <div className="shrink-0 rounded-lg p-0.5" style={{ background: `${color}18` }}>
          <DeviceIcon type={device.device_type} size={34} />
        </div>
        <div className="min-w-0">
          <div className="font-semibold text-slate-800 text-sm truncate leading-tight">{device.hostname}</div>
          <div className="text-[11px] text-slate-500 font-mono truncate">{device.mgmt_ip}</div>
          {device.model && (
            <div className="text-[10px] text-slate-400 truncate mt-0.5">{device.model}</div>
          )}
        </div>
      </div>

      <div className="mt-2 flex items-center gap-2 text-[10px] text-slate-500">
        <span
          className="inline-block w-2 h-2 rounded-full shrink-0"
          style={{ background: color }}
        />
        <span className="uppercase tracking-wide font-medium" style={{ color }}>
          {device.device_type.replace('_', ' ')}
        </span>
        {device.interfaces.length > 0 && (
          <>
            <span className="text-slate-300">·</span>
            <span>{device.interfaces.length} ifaces</span>
          </>
        )}
      </div>
    </motion.div>
  );
}

export const DeviceNode = memo(DeviceNodeComp);

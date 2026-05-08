import { memo } from 'react';
import { BaseEdge, EdgeLabelRenderer, getSmoothStepPath, EdgeProps } from '@xyflow/react';
import { useTopology } from '../../store/topologyStore';

interface InterfaceEdgeData {
  srcInterface: string;
  dstInterface: string;
  protocol: string;
  linkId: string;
}

function InterfaceEdgeComp({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  data,
  selected,
}: EdgeProps) {
  const d = data as unknown as InterfaceEdgeData;
  const select = useTopology((s) => s.selectLink);

  const [edgePath] = getSmoothStepPath({
    sourceX, sourceY, sourcePosition,
    targetX, targetY, targetPosition,
    borderRadius: 8,
  });

  // Place src label 20% along the path from source end
  const srcLabelX = sourceX + (targetX - sourceX) * 0.18;
  const srcLabelY = sourceY + (targetY - sourceY) * 0.18;
  // Place dst label 20% along the path from target end
  const dstLabelX = targetX + (sourceX - targetX) * 0.18;
  const dstLabelY = targetY + (sourceY - targetY) * 0.18;

  const strokeColor = selected ? '#3b82f6' : '#94a3b8';
  const strokeWidth = selected ? 2.5 : 1.5;

  return (
    <>
      <BaseEdge
        id={id}
        path={edgePath}
        style={{
          stroke: strokeColor,
          strokeWidth,
          cursor: 'pointer',
        }}
        interactionWidth={20}
      />

      <EdgeLabelRenderer>
        {d?.srcInterface && (
          <div
            onClick={() => select(d.linkId)}
            className="absolute pointer-events-auto cursor-pointer nodrag nopan"
            style={{
              transform: `translate(-50%, -50%) translate(${srcLabelX}px, ${srcLabelY}px)`,
              zIndex: 10,
            }}
          >
            <span
              style={{
                background: '#ffffff',
                border: '1px solid #e2e8f0',
                borderRadius: 4,
                padding: '1px 5px',
                fontSize: 9,
                fontFamily: 'monospace',
                color: '#475569',
                boxShadow: '0 1px 3px rgba(15,23,42,0.08)',
                whiteSpace: 'nowrap',
                display: 'block',
              }}
            >
              {d.srcInterface}
            </span>
          </div>
        )}
        {d?.dstInterface && (
          <div
            onClick={() => select(d.linkId)}
            className="absolute pointer-events-auto cursor-pointer nodrag nopan"
            style={{
              transform: `translate(-50%, -50%) translate(${dstLabelX}px, ${dstLabelY}px)`,
              zIndex: 10,
            }}
          >
            <span
              style={{
                background: '#ffffff',
                border: '1px solid #e2e8f0',
                borderRadius: 4,
                padding: '1px 5px',
                fontSize: 9,
                fontFamily: 'monospace',
                color: '#475569',
                boxShadow: '0 1px 3px rgba(15,23,42,0.08)',
                whiteSpace: 'nowrap',
                display: 'block',
              }}
            >
              {d.dstInterface}
            </span>
          </div>
        )}
      </EdgeLabelRenderer>
    </>
  );
}

export const InterfaceEdge = memo(InterfaceEdgeComp);

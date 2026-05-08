import { AnimatePresence, motion } from 'framer-motion';
import { AlertTriangle } from 'lucide-react';
import { useTopology } from '../store/topologyStore';

export function IssuesPanel() {
  const issues = useTopology((s) => s.issues);
  if (issues.length === 0) return null;

  return (
    <div className="absolute bottom-4 right-4 max-w-sm z-20">
      <div className="rounded-lg border border-amber-200 overflow-hidden bg-white shadow-lg">
        <div className="px-3 py-2 bg-amber-50 border-b border-amber-100 flex items-center gap-2">
          <AlertTriangle size={14} className="text-amber-500" />
          <span className="text-xs font-semibold text-amber-700">
            Discovery Issues · {issues.length}
          </span>
        </div>
        <div className="max-h-48 overflow-y-auto">
          <AnimatePresence>
            {issues.slice(-6).map((i, idx) => (
              <motion.div
                key={`${i.ip}-${i.timestamp}-${idx}`}
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                className="px-3 py-2 border-b border-slate-100 last:border-b-0 text-[11px]"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-slate-700">{i.ip}</span>
                  <span className="text-amber-600 text-[10px] uppercase font-medium">{i.reason}</span>
                </div>
                {i.detail && <div className="text-slate-400 mt-0.5 truncate">{i.detail}</div>}
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}

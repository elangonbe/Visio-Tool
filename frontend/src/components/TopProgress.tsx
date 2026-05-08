import { motion, AnimatePresence } from 'framer-motion';
import { useTopology } from '../store/topologyStore';

export function TopProgress() {
  const status = useTopology((s) => s.status);

  return (
    <AnimatePresence>
      {status === 'discovering' && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="absolute top-0 left-0 right-0 h-0.5 z-30 overflow-hidden"
        >
          <div className="h-full progress-shimmer" />
        </motion.div>
      )}
    </AnimatePresence>
  );
}

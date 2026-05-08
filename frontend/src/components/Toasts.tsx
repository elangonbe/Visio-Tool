import { useEffect } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { CheckCircle2, WifiOff, X, Info } from 'lucide-react';
import { create } from 'zustand';

export interface Toast {
  id: string;
  kind: 'success' | 'error' | 'info';
  message: string;
}

interface ToastState {
  toasts: Toast[];
  add: (t: Omit<Toast, 'id'>) => string;
  remove: (id: string) => void;
}

export const useToasts = create<ToastState>((set) => ({
  toasts: [],
  add: (t) => {
    const id = Math.random().toString(36).slice(2);
    set((s) => ({ toasts: [...s.toasts.slice(-4), { ...t, id }] }));
    return id;
  },
  remove: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));

function ToastItem({ toast }: { toast: Toast }) {
  const remove = useToasts((s) => s.remove);

  useEffect(() => {
    const t = setTimeout(() => remove(toast.id), 3500);
    return () => clearTimeout(t);
  }, [toast.id, remove]);

  const config =
    toast.kind === 'error'
      ? { icon: WifiOff, bg: '#fff5f5', border: '#fecaca', text: '#dc2626', iconColor: '#dc2626' }
      : toast.kind === 'success'
      ? { icon: CheckCircle2, bg: '#f0fdf4', border: '#bbf7d0', text: '#15803d', iconColor: '#22c55e' }
      : { icon: Info, bg: '#eff6ff', border: '#bfdbfe', text: '#1d4ed8', iconColor: '#3b82f6' };

  const { icon: Icon, bg, border, text, iconColor } = config;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, x: 60, scale: 0.9 }}
      animate={{ opacity: 1, x: 0, scale: 1 }}
      exit={{ opacity: 0, x: 60, scale: 0.9 }}
      transition={{ type: 'spring', stiffness: 300, damping: 28 }}
      className="flex items-start gap-2.5 rounded-lg px-3.5 py-2.5 shadow-md max-w-xs"
      style={{ background: bg, border: `1px solid ${border}` }}
    >
      <Icon size={14} className="mt-0.5 shrink-0" style={{ color: iconColor }} />
      <p className="text-xs leading-snug flex-1" style={{ color: text }}>{toast.message}</p>
      <button
        onClick={() => remove(toast.id)}
        className="shrink-0 opacity-50 hover:opacity-100 transition"
        style={{ color: text }}
      >
        <X size={12} />
      </button>
    </motion.div>
  );
}

export function Toasts() {
  const toasts = useToasts((s) => s.toasts);
  return (
    <div className="fixed top-4 right-4 z-50 flex flex-col gap-2 items-end pointer-events-none">
      <AnimatePresence mode="popLayout">
        {toasts.map((t) => (
          <div key={t.id} className="pointer-events-auto">
            <ToastItem toast={t} />
          </div>
        ))}
      </AnimatePresence>
    </div>
  );
}

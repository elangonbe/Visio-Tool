import { useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Download, FileCode2, FileJson, Image, ChevronDown, FileText } from 'lucide-react';
import { useTopology } from '../store/topologyStore';
import { useToasts } from './Toasts';

const API = '';

export function ExportMenu() {
  const [open, setOpen] = useState(false);
  const devices = useTopology((s) => s.devices);
  const links = useTopology((s) => s.links);
  const addToast = useToasts((s) => s.add);
  const menuRef = useRef<HTMLDivElement>(null);

  const disabled = devices.size === 0;

  const payload = () => ({
    devices: Array.from(devices.values()),
    links: Array.from(links.values()),
    name: 'topology',
  });

  const download = (blob: Blob, filename: string) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const exportVsdx = async () => {
    setOpen(false);
    try {
      const res = await fetch(`${API}/api/export/vsdx`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload()),
      });
      if (!res.ok) throw new Error(await res.text());
      download(await res.blob(), 'topology.vsdx');
      addToast({ kind: 'success', message: 'Visio file exported successfully' });
    } catch (e) {
      addToast({ kind: 'error', message: `Visio export failed: ${(e as Error).message}` });
    }
  };

  const exportDrawio = async () => {
    setOpen(false);
    try {
      const res = await fetch(`${API}/api/export/drawio`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload()),
      });
      if (!res.ok) throw new Error(await res.text());
      download(await res.blob(), 'topology.drawio');
      addToast({ kind: 'success', message: 'draw.io file exported' });
    } catch (e) {
      addToast({ kind: 'error', message: `draw.io export failed: ${(e as Error).message}` });
    }
  };

  const exportJson = async () => {
    setOpen(false);
    try {
      const res = await fetch(`${API}/api/export/json`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload()),
      });
      if (!res.ok) throw new Error(await res.text());
      download(await res.blob(), 'topology.json');
      addToast({ kind: 'success', message: 'JSON topology exported' });
    } catch (e) {
      addToast({ kind: 'error', message: `JSON export failed: ${(e as Error).message}` });
    }
  };

  const exportPng = async () => {
    setOpen(false);
    try {
      const { toPng } = await import('html-to-image');
      const canvas = document.querySelector('.react-flow') as HTMLElement;
      if (!canvas) throw new Error('Canvas not found');
      const dataUrl = await toPng(canvas, { backgroundColor: '#ffffff' });
      const a = document.createElement('a');
      a.href = dataUrl;
      a.download = 'topology.png';
      a.click();
      addToast({ kind: 'success', message: 'PNG exported' });
    } catch (e) {
      addToast({ kind: 'error', message: `PNG export failed: ${(e as Error).message}` });
    }
  };

  const exportPdf = async () => {
    setOpen(false);
    try {
      const { toPng } = await import('html-to-image');
      const { jsPDF } = await import('jspdf');
      const canvas = document.querySelector('.react-flow') as HTMLElement;
      if (!canvas) throw new Error('Canvas not found');

      const dataUrl = await toPng(canvas, { backgroundColor: '#ffffff', pixelRatio: 2 });

      // Get canvas dimensions to determine page orientation
      const imgW = canvas.offsetWidth;
      const imgH = canvas.offsetHeight;
      const orientation = imgW > imgH ? 'landscape' : 'portrait';

      const pdf = new jsPDF({ orientation, unit: 'pt', format: 'a4' });
      const pageW = pdf.internal.pageSize.getWidth();
      const pageH = pdf.internal.pageSize.getHeight();

      // Scale image to fit within the page with margins
      const margin = 24;
      const maxW = pageW - margin * 2;
      const maxH = pageH - margin * 2;
      const ratio = Math.min(maxW / imgW, maxH / imgH);
      const drawW = imgW * ratio;
      const drawH = imgH * ratio;
      const x = (pageW - drawW) / 2;
      const y = margin;

      // Title header
      pdf.setFontSize(13);
      pdf.setTextColor(15, 23, 42);
      pdf.text(`Network Topology — ${devices.size} devices · ${links.size} links`, margin, 16);
      pdf.setFontSize(8);
      pdf.setTextColor(100, 116, 139);
      pdf.text(`Exported ${new Date().toLocaleString()}`, margin, 28);

      pdf.addImage(dataUrl, 'PNG', x, y + 20, drawW, drawH - 20);
      pdf.save('topology.pdf');
      addToast({ kind: 'success', message: 'PDF exported' });
    } catch (e) {
      addToast({ kind: 'error', message: `PDF export failed: ${(e as Error).message}` });
    }
  };

  return (
    <div className="relative" ref={menuRef}>
      <button
        onClick={() => setOpen((o) => !o)}
        disabled={disabled}
        className="flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-slate-200 text-xs font-medium text-slate-600 bg-white hover:bg-slate-50 transition shadow-sm disabled:opacity-40 disabled:cursor-not-allowed"
      >
        <Download size={12} />
        Export
        <ChevronDown size={12} className={`transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>

      <AnimatePresence>
        {open && (
          <>
            <div className="fixed inset-0 z-30" onClick={() => setOpen(false)} />
            <motion.div
              initial={{ opacity: 0, y: -8, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -8, scale: 0.96 }}
              transition={{ type: 'spring', stiffness: 400, damping: 30 }}
              className="absolute right-0 top-full mt-1.5 w-44 rounded-lg border border-slate-200 shadow-lg z-40 overflow-hidden bg-white"
            >
              <MenuItem icon={<Download size={13} />} label="Visio (.vsdx)" onClick={exportVsdx} />
              <MenuItem icon={<FileCode2 size={13} />} label="draw.io XML" onClick={exportDrawio} />
              <MenuItem icon={<FileJson size={13} />} label="JSON" onClick={exportJson} />
              <MenuItem icon={<Image size={13} />} label="PNG" onClick={exportPng} />
              <MenuItem icon={<FileText size={13} />} label="PDF" onClick={exportPdf} />
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}

function MenuItem({
  icon,
  label,
  onClick,
}: {
  icon: React.ReactNode;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className="w-full flex items-center gap-2.5 px-3.5 py-2.5 text-xs text-slate-600 hover:bg-slate-50 hover:text-slate-900 transition text-left border-b border-slate-100 last:border-b-0"
    >
      <span className="text-slate-400">{icon}</span>
      {label}
    </button>
  );
}

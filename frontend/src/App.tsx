import { useState } from 'react';
import { Network, MapPin } from 'lucide-react';
import { InputPanel } from './components/InputPanel/InputPanel';
import { TopologyCanvas } from './components/Canvas/TopologyCanvas';
import { DeviceDrawer } from './components/Drawers/DeviceDrawer';
import { EdgeDrawer } from './components/Drawers/EdgeDrawer';
import { DeviceLocator } from './components/Locator/DeviceLocator';
import { TopProgress } from './components/TopProgress';
import { IssuesPanel } from './components/IssuesPanel';
import { ExportMenu } from './components/ExportMenu';
import { Toasts } from './components/Toasts';
import { useTopology } from './store/topologyStore';

type LeftTab = 'discover' | 'locate';

export default function App() {
  const [leftTab, setLeftTab] = useState<LeftTab>('discover');
  const status = useTopology((s) => s.status);
  const devices = useTopology((s) => s.devices);
  const links = useTopology((s) => s.links);

  return (
    <div className="flex h-screen w-screen overflow-hidden" style={{ background: '#f0f4f8' }}>
      {/* Left panel */}
      <aside className="w-[320px] shrink-0 border-r border-slate-200 bg-white z-10 shadow-sm flex flex-col">
        {/* Tab bar */}
        <div className="flex border-b border-slate-100 shrink-0">
          <button
            onClick={() => setLeftTab('discover')}
            className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 text-xs font-semibold transition border-b-2 ${
              leftTab === 'discover'
                ? 'border-blue-500 text-blue-600 bg-blue-50/50'
                : 'border-transparent text-slate-400 hover:text-slate-600 hover:bg-slate-50'
            }`}
          >
            <Network size={13} />
            Discover
          </button>
          <button
            onClick={() => setLeftTab('locate')}
            className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 text-xs font-semibold transition border-b-2 ${
              leftTab === 'locate'
                ? 'border-violet-500 text-violet-600 bg-violet-50/50'
                : 'border-transparent text-slate-400 hover:text-slate-600 hover:bg-slate-50'
            }`}
          >
            <MapPin size={13} />
            Locate
          </button>
        </div>

        {/* Panel content */}
        <div className="flex-1 min-h-0 overflow-hidden">
          {leftTab === 'discover' ? <InputPanel /> : <DeviceLocator />}
        </div>
      </aside>

      {/* Right canvas */}
      <main className="flex-1 relative">
        <TopProgress />

        {/* Top bar */}
        <div className="absolute top-0 left-0 right-0 z-20 px-5 py-2.5 flex items-center justify-between border-b border-slate-200 bg-white shadow-sm">
          <div className="flex items-center gap-3">
            <div className="text-xs text-slate-500">
              <span className="font-semibold text-slate-800">{devices.size}</span> devices ·{' '}
              <span className="font-semibold text-slate-800">{links.size}</span> links
            </div>
            {status === 'complete' && (
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                Discovery complete
              </span>
            )}
            {status === 'discovering' && (
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200 animate-pulse">
                Live
              </span>
            )}
          </div>
          <ExportMenu />
        </div>

        <div className="absolute inset-0 pt-[45px]">
          <TopologyCanvas />
        </div>

        <DeviceDrawer />
        <EdgeDrawer />
        <IssuesPanel />
      </main>

      <Toasts />
    </div>
  );
}

# NetTopo · Network Topology Auto-Discovery & Visio Generator

A web-based tool that takes one or more network device IPs, logs in via SSH/Telnet, walks CDP/LLDP neighbors to auto-discover the topology, and renders an animated, interactive diagram — with one-click export to Microsoft Visio (`.vsdx`).

Built for L2/L3 network engineers working on Cisco IOS/IOS-XE/NX-OS, Aruba, and Cisco 9800 WLCs.

---

## What's in this repo

This is a **starter scaffold** + a comprehensive **build prompt** designed to be handed to Claude Code, Google Antigravity, or another AI coding agent to extend into a finished product.

- `PROMPT_FOR_AI_TOOL.md` — the full spec. **Paste this into Claude Code / Antigravity** and ask it to implement the parts that aren't built yet. Everything below is the running starter.
- `backend/` — FastAPI + Netmiko + WebSocket. Includes a working **mock discovery engine** (8-device topology) so the UI runs end-to-end without real gear.
- `frontend/` — React 18 + TypeScript + React Flow + Framer Motion. Polished glassmorphism UI, animated node entry, dual interface labels on every edge, auto-layout via Dagre.
- `backend/tests/` — passing unit tests for the dedup engine.

## Quickstart (mock mode — no real network needed)

```bash
# from the repo root
export MOCK_DISCOVERY=1
docker compose up --build
```

Then open **http://localhost:5173**, type any IP into the seed box, click **Start Discovery**, and watch the topology animate in.

## Quickstart (real discovery)

```bash
unset MOCK_DISCOVERY
docker compose up --build
```

In the UI, enter real seed IPs, your SSH credentials, optional enable secret, and pick depth. The backend will SSH to each device, run `show cdp neighbors detail` + `show lldp neighbors detail` + `show version` + `show interfaces status`, parse with ntc-templates, deduplicate, and stream the results live over WebSocket.

## Architecture

```
┌─────────────────────┐  WS /ws/discovery/{job_id}   ┌────────────────────────┐
│ React + React Flow  │ ◄───────────────────────────►│ FastAPI                │
│                     │                              │  ├─ Discovery engine   │
│  - Input panel      │   POST /api/discovery        │  │   (Netmiko + async  │
│  - Animated canvas  │ ───────────────────────────► │  │    BFS + dedup)     │
│  - Drawers          │                              │  ├─ Mock engine        │
│  - Issues panel     │   POST /api/export/vsdx      │  ├─ Visio exporter     │
│                     │ ───────────────────────────► │  └─ SQLite (saved      │
│                     │                              │      topologies)       │
└─────────────────────┘                              └─────────┬──────────────┘
                                                               │ SSH/Telnet
                                                               ▼
                                                  ┌────────────────────────┐
                                                  │  Cisco / Aruba devices │
                                                  └────────────────────────┘
```

## What's working in the starter

- ✅ FastAPI with REST + WebSocket endpoints
- ✅ Pydantic v2 data models for Device / Interface / Link / Topology
- ✅ Interface-name normalization (long ⇄ short)
- ✅ Direction-agnostic link deduplication (sorted-tuple hash)
- ✅ Device dedup by serial → hostname → IP
- ✅ Self-loop rejection
- ✅ Mock discovery engine emitting realistic 8-device 11-link topology
- ✅ Real Netmiko discovery skeleton with SSH→Telnet fallback and BFS walker
- ✅ React Flow canvas with custom animated nodes & dual-label edges
- ✅ Dagre auto-layout (vertical/horizontal toggle)
- ✅ Framer Motion entry animations + radar-ping on seed devices
- ✅ Glassmorphism input panel with credentials, depth slider, protocol picker
- ✅ Live progress counters, issues panel, device drawer
- ✅ Mini-map, zoom controls
- ✅ Unit tests for dedup logic (8/8 passing)

## What still needs building

(Open `PROMPT_FOR_AI_TOOL.md` and hand it to an AI coding agent.)

- ⏳ Visio (.vsdx) export — endpoint stub returns 501
- ⏳ PNG / draw.io exports
- ⏳ Edge drawer (interface-to-interface details)
- ⏳ Saved-topology persistence (SQLite)
- ⏳ Encrypted credential vault (Fernet)
- ⏳ ntc-templates parsing extensions for NX-OS / Aruba
- ⏳ Endpoint capability-based filtering (hide phones / APs toggle)
- ⏳ More fixture-based tests for the parser layer

## Project structure

```
network-topology-tool/
├── PROMPT_FOR_AI_TOOL.md       # Full build spec — feed to Claude Code/Antigravity
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── models/__init__.py
│   │   └── discovery/
│   │       ├── engine.py            # real Netmiko-based engine
│   │       ├── mock_engine.py       # 8-device demo topology
│   │       ├── dedup.py             # device & link deduplication
│   │       └── interface_norm.py    # Gi1/0/1 ⇄ GigabitEthernet1/0/1
│   ├── tests/test_dedup.py
│   ├── pyproject.toml
│   └── Dockerfile
└── frontend/
    └── src/
        ├── App.tsx
        ├── components/
        │   ├── InputPanel/InputPanel.tsx
        │   ├── Canvas/{TopologyCanvas,DeviceNode,InterfaceEdge}.tsx
        │   ├── Drawers/DeviceDrawer.tsx
        │   ├── IssuesPanel.tsx
        │   └── TopProgress.tsx
        ├── hooks/{useDiscoveryWebSocket,useLayout}.ts
        ├── store/topologyStore.ts
        └── lib/{types,icons}.tsx
```

## How to extend

Open **`PROMPT_FOR_AI_TOOL.md`** and copy it into your AI coding tool of choice. The prompt is structured to:

1. Describe the full target architecture
2. Pin the exact tech stack
3. List functional requirements per section
4. Lay out the API contract
5. Define data models
6. Call out critical implementation gotchas (interface normalization, self-loops, phantom neighbors, backpressure)
7. Give acceptance criteria
8. Specify build order

Run tests with:

```bash
cd backend
pip install -e ".[dev]"
pytest tests/ -v
```

## Security notes

- Credentials are accepted only over the local API and held in memory for the duration of the discovery job. They are **not** persisted to disk by default.
- For production deployment behind HTTPS, set up a reverse proxy (Caddy or nginx) in front of port 8000 and 5173.
- Never run this tool against networks you don't own or aren't authorized to audit.

## License

MIT — do whatever you want, just don't hold the authors liable.

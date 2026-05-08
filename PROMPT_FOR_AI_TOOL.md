# Network Topology Auto-Discovery & Visio Diagram Generator — Build Prompt

## Project Brief

Build a **production-grade web application** that auto-discovers network topology from one or more seed device IPs (Cisco/multi-vendor switches and routers), walks the topology via CDP/LLDP neighbors over SSH/Telnet, deduplicates devices, and renders an animated, interactive network diagram in a side panel — with the ability to export the result as a real Microsoft Visio (.vsdx) file.

I am a Network Support Engineer working on Cisco IOS/IOS-XE/NX-OS, Aruba, and Cisco 9800 WLCs. The tool must be reliable enough for enterprise use (Kellanova-scale: hundreds of devices across regions).

---

## Tech Stack (use exactly this)

**Backend:**
- Python 3.11
- FastAPI + Uvicorn (async)
- Netmiko (SSH/Telnet to network devices)
- NAPALM (optional fallback for normalized parsing)
- TextFSM / ntc-templates (parse `show cdp neighbors detail`, `show lldp neighbors detail`, `show version`, `show interfaces status`)
- `vsdx` Python library (for .vsdx export) — or `python-pptx`-style XML generation against a Visio template
- Redis (job queue for long discovery runs) — optional but preferred
- WebSockets (live progress streaming to UI)
- Pydantic v2 for models
- structlog for structured logging
- Encrypted credential storage (cryptography.fernet) — never plaintext

**Frontend:**
- React 18 + TypeScript + Vite
- TailwindCSS + shadcn/ui components
- **React Flow** (`@xyflow/react`) for the interactive topology canvas — this is non-negotiable, it's the best library for this use case
- Framer Motion for entry animations, node pop-in, edge draw animations
- Dagre or ELK.js for automatic hierarchical layout
- Zustand for state management
- Axios + native WebSocket for backend comms
- Lucide icons

**Packaging:**
- Docker Compose: `frontend`, `backend`, `redis` services
- `.env.example` with all config knobs
- README with quickstart

---

## Functional Requirements

### 1. Input

Single text area on the left panel accepting:
- One IP per line, OR
- Comma-separated, OR
- CIDR (e.g., `10.1.1.0/24` — discover by sweeping then probing)
- Hostname is also acceptable

A credentials section (collapsible) with:
- Username, password, enable secret
- Protocol selector: SSH / Telnet / Auto-detect (try SSH first, fall back to Telnet)
- SSH port (default 22), Telnet port (default 23)
- Device-type override dropdown (cisco_ios, cisco_xe, cisco_nxos, cisco_wlc, aruba_os, auto-detect)
- "Save credentials for this session only" toggle (memory-only, never written to disk by default)

A **discovery depth** slider: 1 (only seed devices) to 5 (walk neighbors-of-neighbors up to 5 hops). Default: 2.

A "Start Discovery" button with a satisfying ripple/pulse animation.

### 2. Discovery Engine (Backend)

When discovery starts:

1. Parse the input into a deduplicated set of seed IPs.
2. For each seed IP, spin up an async worker (use `asyncio.gather` with a semaphore — limit concurrency to 10 by default, configurable).
3. For each device:
   - Connect via Netmiko (SSH preferred, Telnet fallback).
   - Run a probe command (`show version`) to detect platform if auto-detect is on.
   - Collect:
     - Hostname (`show running-config | include hostname` or `show version`)
     - Model, serial, IOS version
     - Management IP (the one we connected on)
     - All interfaces with status, description, VLAN, IP if any (`show interfaces status`, `show ip interface brief`)
     - **CDP neighbors** (`show cdp neighbors detail`) — parse via ntc-templates
     - **LLDP neighbors** (`show lldp neighbors detail`) — parse via ntc-templates
   - For each neighbor discovered, if its management IP is reachable and not already visited, queue it for discovery (up to the depth limit).
4. **Deduplication rules** (critical):
   - A device is uniquely identified by: chassis serial number → fallback to hostname → fallback to management IP.
   - If the same neighbor is reported by multiple devices (e.g., a core switch seen by 12 access switches), it is added **once** as a node, but **every link** is added as a separate edge (with both endpoints' interface names labeled).
   - Edges are also deduplicated: an edge `(A:Gi1/0/1) <-> (B:Gi2/0/24)` reported from both A and B should result in **one** edge, not two.
5. Stream progress over WebSocket: `{"type": "device_discovered", "data": {...}}`, `{"type": "neighbor_link", "data": {...}}`, `{"type": "error", "data": {...}}`, `{"type": "complete"}`.
6. Handle failures gracefully: timeouts, auth failures, unreachable hosts — log them, surface them in a "Discovery Issues" panel in the UI, but don't abort the whole run.

### 3. Visualization (Frontend)

The right side of the screen (≥70% width) is the **live canvas**:

- As each device is discovered (via WebSocket), the node **animates in** with a spring-physics pop, then settles.
- New edges **draw in** from source to destination with an animated stroke-dashoffset effect (~400ms).
- The layout reflows automatically using Dagre (top-down hierarchical) or ELK.js (`mrtree`/`layered`). User can toggle layout: **Hierarchical / Force-directed / Circular**.
- Node icons must reflect device type: router, L3 switch, L2 switch, WLC, AP, firewall, unknown. Use distinct, professional SVG icons (Cisco-style silhouettes are fine — generate them, do not embed copyrighted Cisco artwork).
- **Edge labels** show the interface name on each end: `Gi1/0/24 ←→ Gi2/0/1`. Use small label badges anchored near each endpoint (React Flow's `EdgeLabelRenderer` supports this).
- Hover on a node → tooltip with hostname, model, IOS version, mgmt IP, uptime, neighbor count.
- Click on a node → side drawer slides in showing full interface table, neighbors, raw `show version` output.
- Click on an edge → drawer shows both interfaces' status, speed, duplex, descriptions, VLANs.
- Mini-map in the bottom-right corner.
- Zoom/pan controls, fit-to-screen button, fullscreen button.
- Search box: filter/highlight nodes by hostname, IP, or model.

### 4. Animations & Polish (this is important — make it feel premium)

- Background: subtle animated grid (slowly drifting dots or grid lines, very low opacity) — use CSS or a Framer Motion loop.
- "Discovering…" state: pulsing radar ping over the seed device(s).
- Node entry: scale `0 → 1.1 → 1` with spring physics, ~300ms.
- Edge draw: animated `stroke-dashoffset` from full length to 0, ~400ms.
- Color theme: dark mode default. Slate-900 background, electric blue (#3b82f6) primary, emerald (#10b981) for "up" indicators, amber (#f59e0b) for warnings, rose (#f43f5e) for errors. Glassmorphism on side panels (`backdrop-blur-xl bg-white/5 border border-white/10`).
- Top bar: thin gradient line (blue → cyan → emerald) that animates left-to-right as a progress indicator while discovery is running.
- Toast notifications (top-right) for every device successfully added, with auto-dismiss after 3s.
- All transitions use easing curves (`cubic-bezier(0.16, 1, 0.3, 1)`), not linear.

### 5. Visio Export

A **"Export to Visio"** button in the top-right.

- Backend endpoint `POST /api/export/vsdx` takes the current topology JSON.
- Generate a real `.vsdx` file using the `vsdx` Python library.
- Each node → a Visio shape on Page-1, positioned according to the current layout coordinates.
- Each edge → a Visio dynamic connector with text labels for both interface names.
- Use a Cisco-style stencil if a `.vssx` template path is configured; otherwise, ship a basic stencil with rectangles + icon labels.
- Stream the file back as a download.

Also support:
- Export to PNG (use `html-to-image` on the canvas).
- Export to JSON (raw topology data, for re-import).
- Export to draw.io XML (bonus).

### 6. Re-import / Persistence

- "Save Topology" → POST /api/topologies, returns a UUID + shareable link.
- "Load Topology" → dropdown of saved topologies.
- Persist to local SQLite by default (no external DB needed for v1).

---

## Project Structure

```
network-topology-tool/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, CORS, WS routes
│   │   ├── config.py               # Pydantic Settings
│   │   ├── models/
│   │   │   ├── device.py           # Device, Interface, Neighbor models
│   │   │   ├── topology.py         # Topology, Node, Edge
│   │   │   └── job.py
│   │   ├── discovery/
│   │   │   ├── engine.py           # Orchestrator, semaphore, dedup
│   │   │   ├── connector.py        # Netmiko wrapper, SSH→Telnet fallback
│   │   │   ├── parsers.py          # ntc-templates wrappers
│   │   │   ├── walker.py           # BFS neighbor walk with depth limit
│   │   │   └── dedup.py            # serial → hostname → IP dedup
│   │   ├── export/
│   │   │   ├── vsdx_export.py      # Visio generator
│   │   │   ├── png_export.py
│   │   │   └── drawio_export.py
│   │   ├── ws/
│   │   │   └── manager.py          # WebSocket connection manager
│   │   ├── api/
│   │   │   ├── discovery.py        # POST /api/discovery, WS /ws/discovery/{job_id}
│   │   │   ├── topologies.py
│   │   │   └── export.py
│   │   ├── storage/
│   │   │   └── sqlite.py
│   │   └── security/
│   │       └── creds.py            # Fernet-encrypted in-memory cred store
│   ├── tests/
│   │   ├── test_dedup.py
│   │   ├── test_parsers.py         # use canned `show cdp neighbors` fixtures
│   │   └── test_discovery.py       # mock Netmiko
│   ├── pyproject.toml
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/
│   │   │   ├── InputPanel/
│   │   │   │   ├── IpInput.tsx
│   │   │   │   ├── CredentialsForm.tsx
│   │   │   │   ├── DepthSlider.tsx
│   │   │   │   └── DiscoverButton.tsx
│   │   │   ├── Canvas/
│   │   │   │   ├── TopologyCanvas.tsx
│   │   │   │   ├── DeviceNode.tsx        # custom React Flow node
│   │   │   │   ├── InterfaceEdge.tsx     # custom edge with dual labels
│   │   │   │   ├── MiniMap.tsx
│   │   │   │   └── LayoutControls.tsx
│   │   │   ├── Drawers/
│   │   │   │   ├── DeviceDrawer.tsx
│   │   │   │   └── EdgeDrawer.tsx
│   │   │   ├── ExportMenu.tsx
│   │   │   ├── ProgressBar.tsx
│   │   │   ├── IssuesPanel.tsx
│   │   │   └── Toasts.tsx
│   │   ├── hooks/
│   │   │   ├── useDiscoveryWebSocket.ts
│   │   │   └── useLayout.ts          # Dagre/ELK auto-layout
│   │   ├── store/
│   │   │   └── topologyStore.ts      # Zustand
│   │   ├── lib/
│   │   │   ├── api.ts
│   │   │   └── icons.tsx             # SVG icon components per device type
│   │   └── styles/
│   │       └── globals.css
│   ├── tailwind.config.ts
│   ├── vite.config.ts
│   ├── package.json
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
├── README.md
└── LICENSE
```

---

## API Contract

### REST

- `POST /api/discovery` — body: `{seeds: string[], credentials: {...}, depth: int, protocol: "ssh"|"telnet"|"auto", concurrency: int}` → returns `{job_id: uuid}`
- `GET /api/discovery/{job_id}` — current state
- `POST /api/topologies` — save current → `{id}`
- `GET /api/topologies` — list
- `GET /api/topologies/{id}` — load
- `POST /api/export/vsdx` — body: topology JSON → returns `.vsdx` binary
- `POST /api/export/png` — body: topology JSON → returns PNG
- `POST /api/export/drawio` — body: topology JSON → returns drawio XML

### WebSocket

`WS /ws/discovery/{job_id}` — server pushes:
```json
{"type":"started","data":{"seeds":["10.1.1.1"]}}
{"type":"device_discovered","data":{"id":"SN123","hostname":"core-sw-01","ip":"10.1.1.1","model":"C9300-48P","interfaces":[...]}}
{"type":"neighbor_link","data":{"src":"SN123","src_intf":"Gi1/0/24","dst":"SN456","dst_intf":"Gi2/0/1"}}
{"type":"warning","data":{"ip":"10.1.1.5","reason":"auth_failed"}}
{"type":"progress","data":{"discovered":12,"queued":3,"failed":1}}
{"type":"complete","data":{"total_devices":15,"total_links":24,"duration_s":47}}
```

---

## Data Models (Pydantic)

```python
class Interface(BaseModel):
    name: str                    # "GigabitEthernet1/0/1"
    short_name: str              # "Gi1/0/1"
    status: Literal["up","down","admin-down","unknown"]
    description: Optional[str]
    vlan: Optional[str]
    speed: Optional[str]
    duplex: Optional[str]
    ip_address: Optional[str]

class Device(BaseModel):
    id: str                      # serial preferred, else hostname, else mgmt_ip
    hostname: str
    mgmt_ip: str
    model: Optional[str]
    serial: Optional[str]
    os_version: Optional[str]
    device_type: Literal["router","l3_switch","l2_switch","wlc","ap","firewall","unknown"]
    vendor: str
    interfaces: list[Interface]
    discovered_via: Literal["seed","cdp","lldp"]
    discovered_at: datetime

class Link(BaseModel):
    id: str                      # deterministic hash of sorted (src_id, src_intf, dst_id, dst_intf)
    src_device_id: str
    src_interface: str
    dst_device_id: str
    dst_interface: str
    discovery_protocol: Literal["cdp","lldp","both"]

class Topology(BaseModel):
    id: UUID
    name: str
    devices: list[Device]
    links: list[Link]
    created_at: datetime
    issues: list[DiscoveryIssue]
```

---

## Critical Implementation Notes

1. **Dedup hash for links** — sort `(src_id, src_intf)` and `(dst_id, dst_intf)` lexicographically before hashing, so a link reported as A→B and as B→A produces the same ID.

2. **Interface name normalization** — CDP reports `GigabitEthernet1/0/1`, LLDP often reports `Gi1/0/1`. Normalize both to a canonical short form before comparing/deduping. Build a small `normalize_intf()` utility.

3. **Self-loops** — a device occasionally lists itself in CDP (rare misconfig). Drop links where `src_device_id == dst_device_id`.

4. **Phantom neighbors** — IP phones, APs joined via CDP show up but should be tagged differently. Detect via the `Capabilities` field in CDP detail (`Phone`, `Trans-Bridge`, `Host` only → mark as endpoint, optionally hide via a UI toggle).

5. **Connection fallback order** — try SSH on 22 → SSH on 2222 → Telnet on 23. Cache successful method per IP for the session.

6. **Backpressure on the WebSocket** — if the frontend is slow, buffer events server-side; don't block the discovery worker.

7. **Layout** — call Dagre/ELK on the frontend after every batch of 5 new nodes, not on every single node, to avoid layout thrash. Use Framer Motion's `layout` prop to tween nodes between positions.

8. **Don't render more than ~500 nodes without virtualization** — for v1, cap discovery at 500 devices and surface a warning if the limit is hit.

9. **Security** — credentials are accepted only over HTTPS in production; the `.env.example` must include a clear note. Encrypt credentials in memory using Fernet keyed off a per-session secret. Never log credentials. Never persist them unless the user explicitly opts in.

10. **Testability** — discovery engine must accept an injectable `Connector` interface so tests can use a `MockConnector` returning canned `show` outputs. Ship at least 5 fixture files covering Cisco IOS, IOS-XE, NX-OS, Aruba, and an unreachable host.

---

## Acceptance Criteria

- [ ] Enter a single IP, click Discover → within 30s the device + its directly-connected neighbors appear on the canvas, animated in, with interface labels on every edge.
- [ ] Enter 5 IPs across a multi-tier topology → all unique devices appear exactly once, all links appear exactly once, no duplicates regardless of how many devices reported the same neighbor.
- [ ] Click "Export to Visio" → a real `.vsdx` file downloads and opens cleanly in Microsoft Visio with shapes positioned and connectors labeled.
- [ ] Auth failure on one device does not abort discovery of the others; the failure is shown in the Issues panel.
- [ ] Re-running discovery on the same input is idempotent (no duplicate nodes/edges in the canvas).
- [ ] The canvas remains smooth (60fps) up to 200 nodes.
- [ ] All credentials are wiped from memory when the browser tab closes (no persistence to disk by default).
- [ ] Unit tests pass: `pytest backend/tests` with ≥80% coverage on the discovery engine.
- [ ] `docker compose up` brings the whole stack up on a fresh machine in under 5 minutes.

---

## Deliverables

1. Full source tree per the structure above, every file written out, no `# TODO` placeholders.
2. Working `docker-compose.yml`.
3. README with: architecture diagram, quickstart, env vars, screenshot of the canvas, troubleshooting section for common Netmiko errors (`NetmikoTimeoutException`, `NetmikoAuthenticationException`).
4. At least one demo fixture mode: `MOCK_DISCOVERY=1` env var → backend serves a hardcoded 8-node topology so the UI can be demoed without real devices.
5. Postman/Insomnia collection or `requests.http` file with sample API calls.

---

## Build Order (do it in this order — don't try to do everything at once)

1. Backend: data models + mock discovery (no Netmiko yet) + WebSocket streaming. Verify with curl/wscat.
2. Frontend: input panel + React Flow canvas + WebSocket hookup + animated node/edge entry. Verify against the mock backend.
3. Backend: real Netmiko connector + ntc-templates parsing + dedup + BFS walker. Test against fixtures.
4. Frontend: drawers, search, layout toggle, mini-map, issues panel.
5. Visio export.
6. Polish: animations, glassmorphism, toasts, progress bar.
7. Docker, README, tests.

---

## Tone & Quality Bar

This is for production use in a Wipro/Kellanova-grade environment. No shortcuts on:
- Error handling (every Netmiko call wrapped, every WS event typed).
- Type safety (TypeScript strict mode, Pydantic v2 everywhere).
- Visual polish (the UI must look like a paid product, not a hackathon project).

If you have to choose between "more features" and "fewer features that work flawlessly," choose the latter.

Begin.

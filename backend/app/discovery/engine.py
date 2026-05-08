"""Real discovery engine using Netmiko + ntc-templates.

This is a working skeleton. The acceptance-criteria-grade version should
expand error handling, add Telnet fallback, retry-with-backoff, and
support more vendors. See PROMPT_FOR_AI_TOOL.md for the full spec.
"""
import asyncio
import logging
from typing import AsyncIterator, Optional

from app.discovery.dedup import TopologyDeduper, device_id, link_id
from app.discovery.interface_norm import to_short
from app.models import (
    Credentials,
    Device,
    DeviceType,
    DiscoveryIssue,
    Interface,
    Link,
)

log = logging.getLogger(__name__)

try:
    from netmiko import ConnectHandler  # type: ignore
    from netmiko.exceptions import (  # type: ignore
        NetmikoAuthenticationException,
        NetmikoTimeoutException,
    )
    NETMIKO_AVAILABLE = True
except ImportError:
    NETMIKO_AVAILABLE = False
    log.warning("netmiko not installed - real discovery disabled")


# Map CDP/LLDP capability strings to our DeviceType
_CAPABILITY_MAP = {
    "Router": DeviceType.ROUTER,
    "Switch": DeviceType.L2_SWITCH,
    "IGMP": DeviceType.L2_SWITCH,
    "Trans-Bridge": DeviceType.L2_SWITCH,
    "Source-Route-Bridge": DeviceType.L2_SWITCH,
    "Host": DeviceType.SERVER,
    "Phone": DeviceType.PHONE,
    "Two-port-Mac-Relay": DeviceType.UNKNOWN,
}


def _classify(capabilities: str, platform: str = "") -> DeviceType:
    caps = (capabilities or "").split()
    plat = (platform or "").lower()
    if "AIR-" in (platform or "") or "ap" in plat:
        return DeviceType.AP
    if "9800" in plat or "wlc" in plat:
        return DeviceType.WLC
    if "Router" in caps and "Switch" in caps:
        return DeviceType.L3_SWITCH
    if "Router" in caps:
        return DeviceType.ROUTER
    if "Switch" in caps:
        return DeviceType.L2_SWITCH
    if "Phone" in caps:
        return DeviceType.PHONE
    if caps == ["Host"]:
        return DeviceType.SERVER
    return DeviceType.UNKNOWN


def _connect(host: str, creds: Credentials, protocol: str = "auto", device_type: str = "auto"):
    """Try SSH first, fall back to Telnet. Returns a Netmiko connection or raises."""
    if not NETMIKO_AVAILABLE:
        raise RuntimeError("netmiko is not installed")

    auto_dt = "cisco_ios"  # safe default; ntc-templates handle most variations
    base = {
        "host": host,
        "username": creds.username,
        "password": creds.password,
        "secret": creds.enable_secret or "",
        "fast_cli": False,
        "conn_timeout": 15,
        "auth_timeout": 15,
    }

    attempts = []
    if protocol in ("ssh", "auto"):
        attempts.append({**base, "device_type": device_type if device_type != "auto" else auto_dt, "port": 22})
    if protocol in ("telnet", "auto"):
        telnet_dt = (device_type if device_type != "auto" else auto_dt) + "_telnet"
        attempts.append({**base, "device_type": telnet_dt, "port": 23})

    last_err = None
    for params in attempts:
        try:
            conn = ConnectHandler(**params)
            return conn
        except (NetmikoAuthenticationException, NetmikoTimeoutException, OSError) as e:
            last_err = e
            log.warning("connect failed for %s via %s: %s", host, params["device_type"], e)
            continue
    raise last_err if last_err else RuntimeError(f"could not connect to {host}")


def _parse_interfaces(conn) -> list[Interface]:
    """Parse `show interfaces status` (or `show ip interface brief` as fallback)."""
    try:
        rows = conn.send_command("show interfaces status", use_textfsm=True)
        if isinstance(rows, list):
            out = []
            for r in rows:
                name = r.get("port") or r.get("interface") or ""
                if not name:
                    continue
                out.append(
                    Interface(
                        name=name,
                        short_name=to_short(name),
                        status="up" if "connected" in (r.get("status") or "").lower() else "down",
                        description=r.get("name") or r.get("description"),
                        vlan=str(r.get("vlan") or "") or None,
                        speed=r.get("speed"),
                        duplex=r.get("duplex"),
                    )
                )
            return out
    except Exception as e:
        log.debug("show interfaces status failed: %s", e)
    return []


def _gather_device(conn, mgmt_ip: str, discovered_via: str = "seed") -> Device:
    """Collect facts about the connected device."""
    version = conn.send_command("show version", use_textfsm=True)
    hostname = conn.find_prompt().rstrip("#>").strip()
    serial: Optional[str] = None
    model: Optional[str] = None
    os_version: Optional[str] = None

    if isinstance(version, list) and version:
        v = version[0]
        serial = v.get("serial") if isinstance(v.get("serial"), str) else (v.get("serial", [None])[0] if v.get("serial") else None)
        model = v.get("hardware") if isinstance(v.get("hardware"), str) else (v.get("hardware", [None])[0] if v.get("hardware") else None)
        os_version = v.get("version")
        hostname = v.get("hostname") or hostname

    interfaces = _parse_interfaces(conn)

    return Device(
        id=device_id(serial, hostname, mgmt_ip),
        hostname=hostname,
        mgmt_ip=mgmt_ip,
        model=model,
        serial=serial,
        os_version=os_version,
        device_type=DeviceType.UNKNOWN,  # refined later from neighbor's perspective
        vendor="cisco",
        interfaces=interfaces,
        discovered_via=discovered_via,  # type: ignore
    )


def _gather_neighbors(conn) -> list[dict]:
    """Returns a list of neighbor dicts with normalized keys."""
    neighbors: list[dict] = []
    try:
        cdp = conn.send_command("show cdp neighbors detail", use_textfsm=True)
        if isinstance(cdp, list):
            for n in cdp:
                neighbors.append({
                    "protocol": "cdp",
                    "remote_hostname": (n.get("destination_host") or n.get("dest_host") or "").split(".")[0],
                    "remote_ip": n.get("management_ip") or n.get("mgmt_ip") or n.get("ip_address"),
                    "remote_platform": n.get("platform") or "",
                    "remote_capabilities": " ".join(n.get("capabilities") or []) if isinstance(n.get("capabilities"), list) else (n.get("capabilities") or ""),
                    "local_intf": n.get("local_port") or n.get("local_interface"),
                    "remote_intf": n.get("remote_port") or n.get("remote_interface"),
                })
    except Exception as e:
        log.debug("CDP failed: %s", e)

    try:
        lldp = conn.send_command("show lldp neighbors detail", use_textfsm=True)
        if isinstance(lldp, list):
            for n in lldp:
                neighbors.append({
                    "protocol": "lldp",
                    "remote_hostname": (n.get("neighbor") or n.get("system_name") or "").split(".")[0],
                    "remote_ip": n.get("management_ip") or n.get("mgmt_address"),
                    "remote_platform": n.get("system_description") or "",
                    "remote_capabilities": n.get("capabilities") or "",
                    "local_intf": n.get("local_interface"),
                    "remote_intf": n.get("neighbor_interface") or n.get("remote_port"),
                })
    except Exception as e:
        log.debug("LLDP failed: %s", e)

    return neighbors


async def run_discovery(
    seeds: list[str],
    creds: Credentials,
    depth: int = 2,
    protocol: str = "auto",
    concurrency: int = 10,
    device_type: str = "auto",
) -> AsyncIterator[dict]:
    """Real discovery generator. Yields the same event shapes as the mock."""
    if not NETMIKO_AVAILABLE:
        yield {"type": "warning", "data": {"ip": "*", "reason": "netmiko_missing", "detail": "Install netmiko to enable real discovery"}}
        yield {"type": "complete", "data": {"total_devices": 0, "total_links": 0, "duration_s": 0}}
        return

    deduper = TopologyDeduper()
    visited_ips: set[str] = set()
    sem = asyncio.Semaphore(concurrency)
    queue: asyncio.Queue = asyncio.Queue()
    for s in seeds:
        await queue.put((s, 0, "seed"))
    events: asyncio.Queue = asyncio.Queue()
    in_flight = 0
    in_flight_lock = asyncio.Lock()

    yield {"type": "started", "data": {"seeds": seeds}}

    async def visit(ip: str, hop: int, via: str) -> None:
        nonlocal in_flight
        async with sem:
            if ip in visited_ips:
                return
            visited_ips.add(ip)
            try:
                conn = await asyncio.to_thread(_connect, ip, creds, protocol, device_type)
            except Exception as e:
                await events.put({
                    "type": "warning",
                    "data": DiscoveryIssue(ip=ip, reason="connect_failed", detail=str(e)).model_dump(mode="json"),
                })
                return
            try:
                device = await asyncio.to_thread(_gather_device, conn, ip, via)
                added, is_new = deduper.add_device(device)
                if is_new:
                    await events.put({"type": "device_discovered", "data": added.model_dump(mode="json")})

                if hop < depth:
                    neighbors = await asyncio.to_thread(_gather_neighbors, conn)
                    for n in neighbors:
                        if not n.get("remote_ip"):
                            continue
                        # tentatively add neighbor as a placeholder so links can attach
                        ndev_id = device_id(None, n.get("remote_hostname") or "", n["remote_ip"])
                        link = Link(
                            id=link_id(added.id, n["local_intf"] or "", ndev_id, n["remote_intf"] or ""),
                            src_device_id=added.id,
                            src_interface=n["local_intf"] or "",
                            dst_device_id=ndev_id,
                            dst_interface=n["remote_intf"] or "",
                            discovery_protocol=n["protocol"],  # type: ignore
                        )
                        link_added, link_new = deduper.add_link(link)
                        if link_new:
                            await events.put({
                                "type": "neighbor_link",
                                "data": link_added.model_dump(mode="json"),
                            })

                        if n["remote_ip"] not in visited_ips:
                            async with in_flight_lock:
                                in_flight += 1
                            asyncio.create_task(_worker_wrapper(n["remote_ip"], hop + 1, n["protocol"]))
            finally:
                try:
                    await asyncio.to_thread(conn.disconnect)
                except Exception:
                    pass

    async def _worker_wrapper(ip: str, hop: int, via: str):
        nonlocal in_flight
        try:
            await visit(ip, hop, via)
        finally:
            async with in_flight_lock:
                in_flight -= 1

    # Kick off seed visits
    while not queue.empty():
        ip, hop, via = await queue.get()
        async with in_flight_lock:
            in_flight += 1
        asyncio.create_task(_worker_wrapper(ip, hop, via))

    # Drain events while workers run
    import time
    start = time.time()
    while True:
        try:
            ev = await asyncio.wait_for(events.get(), timeout=0.5)
            yield ev
        except asyncio.TimeoutError:
            async with in_flight_lock:
                if in_flight == 0:
                    break

    yield {
        "type": "complete",
        "data": {
            "total_devices": len(deduper.devices),
            "total_links": len(deduper.links),
            "duration_s": round(time.time() - start, 1),
        },
    }

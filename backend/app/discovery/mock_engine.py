"""Mock discovery engine.

Generates a realistic 8-device topology with a small delay between each
device + neighbor link emission, so the UI animations can be developed
and demoed without real network gear.

Activate with env var MOCK_DISCOVERY=1.
"""
import asyncio
from datetime import datetime
from typing import AsyncIterator

from app.discovery.dedup import TopologyDeduper, device_id, link_id
from app.models import Device, DeviceType, DiscoveryIssue, Interface, Link


def _iface(name: str, status: str = "up", desc: str = "", vlan: str = "") -> Interface:
    from app.discovery.interface_norm import to_short
    return Interface(
        name=name,
        short_name=to_short(name),
        status=status,  # type: ignore
        description=desc or None,
        vlan=vlan or None,
        speed="1000",
        duplex="full",
    )


def _build_mock_topology() -> tuple[list[Device], list[tuple[str, str, str, str]]]:
    """Return (devices, raw_links) where raw_links is (src_hostname, src_intf, dst_hostname, dst_intf)."""

    devices = [
        Device(
            id=device_id("FOC2401X1A1", "core-rtr-01", "10.1.0.1"),
            hostname="core-rtr-01",
            mgmt_ip="10.1.0.1",
            model="ASR1001-X",
            serial="FOC2401X1A1",
            os_version="IOS-XE 17.9.4",
            device_type=DeviceType.ROUTER,
            vendor="cisco",
            interfaces=[
                _iface("GigabitEthernet0/0/0", desc="WAN uplink"),
                _iface("GigabitEthernet0/0/1", desc="To core-sw-01"),
                _iface("GigabitEthernet0/0/2", desc="To core-sw-02"),
            ],
            discovered_via="seed",
        ),
        Device(
            id=device_id("FCW2345A1B1", "core-sw-01", "10.1.0.2"),
            hostname="core-sw-01",
            mgmt_ip="10.1.0.2",
            model="C9500-48Y4C",
            serial="FCW2345A1B1",
            os_version="IOS-XE 17.9.4",
            device_type=DeviceType.L3_SWITCH,
            vendor="cisco",
            interfaces=[
                _iface("TenGigabitEthernet1/0/1", desc="To core-rtr-01"),
                _iface("TenGigabitEthernet1/0/2", desc="To core-sw-02 MLAG"),
                _iface("TenGigabitEthernet1/0/3", desc="To dist-sw-01"),
                _iface("TenGigabitEthernet1/0/4", desc="To dist-sw-02"),
            ],
            discovered_via="cdp",
        ),
        Device(
            id=device_id("FCW2345A1B2", "core-sw-02", "10.1.0.3"),
            hostname="core-sw-02",
            mgmt_ip="10.1.0.3",
            model="C9500-48Y4C",
            serial="FCW2345A1B2",
            os_version="IOS-XE 17.9.4",
            device_type=DeviceType.L3_SWITCH,
            vendor="cisco",
            interfaces=[
                _iface("TenGigabitEthernet1/0/1", desc="To core-rtr-01"),
                _iface("TenGigabitEthernet1/0/2", desc="To core-sw-01 MLAG"),
                _iface("TenGigabitEthernet1/0/3", desc="To dist-sw-01"),
                _iface("TenGigabitEthernet1/0/4", desc="To dist-sw-02"),
            ],
            discovered_via="cdp",
        ),
        Device(
            id=device_id("FCW2400A2C1", "dist-sw-01", "10.1.10.1"),
            hostname="dist-sw-01",
            mgmt_ip="10.1.10.1",
            model="C9300-48P",
            serial="FCW2400A2C1",
            os_version="IOS-XE 17.9.4",
            device_type=DeviceType.L3_SWITCH,
            vendor="cisco",
            interfaces=[
                _iface("GigabitEthernet1/0/1", desc="To access-sw-01"),
                _iface("GigabitEthernet1/0/2", desc="To access-sw-02"),
                _iface("TenGigabitEthernet1/1/1", desc="To core-sw-01"),
                _iface("TenGigabitEthernet1/1/2", desc="To core-sw-02"),
            ],
            discovered_via="cdp",
        ),
        Device(
            id=device_id("FCW2400A2C2", "dist-sw-02", "10.1.10.2"),
            hostname="dist-sw-02",
            mgmt_ip="10.1.10.2",
            model="C9300-48P",
            serial="FCW2400A2C2",
            os_version="IOS-XE 17.9.4",
            device_type=DeviceType.L3_SWITCH,
            vendor="cisco",
            interfaces=[
                _iface("GigabitEthernet1/0/1", desc="To access-sw-03"),
                _iface("GigabitEthernet1/0/2", desc="To wlc-01"),
                _iface("TenGigabitEthernet1/1/1", desc="To core-sw-01"),
                _iface("TenGigabitEthernet1/1/2", desc="To core-sw-02"),
            ],
            discovered_via="cdp",
        ),
        Device(
            id=device_id("FCW2410A3D1", "access-sw-01", "10.1.20.1"),
            hostname="access-sw-01",
            mgmt_ip="10.1.20.1",
            model="C9200-48P",
            serial="FCW2410A3D1",
            os_version="IOS-XE 17.9.4",
            device_type=DeviceType.L2_SWITCH,
            vendor="cisco",
            interfaces=[
                _iface("GigabitEthernet1/0/1", desc="Uplink to dist-sw-01"),
                _iface("GigabitEthernet1/0/24", desc="User port", vlan="20"),
            ],
            discovered_via="cdp",
        ),
        Device(
            id=device_id("FCW2410A3D2", "access-sw-02", "10.1.20.2"),
            hostname="access-sw-02",
            mgmt_ip="10.1.20.2",
            model="C9200-48P",
            serial="FCW2410A3D2",
            os_version="IOS-XE 17.9.4",
            device_type=DeviceType.L2_SWITCH,
            vendor="cisco",
            interfaces=[
                _iface("GigabitEthernet1/0/1", desc="Uplink to dist-sw-01"),
            ],
            discovered_via="cdp",
        ),
        Device(
            id=device_id("FCW2410A3D3", "access-sw-03", "10.1.20.3"),
            hostname="access-sw-03",
            mgmt_ip="10.1.20.3",
            model="C9200-48P",
            serial="FCW2410A3D3",
            os_version="IOS-XE 17.9.4",
            device_type=DeviceType.L2_SWITCH,
            vendor="cisco",
            interfaces=[
                _iface("GigabitEthernet1/0/1", desc="Uplink to dist-sw-02"),
            ],
            discovered_via="cdp",
        ),
        Device(
            id=device_id("FCW2422A4E1", "wlc-01", "10.1.30.1"),
            hostname="wlc-01",
            mgmt_ip="10.1.30.1",
            model="C9800-CL",
            serial="FCW2422A4E1",
            os_version="IOS-XE 17.12.3",
            device_type=DeviceType.WLC,
            vendor="cisco",
            interfaces=[
                _iface("GigabitEthernet1", desc="Mgmt to dist-sw-02"),
            ],
            discovered_via="cdp",
        ),
    ]

    # (src_host, src_intf, dst_host, dst_intf)
    raw_links = [
        ("core-rtr-01", "Gi0/0/1", "core-sw-01", "Te1/0/1"),
        ("core-rtr-01", "Gi0/0/2", "core-sw-02", "Te1/0/1"),
        ("core-sw-01", "Te1/0/2", "core-sw-02", "Te1/0/2"),
        ("core-sw-01", "Te1/0/3", "dist-sw-01", "Te1/1/1"),
        ("core-sw-01", "Te1/0/4", "dist-sw-02", "Te1/1/1"),
        ("core-sw-02", "Te1/0/3", "dist-sw-01", "Te1/1/2"),
        ("core-sw-02", "Te1/0/4", "dist-sw-02", "Te1/1/2"),
        ("dist-sw-01", "Gi1/0/1", "access-sw-01", "Gi1/0/1"),
        ("dist-sw-01", "Gi1/0/2", "access-sw-02", "Gi1/0/1"),
        ("dist-sw-02", "Gi1/0/1", "access-sw-03", "Gi1/0/1"),
        ("dist-sw-02", "Gi1/0/2", "wlc-01", "Gi1"),
    ]

    return devices, raw_links


async def run_mock_discovery(seeds: list[str]) -> AsyncIterator[dict]:
    """Yields the same WS event shapes the real engine produces."""
    deduper = TopologyDeduper()
    devices, raw_links = _build_mock_topology()
    by_hostname = {d.hostname: d for d in devices}

    yield {"type": "started", "data": {"seeds": seeds, "mock": True}}
    await asyncio.sleep(0.3)

    # Emit devices one by one
    for device in devices:
        added, is_new = deduper.add_device(device)
        if is_new:
            yield {"type": "device_discovered", "data": added.model_dump(mode="json")}
        await asyncio.sleep(0.45)

        yield {
            "type": "progress",
            "data": {
                "discovered": len(deduper.devices),
                "queued": max(0, len(devices) - len(deduper.devices)),
                "failed": 0,
            },
        }

    await asyncio.sleep(0.3)

    # Emit links
    for src_host, src_intf, dst_host, dst_intf in raw_links:
        src = by_hostname[src_host]
        dst = by_hostname[dst_host]
        lid = link_id(src.id, src_intf, dst.id, dst_intf)
        link = Link(
            id=lid,
            src_device_id=src.id,
            src_interface=src_intf,
            dst_device_id=dst.id,
            dst_interface=dst_intf,
            discovery_protocol="cdp",
        )
        added, is_new = deduper.add_link(link)
        if is_new:
            yield {
                "type": "neighbor_link",
                "data": {
                    **added.model_dump(mode="json"),
                    "src_hostname": src.hostname,
                    "dst_hostname": dst.hostname,
                },
            }
        await asyncio.sleep(0.25)

    # Add a fake warning to demonstrate the issues panel
    issue = DiscoveryIssue(
        ip="10.1.99.99",
        reason="auth_failed",
        detail="Authentication failed for user 'admin' (mock)",
    )
    yield {"type": "warning", "data": issue.model_dump(mode="json")}

    yield {
        "type": "complete",
        "data": {
            "total_devices": len(deduper.devices),
            "total_links": len(deduper.links),
            "duration_s": round(len(devices) * 0.45 + len(raw_links) * 0.25, 1),
            "completed_at": datetime.utcnow().isoformat(),
        },
    }

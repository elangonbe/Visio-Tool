"""Deduplication for devices and links.

Devices are uniquely identified by:
    1. chassis serial number (most reliable)
    2. hostname (fallback)
    3. management IP (last resort)

Links are deduplicated via a deterministic hash that ignores direction:
a link reported as A:Gi1/0/1 -> B:Gi2/0/1 hashes the same as
B:Gi2/0/1 -> A:Gi1/0/1.
"""
import hashlib
from typing import Optional

from app.discovery.interface_norm import canonical
from app.models import Device, Link


def device_id(serial: Optional[str], hostname: Optional[str], mgmt_ip: str) -> str:
    """Deterministic device identifier."""
    if serial and serial.strip() and serial.strip().lower() != "n/a":
        return f"sn:{serial.strip()}"
    if hostname and hostname.strip():
        return f"hn:{hostname.strip().lower()}"
    return f"ip:{mgmt_ip}"


def link_id(
    src_device_id: str,
    src_intf: str,
    dst_device_id: str,
    dst_intf: str,
) -> str:
    """Direction-agnostic link hash."""
    a = (src_device_id, canonical(src_intf))
    b = (dst_device_id, canonical(dst_intf))
    lo, hi = sorted([a, b])
    raw = f"{lo[0]}|{lo[1]}|{hi[0]}|{hi[1]}"
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


class TopologyDeduper:
    """Stateful collector that ensures devices and links are added once."""

    def __init__(self) -> None:
        self._devices: dict[str, Device] = {}
        self._links: dict[str, Link] = {}

    def add_device(self, device: Device) -> tuple[Device, bool]:
        """Returns (device, is_new)."""
        if device.id in self._devices:
            existing = self._devices[device.id]
            # merge richer info if newer record has it
            if not existing.serial and device.serial:
                existing.serial = device.serial
            if not existing.model and device.model:
                existing.model = device.model
            if not existing.os_version and device.os_version:
                existing.os_version = device.os_version
            if device.interfaces and len(device.interfaces) > len(existing.interfaces):
                existing.interfaces = device.interfaces
            return existing, False
        self._devices[device.id] = device
        return device, True

    def add_link(self, link: Link) -> tuple[Link, bool]:
        """Returns (link, is_new). Drops self-loops."""
        if link.src_device_id == link.dst_device_id:
            return link, False
        if link.id in self._links:
            existing = self._links[link.id]
            # if a link was first seen via CDP and now via LLDP, mark "both"
            if existing.discovery_protocol != link.discovery_protocol:
                existing.discovery_protocol = "both"
            return existing, False
        self._links[link.id] = link
        return link, True

    @property
    def devices(self) -> list[Device]:
        return list(self._devices.values())

    @property
    def links(self) -> list[Link]:
        return list(self._links.values())

    def has_device(self, device_id: str) -> bool:
        return device_id in self._devices

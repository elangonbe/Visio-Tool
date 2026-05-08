"""Sanity tests for the dedup engine."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.discovery.dedup import TopologyDeduper, device_id, link_id
from app.discovery.interface_norm import canonical, to_short
from app.models import Device, DeviceType, Link


def test_device_id_prefers_serial():
    assert device_id("FOC1234", "host", "1.1.1.1") == "sn:FOC1234"
    assert device_id(None, "host", "1.1.1.1") == "hn:host"
    assert device_id(None, None, "1.1.1.1") == "ip:1.1.1.1"
    assert device_id("N/A", "host", "1.1.1.1") == "hn:host"


def test_link_id_is_direction_agnostic():
    a = link_id("sn:A", "Gi1/0/1", "sn:B", "Gi2/0/1")
    b = link_id("sn:B", "Gi2/0/1", "sn:A", "Gi1/0/1")
    assert a == b


def test_link_id_normalizes_interface_form():
    a = link_id("sn:A", "GigabitEthernet1/0/1", "sn:B", "Gi2/0/1")
    b = link_id("sn:A", "Gi1/0/1", "sn:B", "GigabitEthernet2/0/1")
    assert a == b


def test_dedup_drops_duplicate_devices_keeps_first():
    d = TopologyDeduper()
    dev = Device(id="sn:A", hostname="a", mgmt_ip="1.1.1.1", device_type=DeviceType.L2_SWITCH)
    _, new1 = d.add_device(dev)
    _, new2 = d.add_device(dev)
    assert new1 is True
    assert new2 is False
    assert len(d.devices) == 1


def test_dedup_drops_self_loops():
    d = TopologyDeduper()
    link = Link(
        id=link_id("sn:A", "Gi1", "sn:A", "Gi2"),
        src_device_id="sn:A",
        src_interface="Gi1",
        dst_device_id="sn:A",
        dst_interface="Gi2",
    )
    _, new = d.add_link(link)
    assert new is False
    assert len(d.links) == 0


def test_dedup_merges_protocol_when_seen_via_both():
    d = TopologyDeduper()
    lid = link_id("sn:A", "Gi1", "sn:B", "Gi2")
    d.add_link(Link(id=lid, src_device_id="sn:A", src_interface="Gi1", dst_device_id="sn:B", dst_interface="Gi2", discovery_protocol="cdp"))
    d.add_link(Link(id=lid, src_device_id="sn:B", src_interface="Gi2", dst_device_id="sn:A", dst_interface="Gi1", discovery_protocol="lldp"))
    assert len(d.links) == 1
    assert d.links[0].discovery_protocol == "both"


def test_interface_short_form():
    assert to_short("GigabitEthernet1/0/1") == "Gi1/0/1"
    assert to_short("TenGigabitEthernet1/1/1") == "Te1/1/1"
    assert to_short("Port-channel10") == "Po10"
    assert to_short("Gi1/0/1") == "Gi1/0/1"  # idempotent


def test_canonical_is_case_insensitive():
    assert canonical("GigabitEthernet1/0/1") == canonical("gi1/0/1")

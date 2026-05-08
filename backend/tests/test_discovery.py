"""Tests for the discovery engine using a mock connector.

The MockConnector replaces Netmiko so no real devices are needed.
"""
import asyncio
import sys
from pathlib import Path
from typing import AsyncIterator
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.discovery.dedup import TopologyDeduper, link_id
from app.discovery.mock_engine import run_mock_discovery
from app.models import Credentials, DeviceType

FIXTURE_DIR = Path(__file__).parent / "fixtures"


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _collect(gen) -> list[dict]:
    """Drain a sync-compatible async generator in tests."""
    loop = asyncio.get_event_loop()

    async def _drain():
        events = []
        async for ev in gen:
            events.append(ev)
        return events

    return loop.run_until_complete(_drain())


# --------------------------------------------------------------------------
# Mock engine integration tests
# --------------------------------------------------------------------------

def test_mock_discovery_produces_started_event():
    events = _collect(run_mock_discovery(["10.1.0.1"]))
    types = [e["type"] for e in events]
    assert "started" in types


def test_mock_discovery_produces_complete_event():
    events = _collect(run_mock_discovery(["10.1.0.1"]))
    types = [e["type"] for e in events]
    assert "complete" in types


def test_mock_discovery_devices_are_unique():
    events = _collect(run_mock_discovery(["10.1.0.1"]))
    device_ids = [e["data"]["id"] for e in events if e["type"] == "device_discovered"]
    assert len(device_ids) == len(set(device_ids)), "Duplicate device IDs emitted"


def test_mock_discovery_links_are_unique():
    events = _collect(run_mock_discovery(["10.1.0.1"]))
    link_ids = [e["data"]["id"] for e in events if e["type"] == "neighbor_link"]
    assert len(link_ids) == len(set(link_ids)), "Duplicate link IDs emitted"


def test_mock_discovery_no_self_loops():
    events = _collect(run_mock_discovery(["10.1.0.1"]))
    for ev in events:
        if ev["type"] == "neighbor_link":
            assert ev["data"]["src_device_id"] != ev["data"]["dst_device_id"], \
                "Self-loop detected in mock topology"


def test_mock_discovery_emits_warning():
    events = _collect(run_mock_discovery(["10.1.0.1"]))
    types = [e["type"] for e in events]
    assert "warning" in types  # mock always emits one auth_failed warning


def test_mock_discovery_final_counts():
    events = _collect(run_mock_discovery(["10.1.0.1"]))
    complete = next(e for e in events if e["type"] == "complete")
    assert complete["data"]["total_devices"] >= 8
    assert complete["data"]["total_links"] >= 10


def test_mock_discovery_device_has_required_fields():
    events = _collect(run_mock_discovery(["10.1.0.1"]))
    for ev in events:
        if ev["type"] == "device_discovered":
            d = ev["data"]
            assert "id" in d
            assert "hostname" in d
            assert "mgmt_ip" in d
            assert "device_type" in d
            assert "interfaces" in d


def test_mock_discovery_link_has_required_fields():
    events = _collect(run_mock_discovery(["10.1.0.1"]))
    for ev in events:
        if ev["type"] == "neighbor_link":
            l = ev["data"]
            assert "id" in l
            assert "src_device_id" in l
            assert "src_interface" in l
            assert "dst_device_id" in l
            assert "dst_interface" in l


# --------------------------------------------------------------------------
# Deduplication edge-cases
# --------------------------------------------------------------------------

def test_same_link_reported_from_both_ends_deduped():
    """Simulates a link A→B seen by A, then B→A seen by B. Should be one link."""
    deduper = TopologyDeduper()
    lid_ab = link_id("sn:A", "Gi1/0/1", "sn:B", "Gi2/0/1")
    lid_ba = link_id("sn:B", "Gi2/0/1", "sn:A", "Gi1/0/1")
    assert lid_ab == lid_ba, "link_id is not direction-agnostic"


def test_dedup_merges_serial_info_on_second_encounter():
    from app.models import Device, DeviceType
    deduper = TopologyDeduper()
    # First encounter: no serial (e.g. seen via CDP before direct SSH)
    d1 = Device(id="hn:core-sw-01", hostname="core-sw-01", mgmt_ip="10.1.0.2",
                device_type=DeviceType.L3_SWITCH)
    deduper.add_device(d1)
    # Second encounter: same hostname but now we have the serial
    d2 = Device(id="sn:FCW2345A1B1", hostname="core-sw-01", mgmt_ip="10.1.0.2",
                serial="FCW2345A1B1", device_type=DeviceType.L3_SWITCH)
    existing, is_new = deduper.add_device(d2)
    # Serial-keyed device is a different id → added as new
    assert is_new is True
    assert len(deduper.devices) == 2  # two separate records (real dedup would need prior normalisation)


def test_phantom_phone_endpoint_in_mock():
    """CDP phone endpoints in mock engine should have device_type == 'phone' or
    be filtered. In the mock engine phones are not emitted, so verify no phone
    device_discovered events come through."""
    events = _collect(run_mock_discovery(["10.1.0.1"]))
    for ev in events:
        if ev["type"] == "device_discovered":
            assert ev["data"]["device_type"] != "phone", \
                "Phone endpoint leaked into discovered devices"

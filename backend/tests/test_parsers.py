"""Tests for interface normalisation and fixture-based parsing helpers.

Real ntc-templates TextFSM parsing requires the template files to be installed;
we test the normalization logic and basic structural contracts instead.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.discovery.interface_norm import canonical, to_long, to_short


# --------------------------------------------------------------------------
# Interface normalization
# --------------------------------------------------------------------------

def test_to_short_gigabit():
    assert to_short("GigabitEthernet1/0/1") == "Gi1/0/1"

def test_to_short_ten_gig():
    assert to_short("TenGigabitEthernet1/1/1") == "Te1/1/1"

def test_to_short_forty_gig():
    assert to_short("FortyGigabitEthernet1/0/1") == "Fo1/0/1"

def test_to_short_port_channel():
    assert to_short("Port-channel10") == "Po10"

def test_to_short_fastethernet():
    assert to_short("FastEthernet0/1") == "Fa0/1"

def test_to_short_loopback():
    assert to_short("Loopback0") == "Lo0"

def test_to_short_idempotent():
    assert to_short("Gi1/0/1") == "Gi1/0/1"
    assert to_short("Te1/1") == "Te1/1"

def test_to_long_gigabit():
    assert to_long("Gi1/0/1") == "GigabitEthernet1/0/1"

def test_to_long_ten_gig():
    assert to_long("Te1/1/1") == "TenGigabitEthernet1/1/1"

def test_canonical_lowercases_and_abbreviates():
    assert canonical("GigabitEthernet1/0/1") == "gi1/0/1"
    assert canonical("Gi1/0/1") == "gi1/0/1"

def test_canonical_handles_nxos_eth():
    assert canonical("Ethernet1/1") == "eth1/1"


# --------------------------------------------------------------------------
# Fixture file presence (smoke test)
# --------------------------------------------------------------------------

FIXTURE_DIR = Path(__file__).parent / "fixtures"

def test_fixture_files_exist():
    expected = [
        "cisco_ios_cdp.txt",
        "cisco_xe_cdp.txt",
        "cisco_nxos_cdp.txt",
        "cisco_xe_show_version.txt",
    ]
    for f in expected:
        assert (FIXTURE_DIR / f).exists(), f"Missing fixture: {f}"


def test_fixture_ios_cdp_contains_devices():
    text = (FIXTURE_DIR / "cisco_ios_cdp.txt").read_text()
    assert "dist-sw-01" in text
    assert "10.1.10.1" in text


def test_fixture_xe_show_version_contains_serial():
    text = (FIXTURE_DIR / "cisco_xe_show_version.txt").read_text()
    assert "FCW2345A1B1" in text


def test_fixture_nxos_cdp_contains_nexus():
    text = (FIXTURE_DIR / "cisco_nxos_cdp.txt").read_text()
    assert "N9K" in text

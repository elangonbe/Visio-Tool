"""MAC/IP endpoint locator engine.

Traces an IP address or MAC address hop-by-hop through the network using:
  ARP lookup → MAC table walk → CDP/LLDP neighbor following → access-port detection

Supports Cisco IOS/IOS-XE, NX-OS, Aruba OS, WLC, and ASA firewalls.
In MOCK_DISCOVERY mode, simulates a realistic 3-hop trace through the demo topology.
"""
import asyncio
import re
from typing import AsyncIterator

_MAC_CLEAN = re.compile(r'[^0-9a-fA-F]')


def normalize_mac(mac: str) -> str:
    """Normalize any MAC format to aa:bb:cc:dd:ee:ff."""
    clean = _MAC_CLEAN.sub('', mac).lower()
    if len(clean) != 12:
        return mac
    return ':'.join(clean[i:i+2] for i in range(0, 12, 2))


def cisco_mac(mac: str) -> str:
    """Convert aa:bb:cc:dd:ee:ff → aabb.ccdd.eeff (Cisco dotted format)."""
    clean = _MAC_CLEAN.sub('', mac).lower()
    if len(clean) != 12:
        return mac
    return f"{clean[0:4]}.{clean[4:8]}.{clean[8:12]}"


def is_mac_address(s: str) -> bool:
    clean = _MAC_CLEAN.sub('', s).lower()
    return len(clean) == 12 and all(c in '0123456789abcdef' for c in clean)


# ---------------------------------------------------------------------------
# Mock trace data — mirrors the mock topology in mock_engine.py
# ---------------------------------------------------------------------------

def _build_mock_trace(query: str, is_mac: bool) -> list[dict]:
    target_ip = query if not is_mac else "10.1.5.50"
    target_mac_colon = normalize_mac(query) if is_mac else "aa:bb:cc:55:00:50"
    target_mac_cisco = cisco_mac(target_mac_colon)

    return [
        {
            "device": "core-rtr-01",
            "ip": "10.1.0.1",
            "vendor": "cisco_xe",
            "steps": [
                *(
                    []
                    if is_mac
                    else [
                        {
                            "command": f"show ip arp {target_ip}",
                            "output": (
                                "Protocol  Address          Age (min)  Hardware Addr   Type   Interface\n"
                                f"Internet  {target_ip}               1   {target_mac_cisco}  ARPA   GigabitEthernet0/0/1\n"
                            ),
                            "highlight": f"Internet  {target_ip}",
                            "result": {
                                "type": "arp_resolved",
                                "mac": target_mac_colon,
                                "via_interface": "Gi0/0/1",
                                "detail": f"Resolved {target_ip} → MAC {target_mac_colon}",
                            },
                        }
                    ]
                ),
                {
                    "command": f"show mac address-table address {target_mac_cisco}",
                    "output": (
                        "          Mac Address Table\n"
                        "-------------------------------------------\n"
                        "Vlan    Mac Address       Type        Ports\n"
                        "----    -----------       --------    -----\n"
                        f"  20    {target_mac_cisco}    DYNAMIC     Gi0/0/1\n"
                    ),
                    "highlight": f"{target_mac_cisco}    DYNAMIC     Gi0/0/1",
                    "result": {
                        "type": "mac_on_port",
                        "port": "Gi0/0/1",
                        "vlan": "20",
                        "detail": "MAC seen on port Gi0/0/1 — checking CDP neighbor",
                    },
                },
                {
                    "command": "show cdp neighbors GigabitEthernet0/0/1 detail",
                    "output": (
                        "Device ID: dist-sw-01\n"
                        "  IP address: 10.1.10.1\n"
                        "  Platform: cisco C9300-48P, Capabilities: Switch\n"
                        "  Interface: GigabitEthernet0/0/1,  Port ID (outgoing port): TenGigabitEthernet1/1/1\n"
                        "  Holdtime : 135 sec\n"
                    ),
                    "highlight": "Device ID: dist-sw-01",
                    "result": {
                        "type": "uplink_found",
                        "next_device": "dist-sw-01",
                        "next_ip": "10.1.10.1",
                        "next_port": "Te1/1/1",
                        "detail": "Port is an uplink → CDP neighbor is dist-sw-01 (10.1.10.1)",
                    },
                },
            ],
        },
        {
            "device": "dist-sw-01",
            "ip": "10.1.10.1",
            "vendor": "cisco_xe",
            "steps": [
                {
                    "command": f"show mac address-table address {target_mac_cisco}",
                    "output": (
                        "          Mac Address Table\n"
                        "-------------------------------------------\n"
                        "Vlan    Mac Address       Type        Ports\n"
                        "----    -----------       --------    -----\n"
                        f"  20    {target_mac_cisco}    DYNAMIC     Gi1/0/1\n"
                    ),
                    "highlight": f"{target_mac_cisco}    DYNAMIC     Gi1/0/1",
                    "result": {
                        "type": "mac_on_port",
                        "port": "Gi1/0/1",
                        "vlan": "20",
                        "detail": "MAC seen on port Gi1/0/1 — checking CDP neighbor",
                    },
                },
                {
                    "command": "show cdp neighbors GigabitEthernet1/0/1 detail",
                    "output": (
                        "Device ID: access-sw-01\n"
                        "  IP address: 10.1.20.1\n"
                        "  Platform: cisco C9200-48P, Capabilities: Switch\n"
                        "  Interface: GigabitEthernet1/0/1,  Port ID (outgoing port): GigabitEthernet1/0/1\n"
                        "  Holdtime : 148 sec\n"
                    ),
                    "highlight": "Device ID: access-sw-01",
                    "result": {
                        "type": "uplink_found",
                        "next_device": "access-sw-01",
                        "next_ip": "10.1.20.1",
                        "next_port": "Gi1/0/1",
                        "detail": "Port is an uplink → CDP neighbor is access-sw-01 (10.1.20.1)",
                    },
                },
            ],
        },
        {
            "device": "access-sw-01",
            "ip": "10.1.20.1",
            "vendor": "cisco_xe",
            "steps": [
                {
                    "command": f"show mac address-table address {target_mac_cisco}",
                    "output": (
                        "          Mac Address Table\n"
                        "-------------------------------------------\n"
                        "Vlan    Mac Address       Type        Ports\n"
                        "----    -----------       --------    -----\n"
                        f"  20    {target_mac_cisco}    DYNAMIC     Gi1/0/24\n"
                    ),
                    "highlight": f"{target_mac_cisco}    DYNAMIC     Gi1/0/24",
                    "result": {
                        "type": "mac_on_port",
                        "port": "Gi1/0/24",
                        "vlan": "20",
                        "detail": "MAC seen on port Gi1/0/24 — checking CDP neighbor",
                    },
                },
                {
                    "command": "show cdp neighbors GigabitEthernet1/0/24 detail",
                    "output": "% No CDP neighbors found on GigabitEthernet1/0/24\n",
                    "highlight": "No CDP neighbors",
                    "result": {
                        "type": "access_port",
                        "port": "Gi1/0/24",
                        "vlan": "20",
                        "detail": "No CDP neighbor on Gi1/0/24 — this is an access port",
                    },
                },
                {
                    "command": "show interfaces GigabitEthernet1/0/24 switchport",
                    "output": (
                        "Name: Gi1/0/24\n"
                        "Switchport: Enabled\n"
                        "Administrative Mode: static access\n"
                        "Operational Mode: static access\n"
                        "Access Mode VLAN: 20 (Users)\n"
                        "Trunking Native Mode VLAN: 1 (default)\n"
                        "Voice VLAN: none\n"
                    ),
                    "highlight": "Access Mode VLAN: 20",
                    "result": {
                        "type": "endpoint_confirmed",
                        "port": "Gi1/0/24",
                        "vlan": "20",
                        "mode": "access",
                        "detail": "Confirmed access port — endpoint device is physically connected here",
                    },
                },
            ],
        },
    ]


# ---------------------------------------------------------------------------
# Vendor command reference (used in real mode, shown in UI for context)
# ---------------------------------------------------------------------------

VENDOR_COMMANDS = {
    "cisco_ios": {
        "arp":          "show ip arp {ip}",
        "mac_table":    "show mac address-table address {mac}",
        "cdp_neighbor": "show cdp neighbors {port} detail",
        "lldp_neighbor":"show lldp neighbors {port} detail",
        "switchport":   "show interfaces {port} switchport",
    },
    "cisco_xe": {
        "arp":          "show ip arp {ip}",
        "mac_table":    "show mac address-table address {mac}",
        "cdp_neighbor": "show cdp neighbors {port} detail",
        "lldp_neighbor":"show lldp neighbors {port} detail",
        "switchport":   "show interfaces {port} switchport",
    },
    "cisco_nxos": {
        "arp":          "show ip arp {ip}",
        "mac_table":    "show mac address-table address {mac}",
        "cdp_neighbor": "show cdp neighbors {port} detail",
        "lldp_neighbor":"show lldp neighbors {port} detail",
        "switchport":   "show interface {port} switchport",
    },
    "aruba_os": {
        "arp":          "show arp | include {ip}",
        "mac_table":    "show mac-address {mac}",
        "cdp_neighbor": "show lldp info remote-device {port}",
        "lldp_neighbor":"show lldp info remote-device {port}",
        "switchport":   "show interfaces {port}",
    },
    "cisco_wlc": {
        "arp":          "show client detail {mac}",
        "mac_table":    "show client detail {mac}",
        "cdp_neighbor": "show cdp neighbors {port} detail",
        "lldp_neighbor":"show lldp neighbors {port} detail",
        "switchport":   "show interfaces {port}",
    },
    "cisco_asa": {
        "arp":          "show arp | include {ip}",
        "mac_table":    "show mac-address-table | include {mac}",
        "cdp_neighbor": "show cdp neighbors {port} detail",
        "lldp_neighbor":"show lldp neighbors {port} detail",
        "switchport":   "show interface {port}",
    },
}


# ---------------------------------------------------------------------------
# Mock async generator
# ---------------------------------------------------------------------------

async def run_mock_locate(query: str) -> AsyncIterator[dict]:
    """Stream mock locator events for a given IP or MAC query."""
    is_mac = is_mac_address(_MAC_CLEAN.sub('', query))
    target_ip = query if not is_mac else "10.1.5.50"
    target_mac = normalize_mac(query) if is_mac else "aa:bb:cc:55:00:50"

    trace = _build_mock_trace(query, is_mac)

    yield {
        "type": "locate_start",
        "data": {
            "query": query,
            "is_mac": is_mac,
            "target_ip": target_ip,
            "target_mac": target_mac,
            "start_device": trace[0]["device"],
            "start_ip": trace[0]["ip"],
            "total_hops_estimate": len(trace),
        },
    }
    await asyncio.sleep(0.4)

    for hop_idx, hop in enumerate(trace):
        yield {
            "type": "hop_start",
            "data": {
                "hop": hop_idx + 1,
                "device": hop["device"],
                "ip": hop["ip"],
                "vendor": hop["vendor"],
            },
        }
        await asyncio.sleep(0.5)

        done = False
        for step in hop["steps"]:
            cmd = step["command"]

            yield {
                "type": "hop_command",
                "data": {
                    "hop": hop_idx + 1,
                    "device": hop["device"],
                    "command": cmd,
                },
            }
            await asyncio.sleep(0.9)

            yield {
                "type": "hop_output",
                "data": {
                    "hop": hop_idx + 1,
                    "device": hop["device"],
                    "output": step["output"],
                    "highlight": step["highlight"],
                },
            }
            await asyncio.sleep(0.5)

            result = step["result"]
            yield {
                "type": "hop_result",
                "data": {
                    "hop": hop_idx + 1,
                    "device": hop["device"],
                    **result,
                },
            }
            await asyncio.sleep(0.4)

            if result["type"] == "uplink_found":
                yield {
                    "type": "hop_move",
                    "data": {
                        "from_device": hop["device"],
                        "from_ip": hop["ip"],
                        "to_device": result["next_device"],
                        "to_ip": result["next_ip"],
                        "hop": hop_idx + 2,
                    },
                }
                await asyncio.sleep(0.7)
                done = True
                break

            if result["type"] == "endpoint_confirmed":
                yield {
                    "type": "found",
                    "data": {
                        "device": hop["device"],
                        "device_ip": hop["ip"],
                        "port": result["port"],
                        "vlan": result["vlan"],
                        "mac": target_mac,
                        "ip": target_ip,
                        "hops": hop_idx + 1,
                    },
                }
                return

        if done:
            continue

    yield {
        "type": "not_found",
        "data": {"query": query, "reason": "Trace exhausted without finding an endpoint"},
    }

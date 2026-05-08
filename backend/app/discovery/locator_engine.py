"""Real SSH-based MAC/IP endpoint locator engine.

Algorithm:
  1. SSH into ALL configured gateway devices in PARALLEL
  2. Run ARP lookup on each — whichever has the entry wins
  3. From that gateway, walk MAC table + CDP/LLDP neighbor chain
  4. Stop when the port has no neighbor (= physical access port where device is plugged in)

Supported vendors:
  cisco_ios / cisco_xe  — IOS / IOS-XE (same commands)
  cisco_nxos            — Nexus NX-OS
  cisco_asa             — ASA / FTD
  aruba_os              — Aruba ProVision / HP ProCurve (ArubaOS-Switch)
  aruba_cx              — Aruba CX (AOS-CX)
  hp_procurve           — HP ProCurve (legacy, same as aruba_os)
  juniper_junos         — Juniper EX Series
  fortinet              — FortiSwitch / FortiGate (ARP only)

Auto-detect:  if vendor="auto", we probe the SSH banner + "show version" output.
"""
import asyncio
import logging
import re
from typing import AsyncIterator, Optional

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# MAC normalization helpers
# ---------------------------------------------------------------------------

_MAC_CLEAN = re.compile(r'[^0-9a-fA-F]')


def normalize_mac(mac: str) -> str:
    """Any MAC format → aa:bb:cc:dd:ee:ff"""
    clean = _MAC_CLEAN.sub('', mac).lower()
    if len(clean) != 12:
        return mac
    return ':'.join(clean[i:i+2] for i in range(0, 12, 2))


def cisco_mac(mac: str) -> str:
    """aa:bb:cc:dd:ee:ff → aabb.ccdd.eeff"""
    clean = _MAC_CLEAN.sub('', mac).lower()
    if len(clean) != 12:
        return mac
    return f"{clean[0:4]}.{clean[4:8]}.{clean[8:12]}"


def aruba_mac(mac: str) -> str:
    """aa:bb:cc:dd:ee:ff → aabb-ccdd-eeff"""
    clean = _MAC_CLEAN.sub('', mac).lower()
    if len(clean) != 12:
        return mac
    return f"{clean[0:4]}-{clean[4:8]}-{clean[8:12]}"


def juniper_mac(mac: str) -> str:
    """aa:bb:cc:dd:ee:ff → aa:bb:cc:dd:ee:ff (Juniper uses colons)"""
    return normalize_mac(mac)


def is_mac_address(s: str) -> bool:
    clean = _MAC_CLEAN.sub('', s).lower()
    return len(clean) == 12 and all(c in '0123456789abcdef' for c in clean)


# ---------------------------------------------------------------------------
# Vendor command tables
# ---------------------------------------------------------------------------

VENDOR_COMMANDS: dict[str, dict[str, str]] = {
    "cisco_ios": {
        "arp":          "show ip arp {ip}",
        "mac_table":    "show mac address-table address {mac}",
        "cdp_neighbor": "show cdp neighbors {port} detail",
        "lldp_neighbor":"show lldp neighbors {port} detail",
        "switchport":   "show interfaces {port} switchport",
        "version":      "show version",
    },
    "cisco_xe": {  # identical to ios
        "arp":          "show ip arp {ip}",
        "mac_table":    "show mac address-table address {mac}",
        "cdp_neighbor": "show cdp neighbors {port} detail",
        "lldp_neighbor":"show lldp neighbors {port} detail",
        "switchport":   "show interfaces {port} switchport",
        "version":      "show version",
    },
    "cisco_nxos": {
        "arp":          "show ip arp {ip}",
        "mac_table":    "show mac address-table address {mac}",
        "cdp_neighbor": "show cdp neighbors interface {port} detail",
        "lldp_neighbor":"show lldp neighbors interface {port} detail",
        "switchport":   "show interface {port} switchport",
        "version":      "show version",
    },
    "cisco_asa": {
        "arp":          "show arp | include {ip}",
        "mac_table":    "show mac-address-table | include {mac}",
        "cdp_neighbor": "show cdp neighbors {port} detail",
        "lldp_neighbor":"show lldp neighbors {port} detail",
        "switchport":   "show interface {port}",
        "version":      "show version",
    },
    "aruba_os": {  # ArubaOS-Switch / HP ProVision
        "arp":          "show arp | include {ip}",
        "mac_table":    "show mac-address {mac}",
        "cdp_neighbor": "show lldp info remote-device {port}",
        "lldp_neighbor":"show lldp info remote-device {port}",
        "switchport":   "show interfaces {port}",
        "version":      "show version",
    },
    "hp_procurve": {  # alias for aruba_os
        "arp":          "show arp | include {ip}",
        "mac_table":    "show mac-address {mac}",
        "cdp_neighbor": "show lldp info remote-device {port}",
        "lldp_neighbor":"show lldp info remote-device {port}",
        "switchport":   "show interfaces {port}",
        "version":      "show version",
    },
    "aruba_cx": {  # AOS-CX
        "arp":          "show ip arp {ip}",
        "mac_table":    "show mac address-table address {mac}",
        "cdp_neighbor": "show lldp neighbors {port}",
        "lldp_neighbor":"show lldp neighbors {port}",
        "switchport":   "show interface {port}",
        "version":      "show version",
    },
    "juniper_junos": {
        "arp":          "show arp no-resolve address {ip}",
        "mac_table":    "show ethernet-switching table address {mac}",
        "cdp_neighbor": "show lldp neighbors interface {port}",
        "lldp_neighbor":"show lldp neighbors interface {port}",
        "switchport":   "show interfaces {port} detail",
        "version":      "show version",
    },
    "fortinet": {
        "arp":          "get system arp | grep {ip}",
        "mac_table":    "diagnose netlink brctl name host vlan.{vlan} | grep {mac}",
        "cdp_neighbor": "get system interface",
        "lldp_neighbor":"diagnose switch lldp neighbors {port}",
        "switchport":   "diagnose switch port list {port}",
        "version":      "get system status",
    },
}

# Netmiko device_type mapping
NETMIKO_TYPE: dict[str, str] = {
    "cisco_ios":     "cisco_ios",
    "cisco_xe":      "cisco_ios",
    "cisco_nxos":    "cisco_nxos",
    "cisco_asa":     "cisco_asa",
    "aruba_os":      "hp_procurve",
    "hp_procurve":   "hp_procurve",
    "aruba_cx":      "aruba_aoscx",
    "juniper_junos": "juniper_junos",
    "fortinet":      "fortinet",
}


# ---------------------------------------------------------------------------
# Vendor auto-detection
# ---------------------------------------------------------------------------

def detect_vendor_from_version(output: str) -> str:
    out = output.lower()
    if "nx-os" in out or "nexus" in out:
        return "cisco_nxos"
    if "adaptive security" in out or "cisco asa" in out or "cisco ftd" in out:
        return "cisco_asa"
    if "ios-xe" in out or "ios xe" in out:
        return "cisco_xe"
    if "ios software" in out or "cisco ios" in out:
        return "cisco_ios"
    if "arubaos-cx" in out or "aruba-cx" in out or "aos-cx" in out:
        return "aruba_cx"
    if "arubaos" in out or "aruba" in out or "procurve" in out or "hp e" in out:
        return "aruba_os"
    if "junos" in out or "juniper" in out:
        return "juniper_junos"
    if "fortigate" in out or "fortiswitch" in out or "fortios" in out:
        return "fortinet"
    return "cisco_ios"  # safe default


# ---------------------------------------------------------------------------
# Output parsers — one per (operation, vendor family)
# ---------------------------------------------------------------------------

def parse_arp(output: str, target_ip: str, vendor: str) -> Optional[str]:
    """Extract MAC address for target_ip from ARP output. Returns normalized MAC or None."""
    ip_pat = re.escape(target_ip)

    if vendor in ("cisco_ios", "cisco_xe", "cisco_nxos", "cisco_asa"):
        # Cisco: "Internet  10.1.5.50  1  aabb.cc55.0050  ARPA  Gi0/0/1"
        # ASA:   "outside   10.1.5.50  aabb.cc55.0050  dynamic"
        m = re.search(
            ip_pat + r'\s+\S+\s+([0-9a-fA-F]{4}\.[0-9a-fA-F]{4}\.[0-9a-fA-F]{4})',
            output,
        )
        if not m:
            # Try without Age field (ASA format)
            m = re.search(ip_pat + r'\s+([0-9a-fA-F]{4}\.[0-9a-fA-F]{4}\.[0-9a-fA-F]{4})', output)
        if m:
            return normalize_mac(m.group(1))

    elif vendor in ("aruba_os", "hp_procurve"):
        # "10.1.5.50    aa:bb:cc:55:00:50   vlan20"
        m = re.search(ip_pat + r'\s+([0-9a-fA-F:]{17})', output)
        if m:
            return normalize_mac(m.group(1))

    elif vendor == "aruba_cx":
        # "10.1.5.50  aa:bb:cc:55:00:50  vlan20  ge1/0/1"
        m = re.search(ip_pat + r'\s+([0-9a-fA-F:]{17})', output)
        if m:
            return normalize_mac(m.group(1))

    elif vendor == "juniper_junos":
        # "10.1.5.50  aa:bb:cc:55:00:50  vlan.20  ge-0/0/1"
        m = re.search(ip_pat + r'\s+([0-9a-fA-F:]{17})', output)
        if m:
            return normalize_mac(m.group(1))

    elif vendor == "fortinet":
        # "10.1.5.50 aa:bb:cc:55:00:50"
        m = re.search(ip_pat + r'\s+([0-9a-fA-F:]{17})', output)
        if m:
            return normalize_mac(m.group(1))

    return None


def parse_mac_table(output: str, target_mac: str, vendor: str) -> Optional[tuple[str, str]]:
    """Return (port, vlan) where MAC was seen, or None."""
    norm = normalize_mac(target_mac)
    cisco = cisco_mac(norm)
    aruba = aruba_mac(norm)

    if vendor in ("cisco_ios", "cisco_xe"):
        # "  20    aabb.cc55.0050    DYNAMIC     Gi1/0/24"
        m = re.search(
            r'(\d+)\s+' + re.escape(cisco) + r'\s+\w+\s+(\S+)',
            output,
        )
        if m:
            return m.group(2), m.group(1)

    elif vendor == "cisco_nxos":
        # "* 20    aabb.cc55.0050   dynamic  F  F  Eth1/3"
        m = re.search(
            r'\*?\s*(\d+)\s+' + re.escape(cisco) + r'\s+\w+\s+\w+\s+\w+\s+(\S+)',
            output,
        )
        if not m:
            m = re.search(re.escape(cisco) + r'.*?(\d+).*?(\S+)\s*$', output, re.MULTILINE)
        if m:
            return m.group(2), m.group(1)

    elif vendor == "cisco_asa":
        # "20   aabb.cc55.0050   dynamic"
        m = re.search(r'(\d+)\s+' + re.escape(cisco) + r'\s+\w+\s*(\S*)', output)
        if m:
            return m.group(2) or "N/A", m.group(1)

    elif vendor in ("aruba_os", "hp_procurve"):
        # Table: "aa:bb:cc:55:00:50  20  24  Dynamic"
        # or detail: "MAC Address : aabb-cc55-0050\n Port : 24\n VLAN : 20"
        m = re.search(r'MAC\s*[Aa]ddress\s*[:\|]\s*\S+.*?Port\s*[:\|]\s*(\S+).*?VLAN\s*[:\|]\s*(\d+)', output, re.DOTALL)
        if m:
            return m.group(1), m.group(2)
        # Flat table format
        m = re.search(r'([0-9a-fA-F:]{17}|[0-9a-fA-F-]{14})\s+(\d+)\s+(\S+)\s+\w+', output)
        if m and normalize_mac(m.group(1)) == norm:
            return m.group(3), m.group(2)

    elif vendor == "aruba_cx":
        # "20  aa:bb:cc:55:00:50  dynamic  1/1/3"
        m = re.search(r'(\d+)\s+' + re.escape(norm) + r'\s+\w+\s+(\S+)', output)
        if m:
            return m.group(2), m.group(1)

    elif vendor == "juniper_junos":
        # "ge-0/0/23.0  {mac}  Learn  0   vlan-20"
        m = re.search(r'(\S+)\s+' + re.escape(norm) + r'\s+Learn\s+\d+\s+(\S+)', output)
        if not m:
            m = re.search(re.escape(norm) + r'\s+\w+\s+\d+\s+(\S+).*?(\S+)', output)
        if m:
            port = m.group(1).rstrip('.0')
            return port, "0"

    return None


def parse_cdp_neighbor(output: str) -> Optional[dict]:
    """Parse CDP neighbor detail output. Returns {hostname, ip, remote_port} or None."""
    if "no cdp" in output.lower() or "device id" not in output.lower():
        return None

    hostname = None
    ip = None
    remote_port = None

    m = re.search(r'Device ID[:\s]+(\S+)', output, re.IGNORECASE)
    if m:
        hostname = m.group(1).strip().rstrip(',')

    # IP address lines
    for pat in [r'IP\s*[Aa]ddress[:\s]+(\d+\.\d+\.\d+\.\d+)',
                r'IPv4\s*[Aa]ddress[:\s]+(\d+\.\d+\.\d+\.\d+)',
                r'Management address[:\s]+\S*\s+(\d+\.\d+\.\d+\.\d+)']:
        m = re.search(pat, output, re.IGNORECASE)
        if m:
            ip = m.group(1)
            break

    m = re.search(r'Port ID\s*\(outgoing port\)[:\s]+(\S+)', output, re.IGNORECASE)
    if not m:
        m = re.search(r'outgoing port[:\s]+(\S+)', output, re.IGNORECASE)
    if m:
        remote_port = m.group(1).rstrip(',')

    if hostname and ip:
        return {"hostname": hostname, "ip": ip, "remote_port": remote_port}
    return None


def parse_lldp_neighbor(output: str, vendor: str) -> Optional[dict]:
    """Parse LLDP neighbor output. Returns {hostname, ip, remote_port} or None."""
    out_lower = output.lower()
    if ("no lldp" in out_lower or "no neighbor" in out_lower
            or ("system name" not in out_lower and "chassis" not in out_lower
                and "remote-device" not in out_lower)):
        return None

    hostname = None
    ip = None
    remote_port = None

    if vendor in ("aruba_os", "hp_procurve"):
        # "  System Name   : dist-sw-01"
        m = re.search(r'System Name\s*:\s*(.+)', output, re.IGNORECASE)
        if m:
            hostname = m.group(1).strip()
        m = re.search(r'Address\s*:\s*(\d+\.\d+\.\d+\.\d+)', output, re.IGNORECASE)
        if m:
            ip = m.group(1)
        m = re.search(r'Remote Port\s*:\s*(\S+)', output, re.IGNORECASE)
        if not m:
            m = re.search(r'Port Descr\S*\s*:\s*(\S+)', output, re.IGNORECASE)
        if m:
            remote_port = m.group(1)

    elif vendor == "aruba_cx":
        m = re.search(r'System Name\s*:\s*(.+)', output, re.IGNORECASE)
        if m:
            hostname = m.group(1).strip()
        m = re.search(r'Management Address\s*:\s*(\d+\.\d+\.\d+\.\d+)', output, re.IGNORECASE)
        if m:
            ip = m.group(1)
        m = re.search(r'Port ID\s*:\s*(\S+)', output, re.IGNORECASE)
        if m:
            remote_port = m.group(1)

    elif vendor == "juniper_junos":
        m = re.search(r'System name\s*:\s*(.+)', output, re.IGNORECASE)
        if m:
            hostname = m.group(1).strip()
        m = re.search(r'Management address\s*:\s*(\d+\.\d+\.\d+\.\d+)', output, re.IGNORECASE)
        if m:
            ip = m.group(1)
        m = re.search(r'Port ID\s*:\s*(.+)', output, re.IGNORECASE)
        if m:
            remote_port = m.group(1).strip()

    else:
        # Generic LLDP for Cisco IOS/XE/NX-OS
        m = re.search(r'System Name[:\s]+(.+)', output, re.IGNORECASE)
        if not m:
            m = re.search(r'System name[:\s]+(.+)', output, re.IGNORECASE)
        if m:
            hostname = m.group(1).strip()
        m = re.search(r'IP[:\s]+(\d+\.\d+\.\d+\.\d+)', output)
        if not m:
            m = re.search(r'Management Addresses.*?(\d+\.\d+\.\d+\.\d+)', output, re.DOTALL)
        if m:
            ip = m.group(1)
        m = re.search(r'Port id[:\s]+(\S+)', output, re.IGNORECASE)
        if m:
            remote_port = m.group(1).rstrip(',')

    if hostname and ip:
        return {"hostname": hostname, "ip": ip, "remote_port": remote_port}
    return None


def parse_is_access_port(output: str, vendor: str) -> bool:
    """Return True if the switchport is in access mode (not trunk)."""
    out_lower = output.lower()
    if vendor in ("cisco_ios", "cisco_xe", "cisco_nxos"):
        return "static access" in out_lower or "access" in out_lower and "trunk" not in out_lower
    if vendor in ("aruba_os", "hp_procurve"):
        return "access" in out_lower and "trunk" not in out_lower
    if vendor == "aruba_cx":
        return "access" in out_lower
    if vendor == "juniper_junos":
        return "access" in out_lower or "untagged" in out_lower
    return False


# ---------------------------------------------------------------------------
# SSH connection helper
# ---------------------------------------------------------------------------

async def _ssh_run(host: str, vendor: str, username: str, password: str,
                   enable_secret: str, commands: list[str]) -> list[str]:
    """Run commands over SSH, return list of output strings."""
    try:
        from netmiko import ConnectHandler
    except ImportError:
        raise RuntimeError("netmiko is not installed — real SSH mode unavailable")

    device_type = NETMIKO_TYPE.get(vendor, "cisco_ios")

    def _connect():
        conn_params = {
            "device_type": device_type,
            "host": host,
            "username": username,
            "password": password,
            "secret": enable_secret or "",
            "timeout": 20,
            "session_timeout": 60,
            "conn_timeout": 15,
            "banner_timeout": 15,
            "fast_cli": False,
        }
        with ConnectHandler(**conn_params) as conn:
            if enable_secret:
                conn.enable()
            return [conn.send_command(cmd, read_timeout=30) for cmd in commands]

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _connect)


async def _detect_vendor(host: str, username: str, password: str, enable_secret: str) -> str:
    """Auto-detect vendor by running 'show version' with a generic IOS driver."""
    try:
        outputs = await _ssh_run(host, "cisco_ios", username, password, enable_secret,
                                  ["show version"])
        return detect_vendor_from_version(outputs[0])
    except Exception:
        return "cisco_ios"


# ---------------------------------------------------------------------------
# Core locator: ARP phase (parallel across all gateways)
# ---------------------------------------------------------------------------

async def _find_arp(
    target_ip: str,
    gateways: list[dict],
    username: str,
    password: str,
    enable_secret: str,
) -> Optional[tuple[dict, str]]:
    """Try ARP on all gateways in parallel. Returns (gateway_dict, mac) for first hit."""

    async def _try_one(gw: dict) -> Optional[tuple[dict, str]]:
        vendor = gw.get("vendor", "cisco_ios")
        if vendor == "auto":
            vendor = await _detect_vendor(gw["ip"], username, password, enable_secret)
            gw = {**gw, "vendor": vendor}

        cmd = VENDOR_COMMANDS[vendor]["arp"].format(ip=target_ip)
        try:
            outputs = await _ssh_run(gw["ip"], vendor, username, password, enable_secret, [cmd])
            mac = parse_arp(outputs[0], target_ip, vendor)
            if mac:
                return gw, mac
        except Exception as e:
            log.warning("ARP probe failed %s: %s", gw["ip"], e)
        return None

    tasks = [asyncio.create_task(_try_one(gw)) for gw in gateways]
    for coro in asyncio.as_completed(tasks):
        result = await coro
        if result:
            # Cancel remaining tasks
            for t in tasks:
                t.cancel()
            return result
    return None


# ---------------------------------------------------------------------------
# Core locator: MAC-table walk phase (single device chain)
# ---------------------------------------------------------------------------

async def _mac_walk(
    start_device: dict,
    target_mac: str,
    username: str,
    password: str,
    enable_secret: str,
    neighbor_protocol: str,  # "cdp", "lldp", "both"
) -> AsyncIterator[dict]:
    """Walk MAC table + CDP/LLDP from start_device until access port found."""
    current = start_device
    visited = set()
    hop = 1

    while True:
        host = current["ip"]
        vendor = current.get("vendor", "cisco_ios")
        hostname = current.get("hostname", host)

        if host in visited:
            yield {"type": "error_loop", "device": hostname, "ip": host}
            return
        visited.add(host)

        # --- MAC table lookup ---
        mac_fmt = cisco_mac(target_mac) if vendor in ("cisco_ios", "cisco_xe", "cisco_nxos", "cisco_asa") else \
                  aruba_mac(target_mac) if vendor in ("aruba_os", "hp_procurve") else \
                  normalize_mac(target_mac)

        cmd_mac = VENDOR_COMMANDS[vendor]["mac_table"].format(mac=mac_fmt)
        yield {"type": "hop_command", "data": {"hop": hop, "device": hostname, "command": cmd_mac}}

        try:
            outputs = await _ssh_run(host, vendor, username, password, enable_secret, [cmd_mac])
            mac_output = outputs[0]
        except Exception as e:
            yield {"type": "hop_error", "data": {"hop": hop, "device": hostname, "error": str(e)}}
            return

        yield {
            "type": "hop_output",
            "data": {
                "hop": hop, "device": hostname,
                "output": mac_output,
                "highlight": mac_fmt,
            },
        }

        result = parse_mac_table(mac_output, target_mac, vendor)
        if not result:
            yield {
                "type": "hop_result",
                "data": {
                    "hop": hop, "device": hostname,
                    "type": "mac_not_found",
                    "detail": f"MAC {target_mac} not in table on {hostname} — device may be offline or on a different VLAN",
                },
            }
            return

        port, vlan = result
        yield {
            "type": "hop_result",
            "data": {
                "hop": hop, "device": hostname,
                "type": "mac_on_port",
                "port": port, "vlan": vlan,
                "detail": f"MAC seen on port {port} (VLAN {vlan}) — checking for neighbor",
            },
        }

        # --- CDP/LLDP neighbor check ---
        neighbor = None
        tried_protocols = []

        for proto in (["cdp", "lldp"] if neighbor_protocol == "both"
                      else [neighbor_protocol]):
            cmd_key = f"{proto}_neighbor"
            if cmd_key not in VENDOR_COMMANDS.get(vendor, {}):
                continue
            cmd_nbr = VENDOR_COMMANDS[vendor][cmd_key].format(port=port)
            tried_protocols.append(proto)
            yield {"type": "hop_command", "data": {"hop": hop, "device": hostname, "command": cmd_nbr}}

            try:
                nbr_outputs = await _ssh_run(host, vendor, username, password, enable_secret, [cmd_nbr])
                nbr_output = nbr_outputs[0]
            except Exception as e:
                yield {"type": "hop_error", "data": {"hop": hop, "device": hostname, "error": str(e)}}
                continue

            yield {
                "type": "hop_output",
                "data": {"hop": hop, "device": hostname, "output": nbr_output,
                         "highlight": "Device ID" if proto == "cdp" else "System Name"},
            }

            if proto == "cdp":
                neighbor = parse_cdp_neighbor(nbr_output)
            else:
                neighbor = parse_lldp_neighbor(nbr_output, vendor)

            if neighbor:
                break

        if neighbor:
            yield {
                "type": "hop_result",
                "data": {
                    "hop": hop, "device": hostname,
                    "type": "uplink_found",
                    "port": port, "vlan": vlan,
                    "next_device": neighbor["hostname"],
                    "next_ip": neighbor["ip"],
                    "next_port": neighbor.get("remote_port", ""),
                    "detail": f"Port {port} is an uplink → neighbor is {neighbor['hostname']} ({neighbor['ip']})",
                },
            }
            yield {
                "type": "hop_move",
                "data": {
                    "from_device": hostname, "from_ip": host,
                    "to_device": neighbor["hostname"], "to_ip": neighbor["ip"],
                    "hop": hop + 1,
                },
            }
            current = {"ip": neighbor["ip"], "hostname": neighbor["hostname"], "vendor": "auto"}
            hop += 1

        else:
            # Access port — endpoint found
            yield {
                "type": "hop_result",
                "data": {
                    "hop": hop, "device": hostname,
                    "type": "access_port",
                    "port": port, "vlan": vlan,
                    "detail": f"No {'CDP/' if 'cdp' in tried_protocols else ''}LLDP neighbor on {port} — this is the access port",
                },
            }
            yield {
                "type": "found",
                "data": {
                    "device": hostname, "device_ip": host,
                    "port": port, "vlan": vlan,
                    "mac": target_mac, "hops": hop,
                },
            }
            return


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def run_real_locate(
    query: str,
    gateways: list[dict],
    username: str,
    password: str,
    enable_secret: str = "",
    neighbor_protocol: str = "both",
) -> AsyncIterator[dict]:
    """Full multi-site hop-by-hop locator. Streams events to caller.

    gateways: list of {"ip": "...", "label": "...", "vendor": "cisco_ios|auto|..."}
    """
    is_mac = is_mac_address(_MAC_CLEAN.sub('', query))
    target_mac: Optional[str] = None
    target_ip: Optional[str] = query if not is_mac else None

    yield {
        "type": "locate_start",
        "data": {
            "query": query,
            "is_mac": is_mac,
            "target_ip": target_ip,
            "gateways": [g.get("label") or g["ip"] for g in gateways],
        },
    }

    # Phase 1 — if IP given, probe ARP on all gateways in parallel
    if not is_mac:
        yield {
            "type": "arp_probe",
            "data": {
                "target_ip": target_ip,
                "gateways": [g.get("label") or g["ip"] for g in gateways],
                "detail": f"Probing ARP on {len(gateways)} gateway(s) in parallel for {target_ip}",
            },
        }

        arp_result = await _find_arp(target_ip, gateways, username, password, enable_secret)

        if not arp_result:
            yield {
                "type": "not_found",
                "data": {
                    "query": query,
                    "reason": f"No ARP entry for {target_ip} found on any of the {len(gateways)} configured gateway(s). "
                              "Verify the IP is active and reachable from one of your gateways.",
                },
            }
            return

        start_gateway, target_mac = arp_result
        yield {
            "type": "arp_resolved",
            "data": {
                "ip": target_ip,
                "mac": target_mac,
                "gateway": start_gateway.get("label") or start_gateway["ip"],
                "gateway_ip": start_gateway["ip"],
                "detail": f"ARP resolved on {start_gateway.get('label') or start_gateway['ip']}: {target_ip} → {target_mac}",
            },
        }

    else:
        # MAC given directly — start from first gateway (or user-specified)
        target_mac = normalize_mac(query)
        start_gateway = gateways[0]
        yield {
            "type": "mac_direct",
            "data": {
                "mac": target_mac,
                "start_gateway": start_gateway.get("label") or start_gateway["ip"],
                "detail": f"MAC address provided directly — starting MAC table walk from {start_gateway.get('label') or start_gateway['ip']}",
            },
        }

    # Resolve start gateway vendor if auto
    if start_gateway.get("vendor", "auto") == "auto":
        vendor = await _detect_vendor(start_gateway["ip"], username, password, enable_secret)
        start_gateway = {**start_gateway, "vendor": vendor}
        yield {
            "type": "vendor_detected",
            "data": {"device": start_gateway.get("label") or start_gateway["ip"], "vendor": vendor},
        }

    yield {
        "type": "hop_start",
        "data": {
            "hop": 1,
            "device": start_gateway.get("hostname") or start_gateway.get("label") or start_gateway["ip"],
            "ip": start_gateway["ip"],
            "vendor": start_gateway.get("vendor", "cisco_ios"),
        },
    }

    # Phase 2 — MAC table walk
    async for event in _mac_walk(start_gateway, target_mac, username, password,
                                  enable_secret, neighbor_protocol):
        # Inject target IP into found event
        if event["type"] == "found" and target_ip:
            event["data"]["ip"] = target_ip
        yield event

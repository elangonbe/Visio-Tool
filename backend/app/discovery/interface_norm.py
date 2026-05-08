"""Normalize Cisco interface names into canonical short and long forms.

Handles the common Cisco/Aruba abbreviations:
    GigabitEthernet1/0/1   <->  Gi1/0/1
    TenGigabitEthernet1/1  <->  Te1/1
    FortyGigE1/1           <->  Fo1/1
    HundredGigE1/1         <->  Hu1/1
    Ethernet1/1            <->  Eth1/1   (NX-OS)
    FastEthernet0/1        <->  Fa0/1
    Port-channel10         <->  Po10
"""
import re

_LONG_TO_SHORT = [
    ("HundredGigE", "Hu"),
    ("FortyGigabitEthernet", "Fo"),
    ("FortyGigE", "Fo"),
    ("TwentyFiveGigE", "Twe"),
    ("TenGigabitEthernet", "Te"),
    ("GigabitEthernet", "Gi"),
    ("FastEthernet", "Fa"),
    ("Ethernet", "Eth"),
    ("Port-channel", "Po"),
    ("Loopback", "Lo"),
    ("Vlan", "Vl"),
    ("Tunnel", "Tu"),
    ("Management", "Mgmt"),
]

_SHORT_PATTERN = re.compile(r"^([A-Za-z]+)(.*)$")


def to_short(intf: str) -> str:
    """Convert any form to the short Cisco abbreviation."""
    if not intf:
        return intf
    intf = intf.strip()
    for long, short in _LONG_TO_SHORT:
        if intf.lower().startswith(long.lower()):
            return short + intf[len(long):]
    # already short or unknown — return as-is
    return intf


def to_long(intf: str) -> str:
    """Convert any short form back to the long form, if recognized."""
    if not intf:
        return intf
    intf = intf.strip()
    for long, short in _LONG_TO_SHORT:
        if intf.lower().startswith(short.lower()) and not intf.lower().startswith(long.lower()):
            # make sure the next char is a digit, otherwise it's something else
            rest = intf[len(short):]
            if rest and rest[0].isdigit():
                return long + rest
    return intf


def canonical(intf: str) -> str:
    """Return the canonical (short) form for use as a dedup key."""
    return to_short(intf).lower()

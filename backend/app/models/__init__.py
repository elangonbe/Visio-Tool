"""Core data models for devices, interfaces, links, and topology."""
from datetime import datetime
from enum import Enum
from typing import Literal, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class DeviceType(str, Enum):
    ROUTER = "router"
    L3_SWITCH = "l3_switch"
    L2_SWITCH = "l2_switch"
    WLC = "wlc"
    AP = "ap"
    FIREWALL = "firewall"
    PHONE = "phone"
    SERVER = "server"
    UNKNOWN = "unknown"


class Interface(BaseModel):
    name: str
    short_name: str
    status: Literal["up", "down", "admin-down", "unknown"] = "unknown"
    description: Optional[str] = None
    vlan: Optional[str] = None
    speed: Optional[str] = None
    duplex: Optional[str] = None
    ip_address: Optional[str] = None


class Device(BaseModel):
    id: str  # serial > hostname > mgmt_ip
    hostname: str
    mgmt_ip: str
    model: Optional[str] = None
    serial: Optional[str] = None
    os_version: Optional[str] = None
    device_type: DeviceType = DeviceType.UNKNOWN
    vendor: str = "unknown"
    interfaces: list[Interface] = Field(default_factory=list)
    discovered_via: Literal["seed", "cdp", "lldp"] = "seed"
    discovered_at: datetime = Field(default_factory=datetime.utcnow)


class Link(BaseModel):
    id: str
    src_device_id: str
    src_interface: str
    dst_device_id: str
    dst_interface: str
    discovery_protocol: Literal["cdp", "lldp", "both"] = "cdp"


class DiscoveryIssue(BaseModel):
    ip: str
    reason: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class Topology(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    name: str = "Untitled Topology"
    devices: list[Device] = Field(default_factory=list)
    links: list[Link] = Field(default_factory=list)
    issues: list[DiscoveryIssue] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Credentials(BaseModel):
    username: str
    password: str
    enable_secret: Optional[str] = None


class DiscoveryRequest(BaseModel):
    seeds: list[str]
    credentials: Credentials
    depth: int = Field(default=2, ge=1, le=5)
    protocol: Literal["ssh", "telnet", "auto"] = "auto"
    concurrency: int = Field(default=10, ge=1, le=50)
    device_type: str = "auto"

"""Generate draw.io (diagrams.net) XML from topology data.

The output is a standard mxGraph XML file that can be opened in draw.io
or imported into Confluence / VS Code Drawio extension.
"""
import html
import math
from xml.etree import ElementTree as ET

from app.models import Device, DeviceType, Link

_STYLE_MAP: dict[DeviceType, str] = {
    DeviceType.ROUTER:
        "shape=mxgraph.cisco.routers.router;fillColor=#dae8fc;strokeColor=#6c8ebf;",
    DeviceType.L3_SWITCH:
        "shape=mxgraph.cisco.switches.layer_3_switch;fillColor=#d5e8d4;strokeColor=#82b366;",
    DeviceType.L2_SWITCH:
        "shape=mxgraph.cisco.switches.workgroup_switch;fillColor=#d5e8d4;strokeColor=#82b366;",
    DeviceType.WLC:
        "shape=mxgraph.cisco.wireless.wireless_lan_controller;fillColor=#e1d5e7;strokeColor=#9673a6;",
    DeviceType.AP:
        "shape=mxgraph.cisco.wireless.access_point;fillColor=#fff2cc;strokeColor=#d6b656;",
    DeviceType.FIREWALL:
        "shape=mxgraph.cisco.firewalls.firewall;fillColor=#f8cecc;strokeColor=#b85450;",
    DeviceType.PHONE:
        "shape=mxgraph.cisco.ip_telephony.ip_phone;fillColor=#f5f5f5;strokeColor=#666666;",
    DeviceType.SERVER:
        "shape=mxgraph.cisco.servers.standard_server;fillColor=#f5f5f5;strokeColor=#666666;",
    DeviceType.UNKNOWN:
        "rounded=1;whiteSpace=wrap;fillColor=#f5f5f5;strokeColor=#666666;",
}

_SHAPE_W = 80
_SHAPE_H = 60
_PADDING_X = 40
_PADDING_Y = 80


def _auto_layout(devices: list[Device]) -> dict[str, tuple[int, int]]:
    tiers: dict[int, list[Device]] = {0: [], 1: [], 2: [], 3: []}
    for d in devices:
        if d.device_type in (DeviceType.ROUTER, DeviceType.FIREWALL):
            tiers[0].append(d)
        elif d.device_type == DeviceType.L3_SWITCH:
            tiers[1].append(d)
        elif d.device_type in (DeviceType.L2_SWITCH, DeviceType.WLC):
            tiers[2].append(d)
        else:
            tiers[3].append(d)

    positions: dict[str, tuple[int, int]] = {}
    row_h = _SHAPE_H + _PADDING_Y
    for tier, devs in tiers.items():
        if not devs:
            continue
        row_w = len(devs) * (_SHAPE_W + _PADDING_X) - _PADDING_X
        start_x = max(40, (1200 - row_w) // 2)
        y = 40 + tier * row_h
        for i, d in enumerate(devs):
            x = start_x + i * (_SHAPE_W + _PADDING_X)
            positions[d.id] = (x, y)
    return positions


def topology_to_drawio(devices: list[Device], links: list[Link]) -> bytes:
    positions = _auto_layout(devices)

    root = ET.Element("mxGraphModel")
    root.set("dx", "1422")
    root.set("dy", "762")
    root.set("grid", "1")
    root.set("gridSize", "10")
    root.set("connect", "1")
    root.set("tooltips", "1")
    root.set("arrows", "1")
    root.set("fold", "1")
    root.set("page", "1")
    root.set("pageScale", "1")
    root.set("pageWidth", "1654")
    root.set("pageHeight", "1169")
    root.set("math", "0")
    root.set("shadow", "0")

    mx_root = ET.SubElement(root, "root")
    ET.SubElement(mx_root, "mxCell", id="0")
    ET.SubElement(mx_root, "mxCell", id="1", parent="0")

    cell_id = 2
    device_cell_ids: dict[str, str] = {}

    for device in devices:
        x, y = positions.get(device.id, (40, 40))
        label_lines = [html.escape(device.hostname)]
        label_lines.append(html.escape(device.mgmt_ip))
        if device.model:
            label_lines.append(html.escape(device.model))
        label = "<br>".join(label_lines)

        style = _STYLE_MAP.get(device.device_type, _STYLE_MAP[DeviceType.UNKNOWN])
        cid = str(cell_id)
        cell_id += 1

        cell = ET.SubElement(mx_root, "mxCell")
        cell.set("id", cid)
        cell.set("value", label)
        cell.set("style", style)
        cell.set("vertex", "1")
        cell.set("parent", "1")

        geo = ET.SubElement(cell, "mxGeometry")
        geo.set("x", str(x))
        geo.set("y", str(y))
        geo.set("width", str(_SHAPE_W))
        geo.set("height", str(_SHAPE_H))
        geo.set("as", "geometry")

        device_cell_ids[device.id] = cid

    for link in links:
        src_cid = device_cell_ids.get(link.src_device_id)
        dst_cid = device_cell_ids.get(link.dst_device_id)
        if src_cid is None or dst_cid is None:
            continue

        label = f"{html.escape(link.src_interface)} ↔ {html.escape(link.dst_interface)}"
        cid = str(cell_id)
        cell_id += 1

        cell = ET.SubElement(mx_root, "mxCell")
        cell.set("id", cid)
        cell.set("value", label)
        cell.set("style", "edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;exitX=0.5;exitY=1;entryX=0.5;entryY=0;fontSize=8;")
        cell.set("edge", "1")
        cell.set("source", src_cid)
        cell.set("target", dst_cid)
        cell.set("parent", "1")
        ET.SubElement(cell, "mxGeometry", relative="1", **{"as": "geometry"})

    xml_bytes = ET.tostring(root, encoding="unicode")
    return f'<?xml version="1.0" encoding="UTF-8"?>\n{xml_bytes}'.encode("utf-8")

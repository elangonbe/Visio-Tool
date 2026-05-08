"""Generate a .vsdx (Visio) file from topology data.

.vsdx is a ZIP archive containing XML files following the Open Packaging
Convention. This module builds the archive from scratch — no template needed.

Visio internal units are INCHES. Coordinate system: origin = bottom-left of page.
"""
import io
import math
import zipfile
from typing import Any

from app.models import Device, DeviceType, Link

# ------------------------------------------------------------------
# Visio page dimensions (letter landscape, inches)
# ------------------------------------------------------------------
PAGE_W = 11.0
PAGE_H = 8.5

SHAPE_W = 1.8  # inches
SHAPE_H = 0.9

XMLNS_MAIN = "http://schemas.microsoft.com/office/visio/2012/main"
XMLNS_R    = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XMLNS_PKG  = "http://schemas.openxmlformats.org/package/2006/relationships"
XMLNS_CT   = "http://schemas.openxmlformats.org/package/2006/content-types"


# ------------------------------------------------------------------
# Colour palette (fill in Visio #RRGGBB as BGR order for some tools,
# but we use the standard HTML hex and let Visio interpret)
# ------------------------------------------------------------------
_FILL: dict[DeviceType, str] = {
    DeviceType.ROUTER:    "#DBEAFE",
    DeviceType.L3_SWITCH: "#CFFAFE",
    DeviceType.L2_SWITCH: "#D1FAE5",
    DeviceType.WLC:       "#EDE9FE",
    DeviceType.AP:        "#FEF3C7",
    DeviceType.FIREWALL:  "#FFE4E6",
    DeviceType.PHONE:     "#F1F5F9",
    DeviceType.SERVER:    "#F1F5F9",
    DeviceType.UNKNOWN:   "#F8FAFC",
}


# ------------------------------------------------------------------
# Layout: simple hierarchical grid in inches, Y flipped for Visio
# ------------------------------------------------------------------
def _layout(devices: list[Device]) -> dict[str, tuple[float, float]]:
    """Return {device_id: (pin_x, pin_y)} in Visio inches (bottom-left origin)."""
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

    row_h = SHAPE_H + 1.2
    margin_x = 0.8
    margin_y = 0.8
    positions: dict[str, tuple[float, float]] = {}

    for tier, devs in tiers.items():
        if not devs:
            continue
        total_w = len(devs) * (SHAPE_W + 0.6) - 0.6
        start_x = max(margin_x, (PAGE_W - total_w) / 2)
        # Visio Y: bottom of page = 0, so top row (tier 0) has highest Y
        y = PAGE_H - margin_y - tier * row_h - SHAPE_H / 2
        for i, d in enumerate(devs):
            x = start_x + i * (SHAPE_W + 0.6) + SHAPE_W / 2
            positions[d.id] = (x, y)

    # Any device not caught by the tier logic
    placed = set(positions)
    remaining = [d for d in devices if d.id not in placed]
    for i, d in enumerate(remaining):
        x = margin_x + (i % 5) * (SHAPE_W + 0.6) + SHAPE_W / 2
        y = 1.0 + (i // 5) * (SHAPE_H + 1.2)
        positions[d.id] = (x, y)

    return positions


# ------------------------------------------------------------------
# XML helpers
# ------------------------------------------------------------------
def _xml(*args: Any) -> str:
    return ''.join(str(a) for a in args)


def _ct_xml(parts: list[tuple[str, str]]) -> str:
    overrides = "".join(
        f'  <Override PartName="{name}" ContentType="{ct}"/>\n'
        for name, ct in parts
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<Types xmlns="{XMLNS_CT}">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="xml" ContentType="application/xml"/>\n'
        f'{overrides}'
        '</Types>'
    )


def _rels_xml(rels: list[tuple[str, str, str]]) -> str:
    items = "".join(
        f'  <Relationship Id="{rid}" Type="{rtype}" Target="{target}"/>\n'
        for rid, rtype, target in rels
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<Relationships xmlns="{XMLNS_PKG}">\n'
        f'{items}'
        '</Relationships>'
    )


# ------------------------------------------------------------------
# Page XML builder
# ------------------------------------------------------------------
def _page_xml(
    devices: list[Device],
    links: list[Link],
    positions: dict[str, tuple[float, float]],
) -> str:
    device_id_to_shape: dict[str, int] = {}
    shape_elems: list[str] = []
    conn_elems:  list[str] = []

    shape_id = 1
    for device in devices:
        if device.id not in positions:
            continue
        px, py = positions[device.id]
        fill = _FILL.get(device.device_type, "#F8FAFC")
        label_lines = [device.hostname, device.mgmt_ip]
        if device.model:
            label_lines.append(device.model)
        label_escaped = "\n".join(label_lines).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        device_id_to_shape[device.id] = shape_id
        shape_elems.append(
            f'  <Shape ID="{shape_id}" Type="Shape" LineStyle="0" FillStyle="0" TextStyle="0">\n'
            f'    <XForm>\n'
            f'      <PinX>{px:.4f}</PinX>\n'
            f'      <PinY>{py:.4f}</PinY>\n'
            f'      <Width>{SHAPE_W}</Width>\n'
            f'      <Height>{SHAPE_H}</Height>\n'
            f'      <LocPinX F="Width*0.5"/>\n'
            f'      <LocPinY F="Height*0.5"/>\n'
            f'    </XForm>\n'
            f'    <Fill>\n'
            f'      <FillForegnd>{fill}</FillForegnd>\n'
            f'      <FillBkgnd>{fill}</FillBkgnd>\n'
            f'    </Fill>\n'
            f'    <Char IX="0"><Size>0.1</Size></Char>\n'
            f'    <Text>{label_escaped}</Text>\n'
            f'  </Shape>\n'
        )
        shape_id += 1

    for link in links:
        src_sid = device_id_to_shape.get(link.src_device_id)
        dst_sid = device_id_to_shape.get(link.dst_device_id)
        if src_sid is None or dst_sid is None:
            continue

        src_pos = positions.get(link.src_device_id)
        dst_pos = positions.get(link.dst_device_id)
        if src_pos is None or dst_pos is None:
            continue

        conn_label = f"{link.src_interface} ↔ {link.dst_interface}"
        conn_label_escaped = conn_label.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        shape_elems.append(
            f'  <Shape ID="{shape_id}" Type="Edge" LineStyle="0" FillStyle="0" TextStyle="0">\n'
            f'    <XForm1D>\n'
            f'      <BeginX>{src_pos[0]:.4f}</BeginX>\n'
            f'      <BeginY>{src_pos[1]:.4f}</BeginY>\n'
            f'      <EndX>{dst_pos[0]:.4f}</EndX>\n'
            f'      <EndY>{dst_pos[1]:.4f}</EndY>\n'
            f'    </XForm1D>\n'
            f'    <Char IX="0"><Size>0.07</Size></Char>\n'
            f'    <Text>{conn_label_escaped}</Text>\n'
            f'  </Shape>\n'
        )
        conn_elems.append(
            f'  <Connect FromSheet="{shape_id}" FromCell="BeginX" ToSheet="{src_sid}" ToCell="PinX"/>\n'
            f'  <Connect FromSheet="{shape_id}" FromCell="EndX"   ToSheet="{dst_sid}" ToCell="PinX"/>\n'
        )
        shape_id += 1

    shapes_block  = "".join(shape_elems)
    connect_block = "".join(conn_elems)

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<PageContents xmlns="{XMLNS_MAIN}" xmlns:r="{XMLNS_R}" xml:space="preserve">\n'
        f'<Shapes>\n{shapes_block}</Shapes>\n'
        f'<Connects>\n{connect_block}</Connects>\n'
        '</PageContents>'
    )


# ------------------------------------------------------------------
# Public API
# ------------------------------------------------------------------
def topology_to_vsdx(devices: list[Device], links: list[Link]) -> bytes:
    """Return raw bytes of a valid .vsdx ZIP archive."""
    positions = _layout(devices)
    page_xml  = _page_xml(devices, links, positions)

    content_types = _ct_xml([
        ("/visio/document.xml",        "application/vnd.ms-visio.drawing.main+xml"),
        ("/visio/pages/pages.xml",     "application/vnd.ms-visio.pages+xml"),
        ("/visio/pages/page1.xml",     "application/vnd.ms-visio.page+xml"),
    ])

    root_rels = _rels_xml([
        ("rId1", "http://schemas.microsoft.com/visio/2010/relationships/document", "visio/document.xml"),
    ])

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<VisioDocument xmlns="{XMLNS_MAIN}" xmlns:r="{XMLNS_R}">\n'
        '  <DocumentProperties><Creator>NetTopo</Creator></DocumentProperties>\n'
        '  <Pages r:id="rId1"/>\n'
        '</VisioDocument>'
    )

    doc_rels = _rels_xml([
        ("rId1", "http://schemas.microsoft.com/visio/2010/relationships/pages", "pages/pages.xml"),
    ])

    pages_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<Pages xmlns="{XMLNS_MAIN}" xmlns:r="{XMLNS_R}" xml:space="preserve">\n'
        '  <Page ID="1" NameU="Network Topology" IsCustomNameU="1" IsCustomName="1">\n'
        f'    <PageSheet><PageProps>'
        f'<PageWidth>{PAGE_W}</PageWidth>'
        f'<PageHeight>{PAGE_H}</PageHeight>'
        f'</PageProps></PageSheet>\n'
        '    <Rel r:id="rId1"/>\n'
        '  </Page>\n'
        '</Pages>'
    )

    pages_rels = _rels_xml([
        ("rId1", "http://schemas.microsoft.com/visio/2010/relationships/page", "page1.xml"),
    ])

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml",           content_types)
        zf.writestr("_rels/.rels",                   root_rels)
        zf.writestr("visio/document.xml",            doc_xml)
        zf.writestr("visio/_rels/document.xml.rels", doc_rels)
        zf.writestr("visio/pages/pages.xml",         pages_xml)
        zf.writestr("visio/pages/_rels/pages.xml.rels", pages_rels)
        zf.writestr("visio/pages/page1.xml",         page_xml)
    return buf.getvalue()

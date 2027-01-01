#!/usr/bin/env python3
"""Make a printable HTML proof of the generated Word manuscript.

The proof is only a verification aid: it re-renders the DOCX body (paragraphs,
runs, tables, pictures and every OMML equation converted back to MathML with
Microsoft's own omml2mathml.xsl) on an A4 page with the SPIE margins, so that
pagination and typography can be inspected without opening Word.

    /usr/bin/python3 scripts/proof_docx.py            # writes paper/word/proof.html
"""
from __future__ import annotations

import base64
import sys
import zipfile
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
WORD = ROOT / "paper" / "word"
DOCX = WORD / (sys.argv[1] if len(sys.argv) > 1 else "IWACCE2027_agent_placement.docx")
OUT = WORD / (Path(DOCX).stem + "_proof.html")
OMML2MML = "/Applications/Microsoft Word.app/Contents/Resources/omml2mathml.xsl"

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
}
W = "{%s}" % NS["w"]
EMU_PER_CM = 360000.0


def twips(v):
    return float(v) / 20.0


class Proof:
    def __init__(self, path: Path):
        self.zip = zipfile.ZipFile(path)
        self.root = etree.fromstring(self.zip.read("word/document.xml"))
        rels = etree.fromstring(self.zip.read("word/_rels/document.xml.rels"))
        self.media = {}
        for rel in rels:
            self.media[rel.get("Id")] = rel.get("Target")
        self.xslt = etree.XSLT(etree.parse(OMML2MML))
        self.counter = 0

    # ---- inline -----------------------------------------------------------
    def mathml(self, el) -> str:
        out = str(self.xslt(el))
        out = out.split("?>", 1)[-1].strip()
        return '<span class="m">%s</span>' % out

    def image(self, el) -> str:
        blip = el.find(".//a:blip", NS)
        rid = blip.get("{%s}embed" % NS["r"])
        target = "word/" + self.media[rid].lstrip("/")
        data = self.zip.read(target)
        ext = el.find(".//wp:extent", NS)
        cx = int(ext.get("cx")) / EMU_PER_CM
        cy = int(ext.get("cy")) / EMU_PER_CM
        b64 = base64.b64encode(data).decode("ascii")
        return (
            '<img src="data:image/png;base64,%s" style="width:%.2fcm;height:%.2fcm"/>'
            % (b64, cx, cy)
        )

    def runs(self, pars) -> str:
        html = []
        for el in pars:
            tag = etree.QName(el).localname
            if tag == "pPr" or tag == "sectPr":
                continue
            if tag == "r":
                rpr = el.find("w:rPr", NS)
                style = []
                if rpr is not None:
                    if rpr.find("w:b", NS) is not None:
                        style.append("font-weight:700")
                    if rpr.find("w:i", NS) is not None:
                        style.append("font-style:italic")
                    sz = rpr.find("w:sz", NS)
                    if sz is not None:
                        style.append("font-size:%.1fpt" % (int(sz.get(W + "val")) / 2.0))
                    fonts = rpr.find("w:rFonts", NS)
                    if fonts is not None and "Courier" in (fonts.get(W + "ascii") or ""):
                        style.append('font-family:"Courier New",monospace')
                    va = rpr.find("w:vertAlign", NS)
                    if va is not None and va.get(W + "val") in ("superscript", "subscript"):
                        style.append(
                            "vertical-align:%s;font-size:70%%"
                            % ("super" if va.get(W + "val") == "superscript" else "sub")
                        )
                inner = []
                for ch in el:
                    ct = etree.QName(ch).localname
                    if ct == "t":
                        inner.append(_esc(ch.text or ""))
                    elif ct == "tab":
                        inner.append('<span style="display:inline-block;width:11.35pt"></span>')
                    elif ct == "br":
                        inner.append("<br/>")
                    elif ct == "drawing":
                        inner.append(self.image(ch))
                    elif ct == "lastRenderedPageBreak":
                        pass
                html.append(
                    '<span style="%s">%s</span>' % (";".join(style), "".join(inner))
                )
            elif tag == "oMath":
                html.append(self.mathml(el))
            elif tag == "hyperlink":
                html.append(self.runs(el))
        return "".join(html)

    # ---- block ------------------------------------------------------------
    def paragraph(self, p) -> str:
        ppr = p.find("w:pPr", NS)
        css = ["margin:0"]
        if ppr is not None:
            if ppr.find("w:keepNext", NS) is not None:
                css.append("break-after:avoid")
            if ppr.find("w:keepLines", NS) is not None:
                css.append("break-inside:avoid")
            sp = ppr.find("w:spacing", NS)
            if sp is not None:
                if sp.get(W + "before"):
                    css.append("margin-top:%.1fpt" % twips(sp.get(W + "before")))
                if sp.get(W + "after"):
                    css.append("margin-bottom:%.1fpt" % twips(sp.get(W + "after")))
                if sp.get(W + "line"):
                    css.append("line-height:%.1fpt" % twips(sp.get(W + "line")))
            ind = ppr.find("w:ind", NS)
            if ind is not None:
                if ind.get(W + "left"):
                    css.append("margin-left:%.1fpt" % twips(ind.get(W + "left")))
                if ind.get(W + "right"):
                    css.append("margin-right:%.1fpt" % twips(ind.get(W + "right")))
                if ind.get(W + "hanging"):
                    css.append("text-indent:-%.1fpt" % twips(ind.get(W + "hanging")))
            jc = ppr.find("w:jc", NS)
            if jc is not None:
                css.append(
                    "text-align:%s"
                    % {"both": "justify", "center": "center", "right": "right"}.get(
                        jc.get(W + "val"), "left"
                    )
                )
        inner = self.runs(list(p))
        if p.find(".//w:tab", NS) is not None:
            # equation line: centre the formula, number flush right
            body = inner.replace(
                '<span style="display:inline-block;width:11.35pt"></span>', ""
            )
            return (
                '<div class="eq" style="%s;position:relative;text-align:center">%s</div>'
                % (";".join(css), body)
            )
        if not inner.strip():
            return '<div style="%s">&nbsp;</div>' % ";".join(css)
        return '<div style="%s">%s</div>' % (";".join(css), inner)

    def cell(self, tc) -> str:
        tcpr = tc.find("w:tcPr", NS)
        width = None
        css = ["padding:0.5pt 2.25pt", "vertical-align:middle"]
        if tcpr is not None:
            w = tcpr.find("w:tcW", NS)
            if w is not None:
                width = int(w.get(W + "w"))
            bd = tcpr.find("w:tcBorders", NS)
            if bd is not None:
                for side in bd:
                    side_name = etree.QName(side).localname
                    if side.get(W + "val") in ("single", "double"):
                        sz = int(side.get(W + "sz") or 4) / 8.0
                        css.append(
                            "border-%s:%.2fpt solid #000" % (side_name, sz)
                        )
            va = tcpr.find("w:vAlign", NS)
            if va is not None:
                css.append("vertical-align:%s" % {"center": "middle"}.get(va.get(W + "val"), "top"))
        content = "".join(self.paragraph(p) for p in tc.findall("w:p", NS))
        style = ";".join(css)
        wattr = ' width="%d"' % width if width else ""
        return "<td%s style=\"%s\">%s</td>" % (wattr, style, content)

    def table(self, tbl) -> str:
        grid = [int(g.get(W + "w")) for g in tbl.findall("w:tblGrid/w:gridCol", NS)]
        total = sum(grid)
        cols = "".join('<col style="width:%.1fpt"/>' % twips(g) for g in grid)
        rows = []
        for tr in tbl.findall("w:tr", NS):
            cells = "".join(self.cell(tc) for tc in tr.findall("w:tc", NS))
            rows.append("<tr>%s</tr>" % cells)
        return (
            '<table style="border-collapse:collapse;table-layout:fixed;width:%.1fpt;'
            'margin:0 auto"><colgroup>%s</colgroup>%s</table>' % (twips(total), cols, "".join(rows))
        )

    def body(self) -> str:
        body = self.root.find("w:body", NS)
        out = []
        for el in body:
            tag = etree.QName(el).localname
            if tag == "p":
                out.append(self.paragraph(el))
            elif tag == "tbl":
                out.append(self.table(el))
        return "\n".join(out)


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


CSS = """
@page { size: A4; margin: 2.54cm 1.925cm 4.94cm 1.925cm; }
html, body { margin:0; padding:0; }
body { font-family: "Times New Roman", serif; font-size: 10pt; color:#000;
       -webkit-print-color-adjust: exact; print-color-adjust: exact; }
div { line-height: normal; }
span.m { display:inline-block; }
math { font-family: "Cambria Math", "STIX Two Math", "Times New Roman", serif; }
.eq span.m { display:inline; }
"""


def main():
    if not DOCX.exists():
        sys.exit("missing %s (run scripts/build_docx.py first)" % DOCX)
    proof = Proof(DOCX)
    html = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<title>proof</title><style>%s</style></head><body>%s</body></html>"
        % (CSS, proof.body())
    )
    OUT.write_text(html, encoding="utf-8")
    print("wrote %s (%.1f kB)" % (OUT, len(html) / 1024.0))


if __name__ == "__main__":
    main()

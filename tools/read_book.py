import re
from xml.etree import ElementTree as E
from zipfile import ZipFile


def rich(c):
    return "".join(n.text or "" for n in c.findall(".//{*}t"))


def read(p):
    with ZipFile(p) as z:
        ss = [rich(i) for i in E.fromstring(z.read("xl/sharedStrings.xml"))]
        wb = E.fromstring(z.read("xl/workbook.xml"))
        rel = {
            n.get("Id"): n.get("Target") for n in E.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        }
        for s in wb.find("{*}sheets"):
            part = rel[
                s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            ]
            sh = E.fromstring(z.read("xl/" + part))
            rows = []
            for row in sh.find("{*}sheetData"):
                data = {"n": int(row.get("r"))}
                if row.get("hidden") == "1":
                    data["hide"] = 1
                for c in row.findall("{*}c"):
                    k = re.sub(r"\d", "", c.get("r"))
                    t = c.get("t")
                    v = c.findtext("{*}v")
                    if t == "s":
                        v = ss[int(v)]
                    if t == "inlineStr":
                        v = rich(c)
                    if v and t in [None, "n"]:
                        v = float(v)
                        v = int(v) if v.is_integer() else v
                    if v is not None and v != "":
                        data[k] = v
                    if c.find("{*}f") is not None:
                        data["_" + k] = c.findtext("{*}f")
                if len(data) > 1:
                    rows.append(data)
            yield dict(
                name=s.get("name"),
                rows=rows,
                merges=[m.get("ref") for m in sh.findall(".//{*}mergeCell")],
            )

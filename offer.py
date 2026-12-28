import os
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from config import ROOT
from letter import letterhead

for nm, f in [("AR", "arial.ttf"), ("AB", "arialbd.ttf")]:
    pm.registerFont(TTFont(nm, str(Path(os.environ["WINDIR"]) / "Fonts" / f)))
pm.registerFontFamily("AR", normal="AR", bold="AB")


def money(n):
    return f"{Decimal(str(n)) / 100:,.2f}".replace(",", " ").replace(".", ",")


def plain(x):
    return f"{x:,g}".replace(",", " ").replace(".", ",")


def dt(s):
    return date.fromisoformat(s).strftime("%d.%m.%Y")


def make_pdf(d, path, root=ROOT):
    w, h = A4
    mar = 36
    wide = w - 2 * (mar + 6)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        topMargin=111,
        bottomMargin=56,
        leftMargin=mar,
        rightMargin=mar,
        title="Коммерческое предложение " + d["num"],
        author=d["seller"],
    )

    def t(s, sz=10, b=False, align=0, lead=None):
        return Paragraph(
            escape(str(s)).replace("\n", "<br/>"),
            ParagraphStyle(
                "p",
                fontName="AB" if b else "AR",
                fontSize=sz,
                leading=lead or sz * 1.28,
                alignment=align,
                splitLongWords=1,
            ),
        )

    left = 42

    def frame(c, document):
        c.saveState()
        letterhead(c, root)
        c.setFont("AB" if d["test"] else "AR", 9.5)
        c.drawRightString(
            w - left, h - 102, "ТЕСТОВЫЙ ПРИМЕР. КЛИЕНТ ВЫМЫШЛЕН" if d["test"] else ""
        )
        c.setFont("AR", 9.5)
        c.drawString(left, h - 102, "Исх. № " + d["num"] + " от " + dt(d["date"]))
        c.setLineWidth(0.55)
        c.line(left, 43, w - left, 43)
        c.setFont("AR", 9)
        c.drawString(
            left, 27, d["num"] + "     " + dt(d["date"]) + "     Редакция " + str(d["rev"])
        )
        c.drawRightString(w - left, 27, "Страница " + str(c.getPageNumber()))
        c.restoreState()

    def kv(pairs):
        data = [[t(a, 10, True), t(b, 10)] for a, b in pairs if b]
        tab = Table(data, colWidths=[121, wide - 121])
        tab.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
                ]
            )
        )
        return tab

    def gap(n=10):
        return Spacer(1, n)

    def title(s):
        return t(s, 13, True)

    def rule():
        return HRFlowable(width="100%", thickness=0.7, color=colors.black)

    issue = date.fromisoformat(d["date"])
    valid = (issue + timedelta(days=int(d["days"]))).strftime("%d.%m.%Y") if d.get("days") else ""
    stamp = "Действует до " + valid if valid else ""
    story = [
        t("Коммерческое предложение", 20, True),
        gap(4),
        t(stamp, 10.5),
        gap(9),
        kv(
            [
                ("Заказчик", d["company"] + (", г. " + d["city"] if d.get("city") else "")),
                ("Контактное лицо", d.get("contact")),
                ("ИНН / БИН", d.get("inn")),
                ("Поставщик", d["seller"]),
            ]
        ),
        gap(16),
        title(d["subject"]),
        gap(9),
    ]
    head = ["№", "Наименование и артикул", "Ед.", "Кол-во", "Цена, руб.", "Сумма, руб."]
    tbl = [[t(s, 9.5, True, 1) for s in head]]
    for i, x in enumerate(d["lines"], 1):
        name = [t(x["name"], 10, True)]
        if x["sku"]:
            name.extend([gap(2), t("Арт. " + x["sku"], 9.5)])
        if x["info"]:
            name.append(t(x["info"], 9.5))
        tbl.append(
            [
                t(i, 10, False, 1),
                name,
                t(x["unit"], 9, False, 1),
                t(x["qty"], 10, False, 2),
                t(money(x["price"]), 10, False, 2),
                t(money(x["subtotal"]), 10, False, 2),
            ]
        )
    r = d.get("freight")
    sums = (
        [
            ("Стоимость мебели с НДС 22%", d["goods"]),
            ("Доставка, " + r["carrier"], r["amount"]),
            ("Итого с доставкой, руб.", d["total"]),
        ]
        if r
        else [("Итого с НДС 22%, руб.", d["goods"])]
    )
    st = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.45, colors.black),
        ("BOX", (0, 0), (-1, -1), 1, colors.black),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
    ]
    split = len(tbl) - 1
    for label, amount in sums:
        last = label.startswith("Итого")
        st.append(("SPAN", (0, len(tbl)), (4, len(tbl))))
        tbl.append(
            [
                t(label, 11 if last else 10, last, 2),
                "",
                "",
                "",
                "",
                t(money(amount), 11 if last else 10, last, 2),
            ]
        )
    st.extend(
        [
            ("NOSPLIT", (0, split), (-1, -1)),
            ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
            ("TOPPADDING", (0, 0), (-1, -1), 6.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]
    )
    data = Table(tbl, colWidths=[25, wide - 286, 40, 45, 79, 97], repeatRows=1)
    data.setStyle(TableStyle(st))
    story.append(data)
    if r:
        lead = (
            r["carrier"]
            + (" " + r["tariff"] if r.get("tariff") else "")
            + ". "
            + r["route"]
            + ". "
            + r["scheme"]
            + "."
        )
        if r.get("days"):
            lead += " Ориентировочный срок в пути — " + str(r["days"]) + " сут."
        detail = f"{r['count']} мест, {plain(r['kg'])} кг, {plain(r['volume'])} м³."
        if d.get("pack") == "NOMAD":
            detail += " В каждой коробке одна двухместная парта и два стула."
        if len(r["boxes"]) == 1:
            box = r["boxes"][0]
            detail += f" Размер места {box['length']} × {box['width']} × {box['height']} мм, масса {plain(box['kg'])} кг."
        freight_rows = [("Маршрут", lead), ("Груз", detail)]
        if d.get("pack") == "NOMAD":
            freight_rows.append(
                (
                    "За комплект",
                    f"{money(d['goods'] / r['count'])} руб. за мебель и {money(r['amount'] / r['count'])} руб. за доставку. Всего {money(d['total'] / r['count'])} руб.",
                )
            )
        note = "Расчёт на " + dt(r["rated"]) + ". Стоимость уточняется при приёмке груза."
        if r["scheme"] == "Терминал — терминал":
            note += " Забор и доставка до адреса не включены."
        story.append(
            KeepTogether(
                [gap(17), title("Доставка"), gap(4), kv(freight_rows), gap(4), t(note, 9.5)]
            )
        )
    terms = [
        ("Оплата", d.get("pay")),
        ("Готовность", d.get("term")),
        ("Передача товара", d.get("delivery")),
        ("Гарантия", d.get("warranty")),
        ("Примечание", d.get("comment")),
    ]
    if any(v for k, v in terms):
        story.append(KeepTogether([gap(16), title("Условия поставки"), gap(4), kv(terms)]))
    story.append(
        KeepTogether(
            [
                gap(17),
                rule(),
                gap(8),
                t("   ".join(filter(None, [d["seller"], d.get("sellercontact")])), 10.5, True),
                gap(3),
                t(d["reply"], 10),
            ]
            + ([gap(3), t(d["details"])] if d.get("details") else [])
        )
    )
    doc.build(story, onFirstPage=frame, onLaterPages=frame)

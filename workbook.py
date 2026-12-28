"""Windows runtime. Fill a new copy of the packaged form in an isolated Excel process."""

from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pythoncom
import win32com.client

from config import HERE

TEMPLATE = HERE / "assets" / "template.xlsx"
FIELDS = dict(
    zip(
        (6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 23, 24, 25, 26),
        "company contact phone email inn city subject need date days pay term delivery warranty comment seller sellercontact reply details".split(),
    )
)


@contextmanager
def template():
    # A user's order is never opened through COM, only the shipped layout.
    pythoncom.CoInitialize()
    excel = book = None
    try:
        excel = win32com.client.DispatchEx("Excel.Application")
        excel.Visible = False
        excel.DisplayAlerts = False
        excel.EnableEvents = False
        excel.AutomationSecurity = 3
        book = excel.Workbooks.Open(
            str(TEMPLATE),
            UpdateLinks=0,
            ReadOnly=True,
            IgnoreReadOnlyRecommended=True,
            AddToMru=False,
        )
        excel.Calculation = -4135  # xlCalculationManual
        yield excel, book
    finally:
        try:
            if book is not None:
                book.Close(False)
        finally:
            try:
                if excel is not None:
                    excel.Quit()
            finally:
                pythoncom.CoUninitialize()


def text(value):
    # Explicit Excel text, even for contacts with +, numeric SKU and values starting with '='.
    return "'" + str(value) if value not in (None, "") else None


def serial(iso):
    return (date.fromisoformat(iso) - date(1899, 12, 30)).days if iso else None


def fill_catalog(sheet, products):
    table = sheet.ListObjects(1)
    bottom = len(products) + 1
    table.DataBodyRange.ClearContents()
    table.Resize(sheet.Range(f"A1:J{bottom}"))
    data = []
    for item in products:
        row = [
            item["key"],
            item["sku"],
            item["name"],
            item["info"],
            item["price"] / 100,
            item["unit"],
            "Уточнить" if item["blocked"] else "Доступно",
            item["note"],
            item["kind"] + "\n" + item["sheet"].strip(),
            item["ref"],
        ]
        data.append(tuple(v if i == 4 else text(v) for i, v in enumerate(row)))
    body = sheet.Range(f"A2:J{bottom}")
    body.Value2 = tuple(data)
    body.WrapText = True
    body.Borders.LineStyle = 1
    body.Borders.Weight = 2
    for edge in (7, 8, 9, 10):
        body.Borders(edge).Weight = -4138
    body.Rows.AutoFit()


def fill_form(sheet, d, books, demo):
    sheet.Range("C31").Value2 = text("Пример" if d.get("test", demo) else "Рабочее КП")
    sheet.Range("D3").Value2 = text(
        "Демонстрационные цены. Только для проверки." if demo else "Клиенту передавайте только PDF."
    )
    sheet.Range("B33").Value2 = text("Каталог" if len(books) == 1 else "Основной прайс")
    sheet.Range("B34").Value2 = text("Дополнительный прайс" if len(books) > 1 else "")
    for i in (0, 1):
        sheet.Range("C" + str(33 + i)).Value2 = text(books[i] if i < len(books) else "")
    if d:
        sheet.Range("C3").Value2 = text(f"{d['num']}   Редакция {d['rev']}")
    defaults = (
        {
            "seller": "Демо-поставщик",
            "sellercontact": "Технический отдел",
            "reply": "sales@troya.example",
        }
        if demo
        else {"sellercontact": "Технический отдел"}
    )
    for row, key in FIELDS.items():
        v = d.get(key, defaults.get(key, ""))
        field = sheet.Range("C" + str(row))
        field.Value2 = serial(v) if key == "date" else (v or None) if key == "days" else text(v)
    sheet.Range("B6:D26").Rows.AutoFit()


def fill_freight(sheet, d, pack):
    if pack:
        keys = list(pack["parts"])
        sheet.Range("B35").Value2 = text(keys[0])
        sheet.Range("B36").Value2 = text(keys[1])
        sheet.Range("D35:G35").Value2 = (tuple(pack["dims"]),)
    else:
        sheet.Range("B35:G36").ClearContents()
        sheet.Range("B33").Value2 = text("Комплект не задан. Выберите упаковку «Вручную».")
        sheet.Range("B37").Value2 = text(
            "Укажите количество, габариты и массу по каждому типу места."
        )
        sheet.Range("D9").Value2 = text("Используйте режим «Вручную» и заполните строки 17–26.")
        sheet.Range("C9").Validation.Delete()
        sheet.Range("C9").Validation.Add(3, 1, 1, "Вручную")
    if not d:
        return
    rate = d.get("freight") or {}
    for i, key in enumerate(("transport", "origin", "destination", "scheme", "pack"), 5):
        if d.get(key):
            sheet.Range("C" + str(i)).Value2 = text(d[key])
    if not rate:
        return
    sheet.Range("C10").Value2 = text(rate["carrier"])
    sheet.Range("C11").Value2 = rate["amount"] / 100
    sheet.Range("C12").Value2 = text(rate["days"])
    sheet.Range("C13").Value2 = serial(rate["rated"])
    if d.get("manual"):
        sheet.Range("C17:G" + str(16 + len(d["manual"]))).Value2 = tuple(
            tuple(row) for row in d["manual"]
        )
    if d["transport"] != "Тариф вручную":
        # Snapshot guards prevent reusing a previous automatic tariff for a changed shipment.
        checks = []
        for addr in ["C" + str(i) for i in range(5, 14)] + [
            col + str(i) for i in range(17, 27) for col in "CDEFG"
        ]:
            val = sheet.Range(addr).Value2
            literal = (
                '""'
                if val is None
                else ('"' + val.replace('"', '""') + '"' if isinstance(val, str) else str(val))
            )
            checks.append(addr + "=" + literal)
        checks.extend(["C27=" + str(rate["count"]), "'Позиции'!E5=" + str(d["goods"] / 100)])
        if d["pack"] == "NOMAD":
            checks.extend(col + "16=" + str(val) for col, val in zip("DEFG", pack["dims"]))
        field = sheet.Range("C29")
        field.Formula = field.Formula.replace("IF(FALSE,", "IF(AND(" + ",".join(checks) + "),")
    services = rate.get("services", {})
    if services:
        sheet.Range("B39:C42").Value2 = (
            ("Услуги ПЭК", "Цена, руб."),
            *[
                (label, services.get(key, 0) / 100)
                for label, key in [
                    ("Перевозка", "auto"),
                    ("Забор", "take"),
                    ("До адреса", "deliver"),
                ]
            ],
        )
        sheet.Range("B39:C42").Borders.LineStyle = 1
        sheet.Range("C40:C42").NumberFormat = sheet.Range("C11").NumberFormat
        sheet.Range("B39:C39").Font.Bold = True


def save_workbook(path, d, products, books, pack, demo, root):
    path = Path(path).resolve()
    if path.exists():
        raise FileExistsError(path)
    with TemporaryDirectory(dir=path.parent) as temp:
        temp_file = Path(temp) / "result.xlsx"
        with template() as (excel, book):
            form, lines, delivery, cat, preview = [book.Worksheets(i) for i in range(1, 6)]
            fill_catalog(cat, products)
            fill_form(form, d, books, demo)
            if d:
                rows = tuple((text(p["key"]), p["qty"]) for p in d["lines"])
                lines.Range("B7:C" + str(6 + len(rows))).Value2 = rows
                if len(rows) < 80:
                    preview.Rows(f"{10 + len(rows)}:89").Hidden = True
            fill_freight(delivery, d, pack)
            header = root / "header.png"
            if header.is_file():
                preview.Range("B2:F2").ClearContents()
                banner = preview.Range("B2:F2")
                banner.RowHeight = 78
                logo = preview.Shapes.AddPicture(
                    str(header), False, True, banner.Left, banner.Top, -1, -1
                )
                logo.LockAspectRatio = True
                logo.Width = min(banner.Width, logo.Width * 76 / logo.Height)
                logo.Left = banner.Left + (banner.Width - logo.Width) / 2
            excel.Calculation = -4105  # xlCalculationAutomatic
            excel.CalculateFull()
            if d:
                value = form.Range("C30").Value2
                if not isinstance(value, (float, int)) or round(value * 100) != d["total"]:
                    raise ValueError(
                        f"Итоги Excel и базы расходятся. Проверьте позиции и доставку. Excel {value}, база {d['total'] / 100}."
                    )
                lines.Range("B7:J" + str(6 + len(rows))).Rows.AutoFit()
                preview.Range("B10:F" + str(9 + len(rows))).Rows.AutoFit()
            form.Activate()
            book.SaveAs(str(temp_file), FileFormat=51, AddToMru=False)
        with ZipFile(temp_file) as z:
            for i in range(1, 6):
                tree = ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml"))
                errors = [c.get("r") for c in tree.findall(".//{*}c") if c.get("t") == "e"]
                if errors:
                    raise ValueError(f"В книге остались ошибки на листе {i}, {errors[:5]}")
        temp_file.rename(path)

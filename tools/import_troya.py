"""Read the two TROYA price lists without Excel, keeping source coordinates and original text."""

import argparse
import collections
import hashlib
import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from read_book import read

parser = argparse.ArgumentParser(
    description="Импорт двух книг известной разметки в новый локальный JSON"
)
parser.add_argument("main", type=Path)
parser.add_argument("extra", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
if args.output.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
    parser.error("Выберите место вне папки исходного кода.")
if not __debug__:
    parser.error("Запускайте без флага -O.")
books = [args.main, args.extra]
m, s = [list(read(p)) for p in books]
if len(m) < 6 or len(s) != 10:
    parser.error("Другая структура листов. Используйте CSV.")


def clean(v):
    return " ".join(str(v or "").split())


def dims(v):
    return re.sub(r"(?<=\d)\s*[*хx×]\s*h?(?=\d)", " × ", clean(v)).replace("хh", " × ")


def coins(price):
    return int((Decimal(str(price)) * 100).quantize(1, rounding=ROUND_HALF_UP))


products = []
hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in books]


def add(
    main,
    idx,
    row,
    sku,
    name,
    dim,
    price,
    desc,
    *,
    retail=None,
    group="",
    note="",
    block=False,
    end=None,
    ref="",
    original="",
    unit="шт.",
    links=(),
):
    t = (m if main else s)[idx]
    n = row["n"]
    assert isinstance(price, (float, int)) and price > 0, (t["name"], n, price)
    assert clean(name)
    data = dict(
        book=books[0 if main else 1].name,
        kind="Основной" if main else "Дополнительный",
        sheet=t["name"],
        row=n,
        end=end or n,
        ref=ref,
        sku=clean(sku),
        rawsku=original or sku,
        group=group,
        name=clean(name),
        dim=dims(dim),
        price=coins(price),
        rawprice=price,
        retail=retail,
        unit=unit,
        description=clean(desc),
        note=note,
        blocked=block,
        links=list(dict.fromkeys(x for x in links if str(x).startswith("https://"))),
    )
    products.append(data)


def byrow(t):
    return {r["n"]: r for r in t["rows"]}


def makemain():
    chairs = {
        18: "Стул ученический SMARTY",
        19: "Стул ученический NOMAD V",
        20: "Стул ученический SMARTY",
        21: "Стул ученический NOMAD",
        22: "Стул ученический SMARTY",
        23: "Стул офисный",
        24: "Стул AURA L",
        25: "Стул AURA",
        26: "Стул AURA G на колёсах",
        27: "Пуф из искусственного войлока",
    }
    cupboards = {
        18: "Комплект шкафов SMARTY",
        21: "Стеллаж модульный Tengri",
        24: "Шкаф MUSIC для музыкальных инструментов",
        26: "Шкаф Leader",
        29: "Стеллаж Transform",
        32: "Шкаф модульный Teamwork",
        35: "Шкаф модульный Multicab",
        38: "Шкаф-локер металлический, 4 места",
    }
    tables = {
        51: "Стол учителя с тумбой, кромка ПВХ",
        52: "Стол учителя с тумбой, кромка ПУ",
        53: "Стол учителя Music",
        55: "Парта двухместная MUSIC",
        57: "Стол учителя New Line",
        58: "Парта одноместная New Line",
        59: "Парта двухместная New Line",
        60: "Стол учителя Keremet",
        61: "Парта двухместная Keremet",
        62: "Стол мобильный FLEXY, кромка ПВХ",
        63: "Стол мобильный FLEXY, кромка ПУ",
        64: "Стол модульный Teamwork",
        65: "Стол модульный «Волна»",
    }
    for idx in (2, 3, 4, 5):
        for r in m[idx]["rows"]:
            n = r["n"]
            pc = "G" if idx == 4 else "F"
            rr = "F" if idx == 4 else "E"
            if not isinstance(r.get(pc), (int, float)):
                continue
            raw = r["C"].strip() if idx != 5 else ""
            name, dim, desc = "", "", r["C" if idx == 5 else "B"]
            block = False
            info = []
            if idx == 2:
                if n < 51:
                    fam = next(
                        (
                            v
                            for v in ["NOMAD V", "NOMAD", "SMARTY PLUS", "SMARTY KEY", "SMARTY"]
                            if v in desc
                        ),
                        "",
                    )
                    size = "двухместная" if n <= 32 else "одноместная"
                    name = clean("Парта " + fam + " " + size)
                    if "углом наклона" in desc:
                        name += ", с наклоном"
                    name += ", кромка " + ("ПУ" if "полиуретан" in desc.lower() else "ПВХ")
                    if fam == "SMARTY PLUS":
                        name += ", без сетки" if n in (19, 20, 37, 38) else ", с сеткой"
                    dim = "1200*500" if n <= 32 else "600*500"
                else:
                    name = tables[n]
                    dim = re.search(r"\d{3,4}\s*[*х]\s*\d{3,4}\s*[*х]\s*\d{3,4}", desc)[0]
                if n in (25, 26):
                    info.append("В артикуле группа 3-5, в графе D указана 5-7. Уточните группу.")
                    block = True
                if n in (46, 48):
                    info.append("Цена округлена до копеек за штуку.")
            if idx == 3:
                name = chairs[n]
                if n == 26:
                    info.append("Ростовая группа в описании 5-7, в артикуле 6.")
                    block = True
            if idx == 4:
                name = cupboards[n]
                dim = re.search(r"\d{3,4}(?:-\d{3,4})?\s*[*х]\s*\d{3,4}\s*[*х]\s*\d{3,4}", desc)[0]
            if idx == 5:
                name = r["A"]
                dim = r["D"]
            for art in re.split(r"\n+| {2,}(?=П)", raw):
                art = clean(art)
                group = ""
                if idx in (2, 3):
                    match = re.search(r"(\d-\d|(?<= )6)(?:,? ?с)?$", art)
                    group = match[1] if match else clean(r.get("D"))
                add(
                    True,
                    idx,
                    r,
                    art,
                    name,
                    dim,
                    r[pc],
                    desc,
                    retail=r[rr],
                    group=group,
                    note=" ".join(info),
                    block=block,
                    ref=pc + str(n),
                    original=raw,
                    unit="компл." if idx == 4 and n == 18 else "шт.",
                    links=[r.get(k, "") for k in "GHI"],
                )


def makeschool():
    for idx, t in enumerate(s):
        rows = byrow(t)
        if idx in [0, 1, 5, 7, 8, 9]:
            label, size, value, code, pc, desc = (
                ("C", "D", "E", "F", "H", "I")
                if idx == 0
                else ("B", "C", "D", "E", "G" if idx == 1 else "F", "H" if idx == 1 else "G")
            )
            for n, r in rows.items():
                if r.get(size) != "Ш":
                    continue
                group = [rows[n + i] for i in range(3)]
                assert [x[size] for x in group] == list("ШГВ")
                sku = next((clean(x.get(code)) for x in group if clean(x.get(code))), "")
                pr = [x for x in group if x.get(pc)]
                assert len(pr) == 1, (idx, n, pr)
                name = clean(r.get(label))
                descval = r.get(desc, "")
                dim = "*".join(clean(x.get(value)) for x in group)
                info = []
                block = False
                if not all(clean(x.get(value)) for x in group):
                    dim = ""
                    info.append("В прайсе нет полного размера.")
                if idx == 0:
                    name = (
                        name.replace("открыйтый", "открытый")
                        .replace("Встака", "Вставка")
                        .replace("серидина", "середина")
                    )
                    if n == 186:
                        info.append("Для модуля 2х2 указана ширина 1200 мм. Проверьте размер.")
                        block = True
                    if n == 1296:
                        info.append("В прайсе два названия. Открытый или комбо.")
                        block = True
                    if n == 1059:
                        info.append("Сверьте описание изделия.")
                        block = True
                    if n < 1494:
                        name = name.replace("Модуль ", "Модуль Elementary ", 1)
                    if n >= 1561:
                        name = name.replace("Модуль", "Накладной цветной модуль")
                if idx == 1:
                    info.append("На листе нет заголовка цены и НДС. Уточните условия.")
                    block = True
                if idx == 5:
                    if r.get("hide"):
                        info.append("Строка скрыта в прайсе. Уточните актуальность.")
                        block = True
                    if "Balance" in name:
                        name = "Парта " + name
                    name = (
                        name.replace("коретка", "Каретка")
                        .replace("ИОНИК это!", "Парта ИОНИК")
                        .replace("груп. работ", "групповых работ")
                        .replace("груп. Работ", "групповых работ")
                    )
                if idx == 7 and not name:
                    name = "Элемент подиума №" + ("1" if n == 41 else "2")
                    info.append("Нет отдельного названия. Уточните состав подиума.")
                    block = True
                if idx == 9:
                    name = "Подвесная акустическая панель"
                    dim = ""
                    info.append("Порядок габаритов в наименовании и графе размеров различается.")
                    descval = r[label] + " " + descval
                if not name:
                    raise ValueError((idx, n))
                add(
                    False,
                    idx,
                    r,
                    sku,
                    name[0].upper() + name[1:],
                    dim,
                    pr[0][pc],
                    descval,
                    note=" ".join(info),
                    block=block,
                    end=n + 2,
                    ref=pc + str(pr[0]["n"]),
                )
        else:
            pc = {2: "D", 3: "G", 4: "F", 6: "G"}[idx]
            for n, r in rows.items():
                if not isinstance(r.get(pc), (float, int)):
                    continue
                info = ""
                block = False
                sku = ""
                dim = ""
                if idx in (3, 6):
                    name = r.get("B", "Шкаф для одежды с цветной вставкой")
                    desc = r["E"]
                    dim = r["F"]
                    sku = clean(r["C"])
                    if n == 9 and idx == 3:
                        info = "Два кода и одна цена. Уточните комплект."
                        block = True
                        sku = "Г-Smz + Вт-Sm"
                if idx == 2:
                    name = clean(r["A"])
                    desc = r["B"]
                    dim = re.search(r"\d+\*\d+\*\d+", name)[0]
                    name = (
                        name.replace(dim, "")
                        .replace("Стол", "стол")
                        .replace("на 4 человек", "на 4 места")
                        .replace("на 6 человек", "на 6 мест")
                    )
                if idx == 4:
                    name = (
                        clean(r["B"])
                        .replace("cтул", "Стул")
                        .replace("столы для швейных машинок", "Стол для швейной машины")
                    )
                    dim = r.get("E", "")
                    desc = r["D"]
                add(
                    False,
                    idx,
                    r,
                    sku,
                    name[0].upper() + name[1:],
                    dim,
                    r[pc],
                    desc,
                    note=info,
                    block=block,
                    ref=pc + str(n),
                    original=r.get("C", "") if idx in (3, 6) else "",
                )


makemain()
makeschool()
dups = collections.Counter(x["sku"].upper() for x in products if x["sku"])
for p in products:
    sku = p["sku"]
    isdup = dups[sku.upper()] > 1
    key = sku
    if isdup or not sku:
        k = (
            ("О" if p["kind"] == "Основной" else "Д")
            + str(
                next(
                    i + 1
                    for i, t in enumerate(m if p["kind"] == "Основной" else s)
                    if t["name"] == p["sheet"]
                )
            )
            + "-"
            + str(p["row"])
        )
        key = (sku + " [" + k + "]") if isdup else "[" + k + "]"
        p["note"] = clean(("Есть варианты. " if isdup else "Без артикула. ") + p["note"])
    p["key"] = key
    p["info"] = ". ".join(
        filter(
            None,
            [
                p["dim"] + " мм" if p["dim"] else "",
                "Ростовая группа " + p["group"] if p["group"] else "",
            ],
        )
    )
    if p["blocked"]:
        p["note"] = "Уточнить. " + p["note"]
assert len({x["key"].upper() for x in products}) == len(products)
with args.output.open("x", encoding="utf8") as out:
    json.dump(
        dict(products=products, hashes=hashes, books=[p.name for p in books]),
        out,
        ensure_ascii=False,
        indent=1,
    )
print("Вариантов", len(products), "Из них требуют проверки", sum(x["blocked"] for x in products))

import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree as E
from zipfile import ZipFile

from catalogue import DEMO, PACK, read_catalog
from config import DEMO_ROOT, HERE, LIVE_ROOT, ROOT
from freight import price, whole
from indexpage import render
from offer import make_pdf, money
from workbook import save_workbook

TEMPLATE = "Шаблон КП TROYA.xlsx"
INDEX = "Архив/Реестр КП.html"
DB = "Архив/03_База/Предложения.sqlite3"
LIVE = "Архив/01_Рабочие КП"
TEST = "Архив/02_Тестовые КП"


def section(test):
    return TEST if test else LIVE


def cp_folder(root, test, yr, name, num):
    clean_name = re.sub(r"[^\w -]", "", name).strip()[:48].strip() or "Заказчик"
    if re.fullmatch("CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", clean_name, re.I):
        clean_name = "Клиент " + clean_name
    return root / section(test) / yr / clean_name / num


def register_link(path):
    return Path(path).relative_to("Архив").as_posix()


def backup(root, db):
    directory = root / "Архив/03_База/Резервные копии"
    directory.mkdir(exist_ok=True, parents=True)
    target = directory / ("База до изменений " + date.today().isoformat() + ".sqlite3")
    if target.exists():
        return
    tmp = directory / ("backup-" + str(os.getpid()) + ".sqlite3")
    with closing(sqlite3.connect(tmp)) as dest:
        db.backup(dest)
        if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Не удалось проверить резервную копию базы.")
    if not target.exists():
        tmp.rename(target)


def load(f):
    return json.loads((HERE / f).read_text(encoding="utf8"))


def dump(x):
    return json.dumps(x, ensure_ascii=False)


def clean(x):
    return " ".join(str(x if x is not None else "").split())


def setup(root=ROOT, source=None, codes=None):
    root.mkdir(exist_ok=True, parents=True)
    for folder in ["Архив/03_База", LIVE, TEST, "Черновики"]:
        (root / folder).mkdir(exist_ok=True, parents=True)
    if not (root / DB).exists() and (any((root / LIVE).iterdir()) or any((root / TEST).iterdir())):
        raise ValueError(
            "В архиве есть документы, а база не найдена. Восстановите базу до выпуска КП."
        )
    with closing(sqlite3.connect(root / DB)) as db, db:
        db.executescript("""
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY, file TEXT, sha256 TEXT, imported TEXT);
    CREATE TABLE IF NOT EXISTS catalog(code TEXT PRIMARY KEY,sku TEXT,name TEXT,info TEXT,description TEXT,unit TEXT,price_kop INTEGER,retail_rub REAL,book TEXT,sheet TEXT,price_cell TEXT,note TEXT,blocked INTEGER,record_json TEXT);
    CREATE INDEX IF NOT EXISTS catalog_sku ON catalog(sku);
    CREATE TABLE IF NOT EXISTS packaging(id TEXT PRIMARY KEY,length_mm INTEGER,width_mm INTEGER,height_mm INTEGER,mass_kg REAL,note TEXT);
    CREATE TABLE IF NOT EXISTS contents(pack TEXT REFERENCES packaging(id),product TEXT REFERENCES catalog(code),qty INTEGER,PRIMARY KEY(pack,product));
    CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY,identity_key TEXT,test INTEGER,company TEXT,contact TEXT,inn TEXT,phone TEXT,email TEXT,city TEXT,UNIQUE(identity_key,test));
    CREATE TABLE IF NOT EXISTS quotes(id INTEGER PRIMARY KEY,number TEXT,rev INTEGER,date TEXT,test INTEGER,client_id INTEGER REFERENCES clients(id),subject TEXT,goods_kop INTEGER,freight_kop INTEGER,total_kop INTEGER,status TEXT,pdf TEXT,excel TEXT,snapshot TEXT,UNIQUE(number,rev));
    CREATE TABLE IF NOT EXISTS lines(quote_id INTEGER REFERENCES quotes(id),pos INTEGER,code TEXT,sku TEXT,name TEXT,qty INTEGER,unit TEXT,price_kop INTEGER,subtotal_kop INTEGER,PRIMARY KEY(quote_id,pos));
    CREATE TABLE IF NOT EXISTS freight(quote_id INTEGER PRIMARY KEY REFERENCES quotes(id),carrier TEXT,route TEXT,rate_date TEXT,days TEXT,boxes INTEGER,kg REAL,m3 REAL,cost_kop INTEGER,source TEXT,details_json TEXT);
    CREATE VIEW IF NOT EXISTS current_quotes AS SELECT * FROM quotes q WHERE q.rev=(SELECT max(t.rev) FROM quotes t WHERE t.number=q.number);
    """)
        db.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        if db.execute("SELECT count(*) FROM catalog").fetchone()[0]:
            if source is not None:
                raise ValueError(
                    "Каталог уже загружен. Для нового набора данных задайте другую папку TROYA_KP_HOME."
                )
            return
        if source is None and root == LIVE_ROOT:
            raise ValueError("Сначала загрузите каталог для работы. См. docs/usage.md.")
        if source is None:
            source = DEMO
            codes = ["DEMO-D", "DEMO-C"]
        demo = Path(source).resolve() == DEMO.resolve()
        if demo and root == LIVE_ROOT:
            raise ValueError("Для работы нужен свой каталог с проверенными ценами.")
        with db:
            catalog = read_catalog(source)
            db.execute("INSERT INTO settings VALUES('demo',?)", (str(int(demo)),))
            for i, (name, sha) in enumerate(zip(catalog["books"], catalog["hashes"]), 1):
                db.execute(
                    "INSERT INTO sources VALUES(?,?,?,?)", (i, name, sha, date.today().isoformat())
                )
            for p in catalog["products"]:
                db.execute(
                    "INSERT INTO catalog VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        *[
                            p[k]
                            for k in [
                                "key",
                                "sku",
                                "name",
                                "info",
                                "description",
                                "unit",
                                "price",
                                "retail",
                                "book",
                                "sheet",
                                "ref",
                                "note",
                                "blocked",
                            ]
                        ],
                        dump(p),
                    ),
                )
            if codes:
                if len(codes) != 2 or codes[0] == codes[1]:
                    raise ValueError("Нужны два разных кода для упаковки.")
                db.execute(
                    "INSERT INTO packaging VALUES(?,?,?,?,?,?)",
                    ("NOMAD", *PACK, "Тестовая упаковка. Проверьте перед отправкой."),
                )
                db.executemany(
                    "INSERT INTO contents VALUES(?,?,?)",
                    [("NOMAD", codes[0], 1), ("NOMAD", codes[1], 2)],
                )


def is_demo(db):
    row = db.execute("SELECT value FROM settings WHERE key='demo'").fetchone()
    if row is None:
        raise ValueError("Нужна база публичной версии программы.")
    return row[0] == "1"


def get_pack(db):
    dims = db.execute(
        "SELECT length_mm,width_mm,height_mm,mass_kg FROM packaging WHERE id='NOMAD'"
    ).fetchone()
    if not dims:
        return None
    return dict(
        parts=dict(db.execute("SELECT product,qty FROM contents WHERE pack='NOMAD' ORDER BY qty")),
        dims=list(dims),
    )


def readxlsx(path):
    with ZipFile(path) as z:
        ss = []
        if "xl/sharedStrings.xml" in z.namelist():
            ss = [
                "".join(e.text or "" for e in n.findall(".//{*}t"))
                for n in E.fromstring(z.read("xl/sharedStrings.xml"))
            ]
        ids = {
            x.get("Id"): x.get("Target") for x in E.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        }
        files = {
            s.get("name"): ids[
                s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            ]
            for s in E.fromstring(z.read("xl/workbook.xml")).find("{*}sheets")
        }

        def sheet(name):
            if name not in files:
                raise ValueError("Используйте «Шаблон КП TROYA». Отсутствует лист «" + name + "».")
            f = files[name]
            f = f.lstrip("/") if f.startswith("/") else "xl/" + f
            data = {}
            for c in E.fromstring(z.read(f)).findall(".//{*}c"):
                v = c.findtext("{*}v")
                typ = c.get("t")
                if typ == "s":
                    v = ss[int(v)]
                if typ == "inlineStr":
                    v = "".join(e.text or "" for e in c.findall(".//{*}t"))
                if typ == "e":
                    raise ValueError("Ошибка на листе " + name + " в " + c.get("r"))
                if c.find("{*}f") is not None:
                    data["_" + c.get("r")] = True
                if v is not None and clean(v) != "":
                    data[c.get("r")] = clean(v)
            return data

        form, lines, truck = map(sheet, ["Заявка", "Позиции", "Доставка"])

    def get(t, k):
        if t.get("_" + k):
            raise ValueError("Вставьте исходные данные значениями. Формула в поле " + k)
        return t.get(k, "")

    def day(v):
        if not v:
            return ""
        for fmt in ["%Y-%m-%d", "%d.%m.%Y"]:
            try:
                return datetime.strptime(str(v).split("T")[0], fmt).date().isoformat()
            except ValueError:
                pass
        try:
            return (date(1899, 12, 30) + timedelta(days=int(float(v)))).isoformat()
        except Exception:
            raise ValueError("Проверьте дату " + str(v))

    d = {
        k: get(form, "C" + str(i))
        for i, k in zip(
            [6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 23, 24, 25, 26, 31],
            "company contact phone email inn city subject need date days pay term delivery warranty comment seller sellercontact reply details mode".split(),
        )
    }
    if d["mode"] not in ("Пример", "Рабочее КП"):
        raise ValueError("Укажите режим на листе «Заявка» в C31.")
    d["test"] = d["mode"] == "Пример"
    d["date"] = day(d["date"]) or date.today().isoformat()
    d["days"] = whole(d["days"]) if d["days"] else None
    d["lines"] = []
    for n in range(7, 87):
        k = get(lines, "B" + str(n))
        q = get(lines, "C" + str(n))
        if not k and not q:
            continue
        if not k or not q:
            raise ValueError("Строка " + str(n) + ". Заполните код и количество.")
        d["lines"].append([k, whole(q)])
    if any(re.fullmatch("[BC][0-9]+", k) and int(k[1:]) > 86 for k in lines):
        raise ValueError("В одном КП предусмотрено 80 строк. Проверьте продолжение таблицы.")
    d.update(
        {
            k: get(truck, "C" + str(i))
            for i, k in enumerate(
                "transport origin destination scheme pack carrier charge transit rated".split(), 5
            )
        }
    )
    if d["transport"] == "Тариф вручную":
        d["rated"] = day(d["rated"])
        d["charge"] = float(d["charge"].replace(",", ".")) if d["charge"] else None
    else:
        for key in ["rated", "charge", "transit", "carrier"]:
            d.pop(key, None)
    d["manual"] = []
    if d["pack"] == "Вручную" and d["transport"] != "Самовывоз":
        for n in range(17, 27):
            row = [get(truck, c + str(n)) for c in "CDEFG"]
            if any(row):
                if not all(row):
                    raise ValueError(
                        "Доставка. Заполните все габариты, массу и количество в строке " + str(n)
                    )
                d["manual"].append([whole(v) for v in row[:4]] + [float(row[4].replace(",", "."))])
    return d


def calculate(order, root=ROOT, captured=None):
    d = order.copy()
    for name, key in [
        ("компанию", "company"),
        ("предмет КП", "subject"),
        ("поставщика", "seller"),
        ("контакт поставщика", "reply"),
    ]:
        if not d.get(key):
            raise ValueError("Укажите " + name + " на листе «Заявка».")
    if not d.get("lines"):
        raise ValueError("Добавьте позиции в столбцы B и C на листе «Позиции».")
    if not d.get("test") and ".example" in (d["reply"] + d.get("email", "")).lower():
        raise ValueError("Замените демонстрационные контакты в заявке.")
    if len(d["lines"]) > 80:
        raise ValueError("Больше 80 товарных строк.")
    if any(len(v) > 700 for v in d.values() if isinstance(v, str)):
        raise ValueError("Сократите текст поля до 700 символов.")
    with closing(sqlite3.connect(root / DB)) as db:
        items = {
            k.upper(): json.loads(x) for k, x in db.execute("SELECT code,record_json FROM catalog")
        }
        pack = get_pack(db)
        if not d.get("test") and is_demo(db):
            raise ValueError("Демо-каталог предназначен только для режима «Пример».")
        if not pack and d.get("pack") == "NOMAD" and d.get("transport") != "Самовывоз":
            raise ValueError("Для этого каталога выберите «Вручную» и укажите габариты мест.")
    lines = []
    used = set()
    for code, qty in d["lines"]:
        k = clean(code).upper()
        if k not in items:
            options = [x["key"] for x in items.values() if x["sku"].upper() == k]
            raise ValueError(
                "Проверьте код «"
                + code
                + "». "
                + (
                    "Выберите вариант из каталога — " + ", ".join(options)
                    if options
                    else "Скопируйте значение из столбца A каталога."
                )
            )
        if k in used:
            raise ValueError("Объедините строки с кодом " + code)
        x = items[k]
        qty = whole(qty)
        if x["blocked"]:
            raise ValueError(code + ". " + x["note"])
        used.add(k)
        lines.append(
            dict(
                **{
                    a: x[a]
                    for a in ["key", "sku", "name", "info", "unit", "price", "book", "sheet", "ref"]
                },
                qty=qty,
                subtotal=qty * x["price"],
            )
        )
    d.update(lines=lines, goods=sum(x["subtotal"] for x in lines), qty=sum(x["qty"] for x in lines))
    r = captured if captured is not None else price(d, pack)
    d.update(freight=r, total=d["goods"] + (r["amount"] if r else 0))
    return d


def xlsx(path, d, root=ROOT):
    with closing(sqlite3.connect(root / DB)) as db:
        products = [
            json.loads(row[0])
            for row in db.execute("SELECT record_json FROM catalog ORDER BY rowid")
        ]
        books = [row[0] for row in db.execute("SELECT file FROM sources ORDER BY id")]
        pack = get_pack(db)
        demo = is_demo(db)
    save_workbook(path, d, products, books, pack, demo, root)


def identity(d):
    return "id:" + d["inn"].strip() if d.get("inn") else "name:" + clean(d["company"]).casefold()


def registry(root=ROOT):
    with closing(sqlite3.connect(root / DB)) as db:
        db.row_factory = sqlite3.Row
        docs = []
        for row in db.execute(
            "SELECT *,rev=(SELECT max(t.rev) FROM quotes t WHERE t.number=q.number) AS current FROM quotes q ORDER BY date DESC,number,rev DESC"
        ):
            d = json.loads(row["snapshot"])
            ls = [
                dict(sku=x["sku"], name=x["name"], qty=x["qty"], price=x["price"] / 100)
                for x in d["lines"]
            ]
            if d["freight"]:
                r = d["freight"]
                ls.append(
                    dict(
                        sku="",
                        name="Доставка, " + r["carrier"] + ". " + r["route"],
                        qty=1,
                        price=r["amount"] / 100,
                    )
                )
            docs.append(
                dict(
                    num=row["number"],
                    rev=row["rev"],
                    date=d["date"],
                    company=d["company"],
                    contact=d.get("contact", ""),
                    email=d.get("email", ""),
                    subject=d["subject"],
                    status=row["status"],
                    total=d["total"] / 100,
                    qty=d["qty"],
                    lines=ls,
                    pdf=register_link(row["pdf"]),
                    excel=register_link(row["excel"]),
                    test=d["test"],
                    current=bool(row["current"]),
                )
            )
        clients = list(map(dict, db.execute("SELECT * FROM clients ORDER BY company")))
        html = render(docs, clients)
        tmp = (root / "Архив") / ("register-%s.tmp" % os.getpid())
        tmp.write_text(html, encoding="utf8")
        os.replace(tmp, root / INDEX)


def publish(prepared, root=ROOT, revise=None):
    d = prepared.copy()
    test = int(d["test"])
    yr = d["date"][:4]
    with closing(sqlite3.connect(root / DB, timeout=60)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        backup(root, db)
        db.execute("BEGIN IMMEDIATE")
        key = identity(d)
        rev = 1
        prev = None
        if revise:
            prev = db.execute(
                "SELECT * FROM current_quotes WHERE number=? AND test=?", (revise, test)
            ).fetchone()
            if not prev or identity(json.loads(prev["snapshot"])) != key:
                raise ValueError("Проверьте номер КП, клиента и режим.")
            num = prev["number"]
            rev = prev["rev"] + 1
        else:
            prefix = "ТЕСТ-" if test else "КП-" + yr + "-"
            seq = (
                max(
                    [
                        int(x[0][len(prefix) :])
                        for x in db.execute(
                            "SELECT DISTINCT number FROM quotes WHERE number LIKE ?",
                            (prefix + "%",),
                        )
                    ]
                    + [0]
                )
                + 1
            )
            num = prefix + str(seq).zfill(3 if test else 4)
        d.update(num=num, rev=rev)
        folder = (
            cp_folder(root, test, yr, d["company"], num)
            if not prev
            else (root / prev["pdf"]).parent.parent
        )
        if (
            not folder.resolve().is_relative_to((root / section(test)).resolve())
            or folder.name != num
        ):
            raise ValueError("Проверьте путь карточки КП.")
        if not prev and folder.exists():
            raise ValueError("Папка этого номера уже существует. Проверьте реестр.")
        filename = num + " ред. " + str(rev).zfill(2)
        rel = lambda p: p.relative_to(root).as_posix()
        pdf = folder / "01_Клиенту" / (filename + ".pdf")
        excel = folder / "02_Расчёт" / (filename + ".xlsx")
        if pdf.exists() or excel.exists():
            raise ValueError("Файл уже существует. Проверьте реестр и папку КП.")
        with tempfile.TemporaryDirectory(dir=root) as td:
            work = Path(td)
            make_pdf(d, work / pdf.name, root)
            xlsx(work / excel.name, d, root)
            db.execute(
                "INSERT INTO clients(identity_key,test,company,contact,inn,phone,email,city) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(identity_key,test) DO UPDATE SET company=excluded.company,contact=excluded.contact,phone=excluded.phone,email=excluded.email,city=excluded.city",
                (
                    key,
                    test,
                    *[
                        d.get(k, "")
                        for k in ["company", "contact", "inn", "phone", "email", "city"]
                    ],
                ),
            )
            cid = db.execute(
                "SELECT id FROM clients WHERE identity_key=? AND test=?", (key, test)
            ).fetchone()[0]
            actions = []
            if prev:
                for col in ["pdf", "excel"]:
                    old = root / prev[col]
                    new = (
                        folder / "_Аннулировано" / ("Редакция " + str(rev - 1).zfill(2)) / old.name
                    )
                    if not old.resolve().is_relative_to(folder.resolve()):
                        raise ValueError("Недопустимый путь в архиве КП.")
                    if not old.exists() or new.exists():
                        raise ValueError("Архив недоступен. Проверьте " + str(old))
                    actions.append((old, new))
                db.execute(
                    "UPDATE quotes SET pdf=?,excel=?,status='Заменено' WHERE id=?",
                    (rel(actions[0][1]), rel(actions[1][1]), prev["id"]),
                )
            qid = db.execute(
                "INSERT INTO quotes(number,rev,date,test,client_id,subject,goods_kop,freight_kop,total_kop,status,pdf,excel,snapshot) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    num,
                    rev,
                    d["date"],
                    test,
                    cid,
                    d["subject"],
                    d["goods"],
                    d["total"] - d["goods"],
                    d["total"],
                    "Пример" if test else "Подготовлено",
                    rel(pdf),
                    rel(excel),
                    dump(d),
                ),
            ).lastrowid
            db.executemany(
                "INSERT INTO lines VALUES(?,?,?,?,?,?,?,?,?)",
                [
                    (
                        qid,
                        n,
                        *[x[k] for k in ("key", "sku", "name", "qty", "unit", "price", "subtotal")],
                    )
                    for n, x in enumerate(d["lines"], 1)
                ],
            )
            r = d["freight"]
            if r:
                db.execute(
                    "INSERT INTO freight VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        qid,
                        *[
                            r[k]
                            for k in [
                                "carrier",
                                "route",
                                "rated",
                                "days",
                                "count",
                                "kg",
                                "volume",
                                "amount",
                                "source",
                            ]
                        ],
                        dump(r),
                    ),
                )
            actions.extend([(work / pdf.name, pdf), (work / excel.name, excel)])
            done = []
            try:
                for a, b in actions:
                    b.parent.mkdir(exist_ok=True, parents=True)
                    a.rename(b)
                    done.append((a, b))
                (folder / "03_Запрос клиента").mkdir(exist_ok=True)
                db.commit()
            except BaseException:
                for a, b in reversed(done):
                    b.rename(a)
                raise
    try:
        registry(root)
    except Exception as exc:
        raise RuntimeError(
            f"КП {num} сохранено. Закройте реестр и обновите его через «Реестр и клиенты». Повторный выпуск не нужен."
        ) from exc
    return pdf


def initialize(root=ROOT, source=None, codes=None):
    setup(root, source, codes)
    if not (root / TEMPLATE).exists():
        xlsx(root / TEMPLATE, {}, root)
    registry(root)


def examples(root=DEMO_ROOT):
    initialize(root)
    with closing(sqlite3.connect(root / DB)) as db:
        if not is_demo(db):
            raise ValueError("Примеры разрешены только в демо-базе.")
        found = {q[0] for q in db.execute("SELECT company FROM clients WHERE test=1")}
    for order in load("examples/orders.json"):
        if order["company"] in found:
            continue
        order["date"] = date.today().isoformat()
        if order["transport"] == "Тариф вручную":
            order["rated"] = order["date"]
        prepared = calculate(order, root)
        print(publish(prepared, root), money(prepared["total"]), flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Подготовка каталога и реестра КП")
    choices = parser.add_mutually_exclusive_group(required=True)
    choices.add_argument("--demo", action="store_true", help="Создать примеры без сетевых запросов")
    choices.add_argument(
        "--catalog", type=Path, help="Загрузить свой каталог CSV или JSON в новую рабочую базу"
    )
    choices.add_argument("--registry", choices=["work", "demo"], help="Обновить реестр из базы")
    parser.add_argument(
        "--nomad",
        nargs=2,
        metavar=("DESK", "CHAIR"),
        help="Коды парты и стула для тестовой коробки",
    )
    args = parser.parse_args()
    if args.demo:
        examples()
    elif args.catalog:
        initialize(LIVE_ROOT, args.catalog, args.nomad)
    else:
        initialize(LIVE_ROOT if args.registry == "work" else DEMO_ROOT)

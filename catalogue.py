"""Два источника каталога. Демо и плоский CSV либо результат импорта двух книг."""

import csv
import hashlib
import io
import json
from pathlib import Path

from freight import asnum, cents

HERE = Path(__file__).resolve().parent
DEMO = HERE / "examples" / "catalog.csv"
PACK = [1200, 800, 300, 20]
MAX_PRODUCTS = 5000


def read_catalog(path):
    path = Path(path)
    raw = path.read_bytes()
    if path.suffix.lower() == ".json":
        data = json.loads(raw.decode("utf-8-sig"))
    else:
        products = []
        data = dict(books=[path.name], hashes=[hashlib.sha256(raw).hexdigest()], products=products)
        for i, row in enumerate(
            csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";"), 2
        ):
            if row["blocked"] not in ("0", "1"):
                raise ValueError(f"Строка {i}. Поле blocked должно быть 0 или 1.")
            products.append(
                dict(
                    key=row["key"].strip(),
                    sku=row["sku"].strip(),
                    name=row["name"].strip(),
                    info=row["info"].strip(),
                    description="",
                    unit=row["unit"].strip(),
                    price=cents(asnum(row["rub"])),
                    retail=None,
                    book=path.name,
                    kind="CSV",
                    sheet="Каталог",
                    ref=f"F{i}",
                    note=row["note"].strip(),
                    blocked=row["blocked"] == "1",
                )
            )
    if not 1 <= len(data["products"]) <= MAX_PRODUCTS:
        raise ValueError(f"Нужно от 1 до {MAX_PRODUCTS} товаров.")
    seen = set()
    for product in data["products"]:
        key = product["key"]
        if (
            not key
            or key != " ".join(key.split())
            or key.upper() in seen
            or any(c in key for c in "*?~")
            or key[0] in "<>="
            or len(key) > 200
        ):
            raise ValueError("Недопустимый или повторный код " + key)
        seen.add(key.upper())
        if (
            not product["name"]
            or not product["unit"]
            or not isinstance(product["price"], int)
            or product["price"] <= 0
        ):
            raise ValueError("Проверьте название, единицу и цену " + key)
        if product["blocked"] and not product["note"]:
            raise ValueError("Укажите причину блокировки " + key)
    return data

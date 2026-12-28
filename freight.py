"""Рассчитать стоимость. Заказы перевозчику не отправляются."""

import json
import re
import urllib.parse as url
import urllib.request as http
from datetime import date, datetime
from decimal import ROUND_HALF_UP
from decimal import Decimal as D

from config import HOME

BASE = HOME / "cache"
PEC = "https://calc.pecom.ru"
CALC = PEC + "/bitrix/components/pecom/calc/ajax.php"
MODES = ["Терминал — терминал", "Адрес — терминал", "Терминал — адрес", "Адрес — адрес"]


def cents(price):
    return int((D(str(price)) * 100).quantize(D(1), rounding=ROUND_HALF_UP))


def asnum(value):
    try:
        x = D(str(value).replace(",", "."))
        if x.is_finite() and x > 0:
            return x
    except Exception:
        pass
    raise ValueError("Укажите положительное число. Получено «%s»." % value)


def whole(v):
    n = asnum(v)
    if n != int(n):
        raise ValueError("Ожидается целое число, получено " + str(n))
    return int(n)


def package(count, l, w, h, kg):
    n, l, w, h = map(whole, (count, l, w, h))
    kg = asnum(kg)
    return dict(count=n, length=l, width=w, height=h, kg=float(kg), m3=l * w * h / 1e9)


def cartons(d, pack):
    if d["pack"] == "NOMAD":
        cart = {x["key"]: x["qty"] for x in d["lines"]}
        counts = [cart.get(k, 0) / v for k, v in pack["parts"].items()]
        if set(cart) != set(pack["parts"]) or not counts[0] or len(set(counts)) != 1:
            raise ValueError(
                "Для коробки NOMAD нужна ровно одна парта и два стула на комплект. Для другого состава заполните места вручную."
            )
        return [package(counts[0], *pack["dims"])]
    if d["pack"] != "Вручную" or not d.get("manual"):
        raise ValueError("Укажите способ упаковки и заполните параметры всех мест.")
    return [package(*a) for a in d["manual"]]


def ground(city):
    return re.sub(r"^(г[.]? |город )", "", " ".join(city.lower().replace("ё", "е").split()))


def fetch_json(req):
    with http.urlopen(req, timeout=18) as r:
        return json.load(r)


def limits():
    BASE.mkdir(parents=True, exist_ok=True)
    cache = BASE / "towns.json"
    if not cache.exists() or datetime.fromtimestamp(cache.stat().st_mtime).date() != date.today():
        try:
            res = fetch_json(PEC + "/ru/calc/towns.php")
            if isinstance(res, dict) and len(res) > 50:
                cache.write_text(json.dumps(res, ensure_ascii=False), encoding="utf8")
        except Exception:
            if not cache.exists():
                raise ValueError("Не удалось получить список городов ПЭК.")
    return json.loads(cache.read_text(encoding="utf8"))


def resolve(city, places):
    hits = [
        (str(k), region, town)
        for region, block in places.items()
        for k, town in block.items()
        if ground(town) == ground(city)
    ]
    if len(hits) != 1:
        raise ValueError(
            "ПЭК не определил однозначно город «"
            + city
            + "». Проверьте название или выберите тариф вручную."
        )
    return hits[0]


def pec(d, boxes):
    towns = limits()
    src = resolve(d["origin"], towns)
    dst = resolve(d["destination"], towns)
    scheme = d["scheme"]
    if src[0] == dst[0] or scheme not in MODES:
        raise ValueError("Проверьте маршрут и способ доставки.")
    if (
        not src[0].startswith("-")
        and scheme.startswith("Терминал")
        or not dst[0].startswith("-")
        and scheme.endswith("терминал")
    ):
        raise ValueError("Для одного из городов нужен адресный тариф или ближайший терминал.")
    args = [("take[town]", src[0]), ("deliver[town]", dst[0])]
    if sum(b["count"] for b in boxes) > 140:
        raise ValueError(
            "Запрос на такое количество мест превышает размер запроса ПЭК. Получите тариф на всю партию и укажите вручную."
        )
    i = 0
    for box in boxes:
        w, l, h = [D(box[x]) / 1000 for x in ("width", "length", "height")]
        if max(w, l, h) > 3 or box["kg"] > 1000:
            raise ValueError("Уточните тариф на крупное место у перевозчика и укажите его вручную.")
        for _ in range(box["count"]):
            args.extend(
                (f"places[{i}][]", v)
                for v in [
                    w,
                    l,
                    h,
                    format(w * l * h, "f"),
                    format(D(str(box["kg"])).normalize(), "f"),
                    0,
                    0,
                ]
            )
            i += 1
    path = CALC + "?" + url.urlencode(args, safe="[]")
    try:
        ans = fetch_json(path)
    except Exception as exc:
        raise ValueError(
            "Калькулятор ПЭК не вернул тариф. Проверьте подключение или укажите цену ТК вручную. "
            + str(exc)[:100]
        ) from exc
    if not isinstance(ans, dict):
        raise ValueError("Неожиданный ответ ПЭК. Запросите тариф вручную.")
    errors = [
        x
        for x in (ans.get("error") or [])
        if x not in (ans.get("error_avia") or []) and "авиа" not in x.lower()
    ]
    if ans.get("tenge_only") or ans.get("alma_auto") or not ans.get("auto") or errors:
        raise ValueError("Нет подтверждённого тарифа ПЭК по России. " + " ".join(errors))
    frm = ans["region_from"]["BranchName"]
    to = ans["region_to"]["BranchName"]
    if ground(frm) != ground(src[1]) or ground(to) != ground(dst[1]):
        raise ValueError("Терминалы ПЭК не совпадают с городами. Уточните маршрут.")
    if (
        ans["region_from"]["CountryPresenceUID"] != ans["region_to"]["CountryPresenceUID"]
        or ans["region_from"]["CountryPresenceUID"] != "982d33e2-bee6-453a-992e-11d13fa66fa7"
    ):
        raise ValueError("Этот расчёт предназначен для перевозок по России.")
    services = {
        k: cents(v[2])
        for k, v in ans.items()
        if k in ("take", "deliver", "auto", "autonegabarit") or k.startswith("ADD")
    }
    total = services.get("autonegabarit") or services["auto"]
    total += sum(v for k, v in services.items() if k.startswith("ADD"))
    for needed, k in [(scheme.startswith("Адрес"), "take"), (scheme.endswith("адрес"), "deliver")]:
        if needed:
            if not services.get(k):
                raise ValueError("ПЭК не вернул стоимость адресной услуги.")
            total += services[k]
    if total <= 0:
        raise ValueError("Нет цены автоперевозки ПЭК.")
    return dict(
        carrier="ПЭК",
        amount=total,
        scheme=scheme,
        route=frm + " — " + to,
        days=str(ans.get("periods_days", "")).replace(" - ", "–"),
        rated=date.today().isoformat(),
        source=CALC,
        services=services,
        reply=ans,
        city_ids=[src[0], dst[0]],
    )


def price(d, pack):
    mode = d.get("transport", "Самовывоз")
    if mode == "Самовывоз":
        return None
    if not d.get("origin") or not d.get("destination") or d.get("scheme") not in MODES:
        raise ValueError("Заполните оба города и схему перевозки.")
    boxes = cartons(d, pack)
    if mode == "ПЭК":
        r = pec(d, boxes)
    elif mode in ("КИТ", "СДЭК"):
        import carriers

        if sum(b["count"] for b in boxes) > 5000:
            raise ValueError("Для этой партии запросите тариф у ТК вручную.")
        r = (carriers.kit if mode == "КИТ" else carriers.cdek)(d, boxes)
        if r["amount"] <= 0:
            raise ValueError("Перевозчик не вернул стоимость.")
    elif mode == "Тариф вручную":
        if not d.get("carrier") or not d.get("rated"):
            raise ValueError("Укажите название ТК и дату её расчёта.")
        r = dict(
            carrier=d["carrier"],
            amount=cents(asnum(d["charge"])),
            scheme=d["scheme"],
            route=d["origin"] + " — " + d["destination"],
            days=d.get("transit", ""),
            rated=d["rated"],
            source="Тариф введён вручную",
        )
    else:
        raise ValueError("Выберите способ расчёта на листе «Доставка».")
    r.update(
        boxes=boxes,
        count=sum(b["count"] for b in boxes),
        kg=round(sum(b["count"] * b["kg"] for b in boxes), 6),
        volume=round(sum(b["count"] * b["m3"] for b in boxes), 9),
    )
    return r

"""Только авторизация, справочник городов и расчёт. Создание отправлений отсутствует."""

import json
import math
import urllib.error as errors
import urllib.parse as url
import urllib.request as http
from datetime import date

import win32cred as wc

from freight import MODES, cents, ground

KIT = "https://capi.tk-kit.com"
CDEK = "https://api.cdek.ru/v2"


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None


def send(endpoint, payload=None, bearer=None, form=False):
    if not (endpoint.startswith(KIT + "/") or endpoint.startswith(CDEK + "/")):
        raise ValueError("Неизвестный адрес ТК")
    heads = {"Accept": "application/json"}
    if bearer:
        heads["Authorization"] = "Bearer " + bearer
    data = None
    if payload is not None:
        data = url.urlencode(payload).encode() if form else json.dumps(payload).encode()
        heads["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
    try:
        with http.build_opener(NoRedirect()).open(
            http.Request(endpoint, data=data, headers=heads), timeout=18
        ) as r:
            return json.load(r)
    except errors.HTTPError as e:
        raise ValueError(
            "ТК отклонила запрос (HTTP %s). Проверьте доступ и параметры." % e.code
        ) from None
    except Exception:
        raise ValueError(
            "Нет ответа от API перевозчика. Проверьте сеть и повторите запрос."
        ) from None


def target(kind):
    return "TROYA.KP.Public." + kind


def get(kind):
    try:
        v = wc.CredRead(target(kind), wc.CRED_TYPE_GENERIC, 0)
        return json.loads(v["CredentialBlob"].decode("utf-8"))
    except Exception:
        return None


def authorize(kind, credentials):
    if not credentials:
        raise ValueError("В окне «Ключи перевозчиков» подключите " + kind + ".")
    if kind == "КИТ":
        a = send(KIT + "/1.1/tdd/search/by-name", {"title": "Омск"}, credentials[0])
        if not isinstance(a, list) or not any(x.get("name") == "Омск" for x in a):
            raise ValueError("КИТ не подтвердил доступ к справочнику городов.")
        return credentials[0]
    if kind != "СДЭК":
        raise ValueError("Неизвестная ТК.")
    a = send(
        CDEK + "/oauth/token",
        dict(
            grant_type="client_credentials", client_id=credentials[0], client_secret=credentials[1]
        ),
        form=True,
    )
    if not a.get("access_token"):
        raise ValueError("СДЭК не подтвердил доступ.")
    return a["access_token"]


def store(kind, credentials):
    authorize(kind, credentials)
    wc.CredWrite(
        dict(
            Type=wc.CRED_TYPE_GENERIC,
            TargetName=target(kind),
            UserName="TROYA КП",
            CredentialBlob=json.dumps(credentials).encode("utf-8"),
            Persist=wc.CRED_PERSIST_LOCAL_MACHINE,
        ),
        0,
    )
    if get(kind) != credentials:
        raise ValueError("Проверьте диспетчер учётных данных Windows.")


def kit_city(city, token):
    items = send(KIT + "/1.1/tdd/search/by-name", {"title": city}, token)
    hits = [x for x in items if ground(x["name"]) == ground(city) and x["country_code"] == "RU"]
    if len(hits) != 1:
        raise ValueError("КИТ не нашёл однозначное совпадение для города " + city)
    return hits[0]


def kit(d, boxes):
    cred = get("КИТ")
    if not cred:
        raise ValueError("КИТ пока не подключён. Откройте «Ключи перевозчиков».")
    token = cred[0]
    src, dst = [kit_city(d[k], token) for k in ("origin", "destination")]
    pickup = int(d["scheme"].startswith("Адрес"))
    delivery = int(d["scheme"].endswith("адрес"))
    if (
        int(src.get("required_pickup") or 0) > pickup
        or int(dst.get("required_delivery") or 0) > delivery
    ):
        raise ValueError("КИТ требует забор или доставку до адреса. Проверьте схему.")
    parcels = [
        dict(
            count_place=1,
            length=b["length"] / 10,
            width=b["width"] / 10,
            height=b["height"] / 10,
            weight=b["kg"],
        )
        for b in boxes
        for _ in range(b["count"])
    ]
    arg = dict(
        city_pickup_code=src["code"],
        city_delivery_code=dst["code"],
        declared_price=math.ceil(d["goods"] / 100),
        confirmation_price=0,
        have_doc=0,
        pick_up=pickup,
        delivery=delivery,
        type="01",
        places=parcels,
        currency_code=["RUB"],
    )
    ep = KIT + "/2.0/order/calculate"
    reply = send(ep, arg, token)
    rows = reply if isinstance(reply, list) else [reply]
    tariffs = [
        x["01"]
        for x in rows
        if isinstance(x, dict) and "01" in x and x["01"].get("currency_code", "RUB") == "RUB"
    ]
    if len(tariffs) != 1 or not tariffs[0].get("cost"):
        raise ValueError("Нет однозначной ставки КИТ Стандарт в рублях.")
    a = tariffs[0]
    return dict(
        carrier="КИТ",
        tariff=a.get("name", "Стандарт"),
        amount=cents(a["cost"]),
        route=src["name"] + " — " + dst["name"],
        scheme=d["scheme"],
        days=str(a.get("time", "")),
        rated=date.today().isoformat(),
        source=ep,
        declared=arg["declared_price"],
    )


def cdek(d, boxes):
    token = authorize("СДЭК", get("СДЭК"))

    def city(name):
        arr = send(
            CDEK
            + "/location/cities?"
            + url.urlencode(dict(country_codes="RU", city=name, size=500)),
            bearer=token,
        )
        hits = [
            x for x in arr if x.get("country_code") == "RU" and ground(x["city"]) == ground(name)
        ]
        if len(hits) != 1:
            raise ValueError("СДЭК не определил город " + name)
        return hits[0]["code"]

    src, dst = city(d["origin"]), city(d["destination"])
    ps = [
        dict(
            length=math.ceil(b["length"] / 10),
            width=math.ceil(b["width"] / 10),
            height=math.ceil(b["height"] / 10),
            weight=math.ceil(b["kg"] * 1000),
        )
        for b in boxes
        for _ in range(b["count"])
    ]
    args = dict(
        type=2, from_location=dict(code=src), to_location=dict(code=dst), packages=ps, currency=1
    )
    mode = [4, 2, 3, 1][MODES.index(d["scheme"])]
    a = send(CDEK + "/calculator/tarifflist", args, token)
    choices = sorted(
        (
            x
            for x in a.get("tariff_codes", [])
            if x.get("delivery_mode") == mode
            and x.get("delivery_sum", 0) > 0
            and x.get("currency", "RUB") == "RUB"
        ),
        key=lambda x: x["delivery_sum"],
    )
    for choice in choices:
        ep = CDEK + "/calculator/tariff"
        answer = send(ep, dict(**args, tariff_code=choice["tariff_code"]), token)
        if (
            not answer.get("total_sum")
            or answer.get("currency", "RUB") != "RUB"
            or answer.get("errors")
        ):
            continue
        days = "–".join(
            dict.fromkeys(
                str(answer[k]) for k in ["period_min", "period_max"] if answer.get(k) is not None
            )
        )
        return dict(
            carrier="СДЭК",
            tariff=choice["tariff_name"],
            tariff_code=choice["tariff_code"],
            amount=cents(answer["total_sum"]),
            route=d["origin"] + " — " + d["destination"],
            scheme=d["scheme"],
            days=days,
            rated=date.today().isoformat(),
            source=ep,
        )
    raise ValueError("СДЭК не предложил тариф для этой партии и схемы доставки.")

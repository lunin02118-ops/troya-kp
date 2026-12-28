"""Автономные модульные тесты для freight.py (без сети и внешних файлов)."""

import unittest
from datetime import date
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import freight

RU_COUNTRY_UID = "982d33e2-bee6-453a-992e-11d13fa66fa7"

NOMAD_PACK = {
    "parts": {"desk": 1, "chair": 2},
    "dims": (1200, 800, 300, 20),
}

FAKE_TOWNS = {
    "Альфаград": {
        "-101": "Альфаград",
        "10101": "Альфапосёлок",
    },
    "Бетаград": {
        "-202": "Бетаград",
        "20202": "Бетапосёлок",
    },
}


def make_pec_reply(**overrides):
    """Собрать минимальный валидный вымышленный ответ калькулятора ПЭК."""
    reply = {
        "auto": ["Автоперевозка", "", "12500.50"],
        "take": ["Забор груза", "", "1500.00"],
        "deliver": ["Доставка груза", "", "1800.00"],
        "periods_days": "3 - 5",
        "region_from": {
            "BranchName": "Альфаград",
            "CountryPresenceUID": RU_COUNTRY_UID,
        },
        "region_to": {
            "BranchName": "Бетаград",
            "CountryPresenceUID": RU_COUNTRY_UID,
        },
    }
    reply.update(overrides)
    return reply


def make_nomad_request(sets_count=1, **overrides):
    """Собрать типовой запрос на доставку комплектов NOMAD (1 парта + 2 стула)."""
    request = {
        "transport": "ПЭК",
        "origin": "Альфаград",
        "destination": "Бетаград",
        "scheme": "Терминал — терминал",
        "pack": "NOMAD",
        "lines": [
            {"key": "desk", "qty": sets_count},
            {"key": "chair", "qty": sets_count * 2},
        ],
    }
    request.update(overrides)
    return request


class FreightTestCase(unittest.TestCase):
    def test_pickup_returns_none(self):
        self.assertIsNone(freight.price({"transport": "Самовывоз"}, NOMAD_PACK))
        self.assertIsNone(freight.price({}, NOMAD_PACK))

    def test_nomad_100_sets(self):
        request = make_nomad_request(
            sets_count=100,
            transport="Тариф вручную",
            carrier="ТестТК",
            rated="2026-12-28",
            charge="100000",
        )

        boxes = freight.cartons(request, NOMAD_PACK)
        self.assertEqual(len(boxes), 1)
        box = boxes[0]
        self.assertEqual(box["count"], 100)
        self.assertEqual((box["length"], box["width"], box["height"]), (1200, 800, 300))
        self.assertEqual(box["kg"], 20.0)
        self.assertAlmostEqual(box["m3"], 0.288, places=9)

        result = freight.price(request, NOMAD_PACK)
        self.assertEqual(result["count"], 100)
        self.assertEqual(result["kg"], 2000.0)
        self.assertAlmostEqual(result["volume"], 28.8, places=9)
        self.assertEqual(result["boxes"], boxes)

    def test_nomad_composition_mismatch(self):
        bad_compositions = [
            ("wrong_ratio", [{"key": "desk", "qty": 10}, {"key": "chair", "qty": 19}]),
            (
                "extra_item",
                [
                    {"key": "desk", "qty": 10},
                    {"key": "chair", "qty": 20},
                    {"key": "cabinet", "qty": 1},
                ],
            ),
            ("missing_item", [{"key": "desk", "qty": 10}]),
            ("zero_qty", [{"key": "desk", "qty": 0}, {"key": "chair", "qty": 0}]),
        ]
        for label, lines in bad_compositions:
            with self.subTest(case=label):
                with self.assertRaisesRegex(ValueError, "Для коробки NOMAD"):
                    freight.cartons({"pack": "NOMAD", "lines": lines}, NOMAD_PACK)

        with self.subTest(case="fractional_sets"):
            lines = [{"key": "desk", "qty": 1.5}, {"key": "chair", "qty": 3}]
            with self.assertRaisesRegex(ValueError, "целое число"):
                freight.cartons({"pack": "NOMAD", "lines": lines}, NOMAD_PACK)

    def test_manual_tariff(self):
        request = {
            "transport": "Тариф вручную",
            "origin": "Альфаград",
            "destination": "Бетаград",
            "scheme": "Терминал — адрес",
            "pack": "Вручную",
            "manual": [
                (2, 1000, 500, 400, "12,5"),
                (1, 800, 600, 500, 15),
            ],
            "carrier": "ТестТК",
            "rated": "2026-12-28",
            "transit": "4–6",
            "charge": "45250,55",
        }

        result = freight.price(request, NOMAD_PACK)
        self.assertEqual(result["carrier"], "ТестТК")
        self.assertEqual(result["amount"], 4525055)
        self.assertEqual(result["scheme"], "Терминал — адрес")
        self.assertEqual(result["route"], "Альфаград — Бетаград")
        self.assertEqual(result["days"], "4–6")
        self.assertEqual(result["rated"], "2026-12-28")
        self.assertEqual(result["source"], "Тариф введён вручную")
        self.assertEqual(result["count"], 3)
        self.assertEqual(result["kg"], 40.0)
        self.assertAlmostEqual(result["volume"], 0.64, places=9)
        self.assertEqual(len(result["boxes"]), 2)

        for missing_field in ("carrier", "rated"):
            with self.subTest(missing=missing_field):
                invalid = dict(request)
                invalid[missing_field] = ""
                with self.assertRaisesRegex(ValueError, "название ТК и дату"):
                    freight.price(invalid, NOMAD_PACK)

        with self.subTest(invalid="non_positive_charge"):
            invalid = dict(request, charge="0")
            with self.assertRaisesRegex(ValueError, "положительное число"):
                freight.price(invalid, NOMAD_PACK)

    def test_ambiguous_city(self):
        ambiguous_towns = {
            "Северный край": {"-101": "Альфаград", "-102": "Березовка"},
            "Южный край": {"-202": "г. Берёзовка"},
        }

        with self.subTest(case="duplicate_across_regions"):
            with self.assertRaisesRegex(ValueError, "не определил однозначно город"):
                freight.resolve("Березовка", ambiguous_towns)

        with self.subTest(case="unknown_city"):
            with self.assertRaisesRegex(ValueError, "не определил однозначно город"):
                freight.resolve("Неизвестный", ambiguous_towns)

        with self.subTest(case="pec_stops_before_http"):
            request = make_nomad_request(origin="Альфаград", destination="Березовка")
            with (
                patch.object(freight, "limits", return_value=ambiguous_towns),
                patch.object(freight, "fetch_json") as mock_fetch,
            ):
                with self.assertRaisesRegex(ValueError, "не определил однозначно город"):
                    freight.price(request, NOMAD_PACK)
            mock_fetch.assert_not_called()

    def test_pec_terminal_to_terminal(self):
        reply = make_pec_reply(
            ADD_1=["Жёсткая упаковка", "", "450.25"],
            error=["Авиаперевозка недоступна"],
            error_avia=["Авиаперевозка недоступна"],
        )
        request = make_nomad_request(sets_count=2, origin="г. Альфаград")

        with (
            patch.object(freight, "limits", return_value=FAKE_TOWNS),
            patch.object(freight, "fetch_json", return_value=reply) as mock_fetch,
        ):
            result = freight.price(request, NOMAD_PACK)

        self.assertEqual(result["carrier"], "ПЭК")
        # В схеме «Терминал — терминал» учитываются auto и ADD_*, но не take/deliver.
        self.assertEqual(result["amount"], 1250050 + 45025)
        self.assertEqual(result["scheme"], "Терминал — терминал")
        self.assertEqual(result["route"], "Альфаград — Бетаград")
        self.assertEqual(result["days"], "3–5")
        self.assertEqual(result["rated"], date.today().isoformat())
        self.assertEqual(result["source"], freight.CALC)
        self.assertEqual(result["city_ids"], ["-101", "-202"])
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["kg"], 40.0)
        self.assertAlmostEqual(result["volume"], 0.576, places=9)

        mock_fetch.assert_called_once()
        called_url = mock_fetch.call_args.args[0]
        self.assertTrue(called_url.startswith(freight.CALC + "?"))
        params = parse_qs(urlparse(called_url).query)
        self.assertEqual(params["take[town]"], ["-101"])
        self.assertEqual(params["deliver[town]"], ["-202"])
        expected_place = ["0.8", "1.2", "0.3", "0.288", "20", "0", "0"]
        self.assertEqual(params["places[0][]"], expected_place)
        self.assertEqual(params["places[1][]"], expected_place)
        self.assertNotIn("places[2][]", params)

    def test_pec_address_surcharges(self):
        reply = make_pec_reply(
            auto=["Автоперевозка", "", "10000"],
            autonegabarit=["Автоперевозка негабарит", "", "14000.40"],
            take=["Забор груза", "", "2100.10"],
            deliver=["Доставка груза", "", "2500.50"],
            ADD_1=["Страхование", "", "300"],
            periods_days="5 - 7",
        )
        request = {
            "transport": "ПЭК",
            "origin": "Альфапосёлок",
            "destination": "Бетапосёлок",
            "scheme": "Адрес — адрес",
            "pack": "Вручную",
            "manual": [(1, 1200, 800, 300, 20)],
        }

        with (
            patch.object(freight, "limits", return_value=FAKE_TOWNS),
            patch.object(freight, "fetch_json", return_value=reply) as mock_fetch,
        ):
            result = freight.price(request, NOMAD_PACK)

        # autonegabarit заменяет auto; в «Адрес — адрес» суммируются take, deliver и ADD_*.
        self.assertEqual(result["amount"], 1400040 + 210010 + 250050 + 30000)
        self.assertEqual(result["city_ids"], ["10101", "20202"])
        self.assertEqual(result["scheme"], "Адрес — адрес")
        self.assertEqual(result["days"], "5–7")
        self.assertEqual(
            result["services"],
            {
                "auto": 1000000,
                "autonegabarit": 1400040,
                "take": 210010,
                "deliver": 250050,
                "ADD_1": 30000,
            },
        )
        mock_fetch.assert_called_once()

    def test_pec_error_cases(self):
        with self.subTest(case="missing_deliver_surcharge"):
            reply = make_pec_reply()
            del reply["deliver"]
            request = make_nomad_request(scheme="Терминал — адрес")
            with (
                patch.object(freight, "limits", return_value=FAKE_TOWNS),
                patch.object(freight, "fetch_json", return_value=reply),
            ):
                with self.assertRaisesRegex(ValueError, "адресной услуги"):
                    freight.price(request, NOMAD_PACK)

        with self.subTest(case="carrier_error_message"):
            reply = make_pec_reply(error=["Маршрут временно недоступен"])
            request = make_nomad_request()
            with (
                patch.object(freight, "limits", return_value=FAKE_TOWNS),
                patch.object(freight, "fetch_json", return_value=reply),
            ):
                with self.assertRaisesRegex(ValueError, "Нет подтверждённого тарифа ПЭК"):
                    freight.price(request, NOMAD_PACK)

        with self.subTest(case="fetch_exception"):
            request = make_nomad_request()
            with (
                patch.object(freight, "limits", return_value=FAKE_TOWNS),
                patch.object(freight, "fetch_json", side_effect=OSError("timeout")),
            ):
                with self.assertRaisesRegex(ValueError, "Калькулятор ПЭК не вернул тариф"):
                    freight.price(request, NOMAD_PACK)

        with self.subTest(case="foreign_country_uid"):
            reply = make_pec_reply(
                region_to={
                    "BranchName": "Бетаград",
                    "CountryPresenceUID": "00000000-0000-0000-0000-000000000000",
                },
            )
            request = make_nomad_request()
            with (
                patch.object(freight, "limits", return_value=FAKE_TOWNS),
                patch.object(freight, "fetch_json", return_value=reply),
            ):
                with self.assertRaisesRegex(ValueError, "для перевозок по России"):
                    freight.price(request, NOMAD_PACK)

        with self.subTest(case="non_terminal_town_with_terminal_scheme"):
            request = make_nomad_request(origin="Альфапосёлок", scheme="Терминал — терминал")
            with (
                patch.object(freight, "limits", return_value=FAKE_TOWNS),
                patch.object(freight, "fetch_json") as mock_fetch,
            ):
                with self.assertRaisesRegex(ValueError, "нужен адресный тариф"):
                    freight.price(request, NOMAD_PACK)
            mock_fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()

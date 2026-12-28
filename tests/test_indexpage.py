"""Тесты для автономного генератора HTML-реестра indexpage.py."""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import unittest

import indexpage


def _extract_embedded_json(html_text: str) -> dict:
    match = re.search(
        r'<script id="registry-data" type="application/json">(.*?)</script>',
        html_text,
        flags=re.DOTALL,
    )
    assert match is not None, "Блок registry-data не найден в HTML"
    return json.loads(match.group(1))


def _extract_inline_js(html_text: str) -> str:
    match = re.search(r"<script>\n(.*?)\n</script>", html_text, flags=re.DOTALL)
    assert match is not None, "Встроенный JS не найден в HTML"
    return match.group(1)


def _sample_docs() -> list[dict]:
    return [
        {
            "num": "КП-2026-0002",
            "rev": 2,
            "date": "2026-12-20",
            "company": "ООО «Северная Школа»",
            "contact": "Иванов Пётр",
            "email": "ivanov@school.example",
            "subject": "Поставка школьных парт и стульев",
            "status": "Подготовлено",
            "total": 245600.50,
            "qty": 40,
            "lines": [
                {
                    "sku": "TR-P-01",
                    "name": "Парта ученическая 2-местная",
                    "qty": 20,
                    "price": 8500.25,
                },
                {
                    "sku": "TR-S-02",
                    "name": "Стул ученический регулируемый",
                    "qty": 20,
                    "price": 3779.775,
                },
            ],
            "pdf": "2026/КП-2026-0002/КП-2026-0002 #2 (100%).pdf",
            "excel": "2026/КП-2026-0002/КП-2026-0002 ред 2.xlsx",
            "test": False,
            "current": True,
        },
        {
            "num": "КП-2026-0002",
            "rev": 1,
            "date": "2026-12-10",
            "company": "ООО «Северная Школа»",
            "contact": "Иванов Пётр",
            "email": "ivanov@school.example",
            "subject": "Поставка школьных парт (первый вариант)",
            "status": "Заменено",
            "total": 180000.00,
            "qty": 20,
            "lines": [
                {
                    "sku": "TR-P-01",
                    "name": "Парта ученическая 2-местная",
                    "qty": 20,
                    "price": 9000.0,
                },
            ],
            "pdf": "2026/КП-2026-0002/КП-2026-0002 ред 1.pdf",
            "excel": "",
            "test": False,
            "current": False,
        },
        {
            "num": "КП-2025-0010",
            "rev": 1,
            "date": "2025-05-14",
            "company": "ТОО «Колледж Восток»",
            "contact": "Сидорова Анна",
            "email": "anna@vostok.example",
            "subject": "Оснащение кабинета химии",
            "status": "Отправлено",
            "total": 91000.00,
            "qty": 10,
            "lines": [
                {
                    "sku": "LAB-CHEM-7",
                    "name": "Стол химический островной",
                    "qty": 10,
                    "price": 9100.0,
                },
            ],
            "pdf": "2025/КП-2025-0010.pdf",
            "excel": "",
            "test": False,
            "current": True,
        },
        {
            "num": "ТЕСТ-001",
            "rev": 1,
            "date": "2025-11-05",
            "company": "ТОО «Примерный Заказчик»",
            "contact": "Тестов Алексей",
            "email": "test@example.invalid",
            "subject": "Демонстрационное предложение",
            "status": "Пример",
            "total": 50000.00,
            "qty": 5,
            "lines": [
                {
                    "sku": "DEMO-100",
                    "name": "Стол лабораторный учебный",
                    "qty": 5,
                    "price": 10000.0,
                },
            ],
            "pdf": "Примеры/ТЕСТ-001.pdf",
            "excel": "Примеры/ТЕСТ-001.xlsx",
            "test": True,
            "current": True,
        },
    ]


def _sample_clients() -> list[dict]:
    return [
        {
            "company": "ООО «Северная Школа»",
            "contact": "Иванов Пётр",
            "email": "ivanov@school.example",
            "phone": "+0 000 000 00 01",
            "inn": "000000000001",
            "test": False,
        },
        {
            "company": "ТОО «Колледж Восток»",
            "contact": "Сидорова Анна",
            "email": "anna@vostok.example",
            "phone": "+0 000 000 00 02",
            "inn": "000000000002",
            "test": False,
        },
        {
            "company": "ТОО «Примерный Заказчик»",
            "contact": "Тестов Алексей",
            "email": "test@example.invalid",
            "phone": "+0 000 000 00 99",
            "inn": "000000000000",
            "test": True,
        },
    ]


_NODE_DOM_HARNESS = r"""
const fs = require("fs");
const input = JSON.parse(fs.readFileSync(0, "utf8"));

function makeElement(tagName) {
    const el = {
        tagName: String(tagName).toUpperCase(),
        className: "",
        id: "",
        type: "",
        value: "",
        checked: false,
        placeholder: "",
        htmlFor: "",
        colSpan: 1,
        attributes: {},
        children: [],
        listeners: {},
        _textContent: "",
        get firstChild() {
            return this.children.length > 0 ? this.children[0] : null;
        },
        get textContent() {
            if (this.children.length === 0) {
                return this._textContent;
            }
            return this.children.map((c) => c.textContent).join("");
        },
        set textContent(v) {
            this.children = [];
            this._textContent = v === null || v === undefined ? "" : String(v);
        },
        appendChild(child) {
            this.children.push(child);
            return child;
        },
        removeChild(child) {
            const idx = this.children.indexOf(child);
            if (idx >= 0) {
                this.children.splice(idx, 1);
            }
            return child;
        },
        setAttribute(k, v) {
            this.attributes[k] = String(v);
        },
        getAttribute(k) {
            return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null;
        },
        addEventListener(evt, fn) {
            if (!this.listeners[evt]) {
                this.listeners[evt] = [];
            }
            this.listeners[evt].push(fn);
        },
        dispatch(evt) {
            const list = this.listeners[evt] || [];
            for (const fn of list) {
                fn({ target: this });
            }
        }
    };
    return el;
}

function findAll(root, pred, out = []) {
    if (pred(root)) {
        out.push(root);
    }
    for (const c of root.children) {
        findAll(c, pred, out);
    }
    return out;
}

function runPage(jsonText, jsCode) {
    const app = makeElement("div");
    app.id = "app";
    const dataScript = makeElement("script");
    dataScript.id = "registry-data";
    dataScript.textContent = jsonText;

    const document = {
        getElementById(id) {
            if (id === "app") return app;
            if (id === "registry-data") return dataScript;
            return null;
        },
        createElement(tag) {
            return makeElement(tag);
        }
    };

    const fn = new Function("document", jsCode);
    fn(document);
    return { app, findAll };
}

function assert(cond, msg) {
    if (!cond) {
        throw new Error("ASSERTION FAILED: " + msg);
    }
}

// Сценарий 1: рабочие + предыдущая редакция + тестовый пример
{
    const { app } = runPage(input.fullJson, input.jsCode);
    const getButtons = () => findAll(app, (e) => e.tagName === "BUTTON");
    const getLinks = () => findAll(app, (e) => e.tagName === "A");
    const getTables = () => findAll(app, (e) => e.tagName === "TABLE");
    const getRows = () => {
        const tables = getTables();
        if (tables.length === 0) return [];
        const tbody = findAll(tables[0], (e) => e.tagName === "TBODY")[0];
        return tbody ? tbody.children : [];
    };

    // По умолчанию только текущие рабочие (2 строки: КП-2026-0002 ред 2 и КП-2025-0010)
    assert(getRows().length === 2, "Ожидалось 2 текущих рабочих предложения, получено " + getRows().length);
    assert(app.textContent.includes("Excel для внутренней работы"), "Нет предупреждения Excel");
    assert(!app.textContent.includes("ТЕСТ-001"), "Тестовый пример не должен показываться в Рабочих");
    assert(!app.textContent.includes("первый вариант"), "Предыдущая редакция не должна показываться по умолчанию");

    // Проверка кодирования UTF-8 путей с пробелом, # и %
    const links = getLinks();
    const pdfLink = links.find((a) => a.textContent === "PDF");
    assert(pdfLink, "Ссылка PDF не найдена");
    const href = pdfLink.getAttribute("href");
    assert(href.includes("%232") && href.includes("100%25"), "Неверное кодирование спецсимволов в PDF href: " + href);
    assert(!href.includes("#"), "Неэкранированный # в href: " + href);

    // Включаем флажок предыдущих редакций
    const prevCb = findAll(app, (e) => e.tagName === "INPUT" && e.id === "show-previous")[0];
    prevCb.checked = true;
    prevCb.dispatch("change");
    assert(getRows().length === 3, "После включения предыдущих версий ожидалось 3 строки");
    assert(app.textContent.includes("Предыдущая версия"), "Нет пометки предыдущей версии");

    // Выключаем обратно
    prevCb.checked = false;
    prevCb.dispatch("change");
    assert(getRows().length === 2, "После снятия флажка ожидалось 2 строки");

    // Фильтр по году 2025
    const yearSel = findAll(app, (e) => e.tagName === "SELECT" && e.id === "year-select")[0];
    yearSel.value = "2025";
    yearSel.dispatch("change");
    assert(getRows().length === 1, "За 2025 год ожидалось 1 предложение");
    assert(app.textContent.includes("КП-2025-0010"), "Ожидался КП-2025-0010 за 2025 год");
    yearSel.value = "";
    yearSel.dispatch("change");

    // Поиск по артикулу — должен найти КП-2025-0010 и автоматически раскрыть позиции
    const searchInput = findAll(app, (e) => e.tagName === "INPUT" && e.id === "search-input")[0];
    searchInput.value = "LAB-CHEM-7";
    searchInput.dispatch("input");
    assert(app.textContent.includes("Стол химический островной"), "Поиск по артикулу должен раскрыть позиции");
    assert(app.textContent.includes("9\u00a0100,00"), "Цена позиции должна быть отформатирована в рублях");
    searchInput.value = "";
    searchInput.dispatch("input");

    // Ручное раскрытие и сворачивание позиций
    const showPosBtn = getButtons().find((b) => b.textContent.startsWith("Показать ("));
    assert(showPosBtn, "Кнопка Показать позиции не найдена");
    showPosBtn.dispatch("click");
    assert(app.textContent.includes("Парта ученическая 2-местная"), "Позиции не раскрылись по клику");
    assert(app.textContent.includes("8\u00a0500,25"), "Цена с копейками не найдена");
    const hidePosBtn = getButtons().find((b) => b.textContent.startsWith("Скрыть ("));
    assert(hidePosBtn, "Кнопка Скрыть позиции не найдена");
    hidePosBtn.dispatch("click");
    assert(!app.textContent.includes("Парта ученическая 2-местная"), "Позиции не свернулись по клику");

    // Вкладка Тестовые
    const testTab = getButtons().find((b) => b.textContent.startsWith("Тестовые"));
    testTab.dispatch("click");
    assert(getRows().length === 1, "В Тестовых ожидалась 1 строка");
    assert(app.textContent.includes("ТЕСТ / ПРИМЕР"), "Нет пометки ТЕСТ / ПРИМЕР");

    // Переключение на Клиенты и поиск по ИНН
    const clientsBtn = getButtons().find((b) => b.textContent === "Клиенты");
    clientsBtn.dispatch("click");
    assert(app.textContent.includes("ООО «Северная Школа»"), "Рабочий клиент не показан");
    assert(!app.textContent.includes("ТОО «Примерный Заказчик»"), "Тестовый клиент не должен быть в Рабочих");
    searchInput.value = "000000000002";
    searchInput.dispatch("input");
    assert(app.textContent.includes("ТОО «Колледж Восток»"), "Поиск клиента по ИНН не сработал");
    assert(!app.textContent.includes("ООО «Северная Школа»"), "Лишний клиент не отфильтрован");

    // Переход из клиента к его предложениям (проверяем, что фильтр года сбросился)
    const openClientDocs = getButtons().find((b) => b.textContent.startsWith("Открыть ("));
    assert(openClientDocs, "Кнопка Открыть предложения клиента не найдена");
    openClientDocs.dispatch("click");
    assert(app.textContent.includes("КП-2025-0010"), "Переход к предложениям клиента не сработал");
}

// Сценарий 2: отсутствие рабочих документов — примеры видны сразу и однозначно помечены
{
    const { app } = runPage(input.examplesOnlyJson, input.jsCode);
    assert(app.textContent.includes("ТЕСТ-001"), "При отсутствии рабочих пример должен быть виден сразу");
    assert(app.textContent.includes("ТЕСТ / ПРИМЕР"), "Пример должен быть однозначно помечен");
    assert(app.textContent.includes("Рабочих предложений пока нет"), "Должно быть пояснение об отсутствии рабочих");
}

// Сценарий 3: защита от опасных URL (javascript:, https:, //, C:/, \)
{
    const { app } = runPage(input.evilJson, input.jsCode);
    const links = findAll(app, (e) => e.tagName === "A");
    assert(links.length === 0, "Опасные ссылки должны быть заблокированы, найдено ссылок: " + links.length);
    const imgs = findAll(app, (e) => e.tagName === "IMG" || e.tagName === "SVG");
    assert(imgs.length === 0, "Инъекция создала HTML-теги вместо textContent");
}

process.stdout.write("NODE_OK");
"""


class TestIndexPage(unittest.TestCase):
    def test_basic_html_structure_and_payload(self) -> None:
        html_out = indexpage.render(_sample_docs(), _sample_clients())

        self.assertTrue(html_out.startswith("<!DOCTYPE html>"))
        self.assertIn('<html lang="ru">', html_out)
        self.assertIn("Реестр коммерческих предложений", html_out)
        self.assertIn("ТОО «TROYA»", html_out)
        self.assertIn("Excel для внутренней работы", html_out)

        payload = _extract_embedded_json(html_out)
        self.assertEqual(len(payload["docs"]), 4)
        self.assertEqual(len(payload["clients"]), 3)
        self.assertEqual(payload["docs"][0]["num"], "КП-2026-0002")
        self.assertEqual(payload["docs"][0]["rev"], 2)
        self.assertEqual(payload["docs"][0]["lines"][0]["sku"], "TR-P-01")
        self.assertEqual(payload["docs"][3]["test"], True)
        self.assertEqual(payload["clients"][0]["inn"], "000000000001")

    def test_no_external_resources_or_images(self) -> None:
        html_out = indexpage.render(_sample_docs(), _sample_clients())

        self.assertNotIn("<img", html_out.lower())
        self.assertNotIn("<svg", html_out.lower())
        self.assertNotIn("data:image", html_out.lower())
        self.assertNotIn("http://", html_out.lower())
        self.assertNotIn("https://", html_out.lower())
        self.assertNotIn("fetch(", html_out)
        self.assertNotIn("XMLHttpRequest", html_out)
        self.assertIn("default-src 'none'", html_out)

    def test_minimalist_style_rules(self) -> None:
        html_out = indexpage.render(_sample_docs(), _sample_clients())

        self.assertIn("font-family: Arial, sans-serif;", html_out)
        self.assertIn("background: #ffffff;", html_out)
        self.assertIn("color: #000000;", html_out)
        self.assertIn("background: #eeeeee;", html_out)
        self.assertIn("border: 2px solid #000000;", html_out)
        self.assertIn("border: 1px solid #666666;", html_out)
        self.assertIn("color: #0000ee;", html_out)
        self.assertIn("text-decoration: underline;", html_out)
        self.assertNotIn("text-overflow: ellipsis", html_out)
        self.assertNotIn("overflow: hidden", html_out)

    def test_xss_and_script_breakout_protection(self) -> None:
        evil_payload = '</script><img src=x onerror="alert(1)"><script>alert(2)</script>&'
        docs = [
            {
                "num": evil_payload,
                "rev": 1,
                "date": "2026-12-28",
                "company": "<b>Компания</b> & Co",
                "contact": evil_payload,
                "email": "a@b.c",
                "subject": "<!-- коммент --> \u2028 \u2029",
                "status": "Подготовлено",
                "total": 100.0,
                "qty": 1,
                "lines": [
                    {"sku": "<svg/onload=alert(1)>", "name": evil_payload, "qty": 1, "price": 100.0}
                ],
                "pdf": "javascript:alert(1)",
                "excel": "https://evil.example/a.xlsx",
                "test": False,
                "current": True,
            }
        ]
        clients = [
            {
                "company": evil_payload,
                "contact": "<i>Контакт</i>",
                "email": "x@y.z",
                "phone": "+7",
                "inn": "111",
                "test": False,
            }
        ]

        html_out = indexpage.render(docs, clients)

        self.assertEqual(html_out.count("</script>"), 2)
        self.assertNotIn("<img src=x", html_out)
        self.assertNotIn("<svg/onload=", html_out)
        self.assertNotIn("innerHTML", html_out)
        self.assertNotIn("outerHTML", html_out)
        self.assertNotIn("insertAdjacentHTML", html_out)
        self.assertNotIn("document.write", html_out)
        self.assertIn("textContent", html_out)

        decoded = _extract_embedded_json(html_out)
        self.assertEqual(decoded["docs"][0]["num"], evil_payload)
        self.assertEqual(decoded["docs"][0]["subject"], "<!-- коммент --> \u2028 \u2029")
        self.assertEqual(decoded["clients"][0]["company"], evil_payload)

    def test_no_colons_in_russian_ui_strings(self) -> None:
        html_out = indexpage.render([], [])
        js_code = _extract_inline_js(html_out)

        cyrillic_strings = re.findall(r'"([^"\n]*[А-Яа-яЁё][^"\n]*)"', js_code)
        self.assertTrue(len(cyrillic_strings) > 10)
        for text in cyrillic_strings:
            self.assertNotIn(":", text, f"Найдено двоеточие в тексте интерфейса: {text!r}")

        # Проверяем также статический HTML за пределами <style> и <script>
        static_html = re.sub(r"<style>.*?</style>", "", html_out, flags=re.DOTALL)
        static_html = re.sub(r"<script[^>]*>.*?</script>", "", static_html, flags=re.DOTALL)
        static_texts = re.findall(r">([^<]+)<", static_html)
        for text in static_texts:
            self.assertNotIn(":", text, f"Найдено двоеточие в статическом тексте: {text!r}")

    def test_examples_only_and_empty_inputs(self) -> None:
        examples_only = [d for d in _sample_docs() if d["test"]]
        example_clients = [c for c in _sample_clients() if c["test"]]

        html_examples = indexpage.render(examples_only, example_clients)
        payload = _extract_embedded_json(html_examples)
        self.assertEqual(len(payload["docs"]), 1)
        self.assertTrue(payload["docs"][0]["test"])
        self.assertIn("ТЕСТ / ПРИМЕР", html_examples)
        self.assertIn("Показать тестовые примеры", html_examples)

        html_empty = indexpage.render([], [])
        empty_payload = _extract_embedded_json(html_empty)
        self.assertEqual(empty_payload, {"docs": [], "clients": []})

    def test_rejects_non_finite_numbers(self) -> None:
        bad_doc = _sample_docs()[0]
        bad_doc["total"] = math.nan
        with self.assertRaises(ValueError):
            indexpage.render([bad_doc], [])

        bad_doc_inf = _sample_docs()[0]
        bad_doc_inf["lines"][0]["price"] = math.inf
        with self.assertRaises(ValueError):
            indexpage.render([bad_doc_inf], [])

    def test_utf8_relative_paths_preserved_in_json(self) -> None:
        docs = _sample_docs()
        docs[0]["pdf"] = "2026/КП #1/Файл (ООО «Ромашка»).pdf"
        docs[0]["excel"] = "2026/КП #1/Расчёт 100%.xlsx"

        html_out = indexpage.render(docs, _sample_clients())
        payload = _extract_embedded_json(html_out)
        self.assertEqual(payload["docs"][0]["pdf"], "2026/КП #1/Файл (ООО «Ромашка»).pdf")
        self.assertEqual(payload["docs"][0]["excel"], "2026/КП #1/Расчёт 100%.xlsx")

    @unittest.skipUnless(shutil.which("node"), "Node.js недоступен для проверки встроенного JS")
    def test_inline_js_behavior_in_node(self) -> None:
        full_html = indexpage.render(_sample_docs(), _sample_clients())
        examples_html = indexpage.render(
            [d for d in _sample_docs() if d["test"]],
            [c for c in _sample_clients() if c["test"]],
        )
        evil_docs = [
            {
                "num": '</script><img src=x onerror="alert(1)">',
                "rev": 1,
                "date": "2026-12-28",
                "company": "<svg/onload=alert(1)>",
                "contact": "Контакт",
                "email": "a@b.c",
                "subject": "Тема",
                "status": "Подготовлено",
                "total": 10.0,
                "qty": 1,
                "lines": [],
                "pdf": "javascript:alert(1)",
                "excel": "//evil.example/file.xlsx",
                "test": False,
                "current": True,
            },
            {
                "num": "КП-2026-9999",
                "rev": 1,
                "date": "2026-12-28",
                "company": "Компания 2",
                "contact": "Контакт",
                "email": "a@b.c",
                "subject": "Тема",
                "status": "Подготовлено",
                "total": 10.0,
                "qty": 1,
                "lines": [],
                "pdf": "C:/Windows/win.ini",
                "excel": "sub\\file.xlsx",
                "test": False,
                "current": True,
            },
        ]
        evil_html = indexpage.render(evil_docs, [])

        payload = {
            "jsCode": _extract_inline_js(full_html),
            "fullJson": json.dumps(_extract_embedded_json(full_html), ensure_ascii=False),
            "examplesOnlyJson": json.dumps(
                _extract_embedded_json(examples_html), ensure_ascii=False
            ),
            "evilJson": json.dumps(_extract_embedded_json(evil_html), ensure_ascii=False),
        }

        proc = subprocess.run(
            ["node", "-e", _NODE_DOM_HARNESS],
            input=json.dumps(payload, ensure_ascii=False),
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Ошибка выполнения JS в Node:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
        )
        self.assertEqual(proc.stdout, "NODE_OK")


if __name__ == "__main__":
    unittest.main()

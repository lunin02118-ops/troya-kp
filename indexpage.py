"""Генератор автономной HTML-страницы реестра коммерческих предложений ТОО «TROYA»."""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from typing import Any


def _as_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _as_int(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("Ожидалось целое число, получено логическое значение")
    return int(value)


def _as_float(value: Any) -> float:
    if isinstance(value, bool):
        raise ValueError("Ожидалось число, получено логическое значение")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError("Числовое значение должно быть конечным")
    return num


def _normalize_line(line: dict[str, Any]) -> dict[str, Any]:
    return {
        "sku": _as_str(line.get("sku", "")),
        "name": _as_str(line.get("name", "")),
        "qty": _as_int(line.get("qty", 0)),
        "price": _as_float(line.get("price", 0.0)),
    }


def _normalize_doc(doc: dict[str, Any]) -> dict[str, Any]:
    raw_lines = doc.get("lines") or []
    return {
        "num": _as_str(doc.get("num", "")),
        "rev": _as_int(doc.get("rev", 1)),
        "date": _as_str(doc.get("date", "")),
        "company": _as_str(doc.get("company", "")),
        "contact": _as_str(doc.get("contact", "")),
        "email": _as_str(doc.get("email", "")),
        "subject": _as_str(doc.get("subject", "")),
        "status": _as_str(doc.get("status", "")),
        "total": _as_float(doc.get("total", 0.0)),
        "qty": _as_int(doc.get("qty", 0)),
        "lines": [_normalize_line(item) for item in raw_lines],
        "pdf": _as_str(doc.get("pdf", "")),
        "excel": _as_str(doc.get("excel", "")),
        "test": bool(doc.get("test", False)),
        "current": bool(doc.get("current", False)),
    }


def _normalize_client(client: dict[str, Any]) -> dict[str, Any]:
    return {
        "company": _as_str(client.get("company", "")),
        "contact": _as_str(client.get("contact", "")),
        "email": _as_str(client.get("email", "")),
        "phone": _as_str(client.get("phone", "")),
        "inn": _as_str(client.get("inn", "")),
        "test": bool(client.get("test", False)),
    }


def _safe_json_dumps(data: Any) -> str:
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


_CSS = """\
* {
    box-sizing: border-box;
    font-family: Arial, sans-serif;
}
html, body {
    margin: 0;
    padding: 0;
    background: #ffffff;
    color: #000000;
    font-family: Arial, sans-serif;
    font-size: 13px;
    line-height: 1.4;
}
.page {
    max-width: 1600px;
    margin: 0 auto;
    padding: 16px 20px 32px 20px;
}
.page-header {
    background: #eeeeee;
    border: 2px solid #000000;
    padding: 12px 16px;
    margin-bottom: 14px;
}
.page-title {
    margin: 0 0 2px 0;
    font-size: 20px;
    font-weight: bold;
    color: #000000;
}
.page-org {
    margin: 0;
    font-size: 13px;
    color: #000000;
}
.toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 12px 20px;
    align-items: center;
    margin-bottom: 10px;
}
.btn-group {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
}
.group-label {
    font-weight: bold;
    margin-right: 4px;
}
button, input, select {
    font-family: Arial, sans-serif;
    font-size: 13px;
    color: #000000;
    background: #ffffff;
}
.tab-btn, .action-btn {
    padding: 5px 10px;
    border: 1px solid #666666;
    background: #ffffff;
    color: #000000;
    cursor: pointer;
    line-height: 1.3;
}
.tab-btn.is-active {
    border: 2px solid #000000;
    font-weight: bold;
}
.filters-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px 16px;
    align-items: center;
    margin-bottom: 10px;
    padding: 8px 10px;
    border: 1px solid #666666;
    background: #ffffff;
}
.filter-field {
    display: inline-flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
}
.filter-field label {
    font-weight: bold;
}
.search-input {
    width: 300px;
    max-width: 100%;
    padding: 4px 8px;
    border: 1px solid #666666;
}
.year-select {
    padding: 4px 8px;
    border: 1px solid #666666;
}
.checkbox-field {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
}
.checkbox-field input {
    margin: 0;
}
.notice-box {
    border: 1px solid #000000;
    padding: 7px 10px;
    margin-bottom: 10px;
    background: #ffffff;
    color: #000000;
}
.notice-strong {
    font-weight: bold;
}
.status-line {
    margin: 0 0 8px 0;
    font-size: 13px;
}
.table-wrap {
    width: 100%;
    overflow-x: auto;
}
table.data-table {
    width: 100%;
    border-collapse: collapse;
    border: 2px solid #000000;
    background: #ffffff;
}
table.data-table th,
table.data-table td {
    border: 1px solid #666666;
    padding: 6px 8px;
    text-align: left;
    vertical-align: top;
    color: #000000;
    overflow-wrap: break-word;
    overflow-wrap: anywhere;
    word-break: normal;
}
table.data-table thead th {
    background: #eeeeee;
    font-weight: bold;
}
table.data-table td.num-col,
table.data-table th.num-col {
    text-align: right;
}
.cell-primary {
    font-weight: bold;
}
.cell-sub {
    margin-top: 3px;
}
.marker-box {
    display: inline-block;
    margin-top: 4px;
    padding: 1px 5px;
    border: 1px solid #000000;
    font-size: 11px;
    font-weight: bold;
    background: #ffffff;
    color: #000000;
}
.files-list {
    display: flex;
    flex-direction: column;
    gap: 4px;
}
.file-note {
    font-size: 11px;
    margin-top: 2px;
}
a, a:visited {
    color: #0000ee;
    text-decoration: underline;
}
.link-btn {
    border: 0;
    padding: 0;
    background: #ffffff;
    color: #0000ee;
    text-decoration: underline;
    cursor: pointer;
    font-family: Arial, sans-serif;
    font-size: 13px;
    text-align: left;
}
.detail-cell {
    padding: 10px 12px;
    background: #ffffff;
}
.detail-title {
    font-weight: bold;
    margin: 0 0 8px 0;
}
table.lines-table {
    width: 100%;
    border-collapse: collapse;
    border: 2px solid #000000;
    background: #ffffff;
}
table.lines-table th,
table.lines-table td {
    border: 1px solid #666666;
    padding: 5px 8px;
    text-align: left;
    vertical-align: top;
    color: #000000;
    overflow-wrap: break-word;
    overflow-wrap: anywhere;
    word-break: normal;
}
table.lines-table thead th {
    background: #eeeeee;
    font-weight: bold;
}
table.lines-table th.num-col,
table.lines-table td.num-col {
    text-align: right;
}
.empty-box {
    border: 2px solid #000000;
    padding: 16px;
    background: #ffffff;
    color: #000000;
}
.empty-box p {
    margin: 0 0 10px 0;
}
.empty-box p:last-child {
    margin-bottom: 0;
}
.is-hidden {
    display: none;
}
"""

_JS = """\
(function () {
    "use strict";

    var dataEl = document.getElementById("registry-data");
    var payload = { docs: [], clients: [] };
    if (dataEl && dataEl.textContent) {
        try {
            payload = JSON.parse(dataEl.textContent);
        } catch (err) {
            payload = { docs: [], clients: [] };
        }
    }

    var allDocs = Array.isArray(payload.docs) ? payload.docs : [];
    var allClients = Array.isArray(payload.clients) ? payload.clients : [];

    var i;
    for (i = 0; i < allDocs.length; i += 1) {
        allDocs[i]._idx = i;
    }

    function hasAny(list, predicate) {
        for (var idx = 0; idx < list.length; idx += 1) {
            if (predicate(list[idx])) {
                return true;
            }
        }
        return false;
    }

    var hasWorkingDocs = hasAny(allDocs, function (d) { return !d.test; });
    var hasTestDocs = hasAny(allDocs, function (d) { return !!d.test; });
    var hasWorkingClients = hasAny(allClients, function (c) { return !c.test; });
    var hasTestClients = hasAny(allClients, function (c) { return !!c.test; });

    var state = {
        view: "docs",
        docsScope: (!hasWorkingDocs && hasTestDocs) ? "test" : "work",
        clientsScope: (!hasWorkingClients && hasTestClients) ? "test" : "work",
        query: "",
        year: "",
        showPrevious: false,
        expanded: {}
    };

    var appEl = document.getElementById("app");

    function clearEl(el) {
        while (el.firstChild) {
            el.removeChild(el.firstChild);
        }
    }

    function createEl(tag, className, text) {
        var el = document.createElement(tag);
        if (className) {
            el.className = className;
        }
        if (text !== undefined && text !== null) {
            el.textContent = String(text);
        }
        return el;
    }

    function formatInt(val) {
        var num = Number(val);
        if (!isFinite(num)) {
            return "0";
        }
        var sign = num < 0 ? "-" : "";
        var digits = String(Math.round(Math.abs(num)));
        return sign + digits.replace(/\\B(?=(\\d{3})+(?!\\d))/g, "\\u00a0");
    }

    function formatRubles(val) {
        var num = Number(val);
        if (!isFinite(num)) {
            return "0,00";
        }
        var sign = num < 0 ? "-" : "";
        var fixed = Math.abs(num).toFixed(2);
        var parts = fixed.split(".");
        var intPart = parts[0].replace(/\\B(?=(\\d{3})+(?!\\d))/g, "\\u00a0");
        return sign + intPart + "," + parts[1];
    }

    function formatDate(iso) {
        if (typeof iso !== "string") {
            return "";
        }
        var trimmed = iso.trim();
        var match = /^(\\d{4})-(\\d{2})-(\\d{2})$/.exec(trimmed);
        if (!match) {
            return trimmed;
        }
        return match[3] + "." + match[2] + "." + match[1];
    }

    function extractYear(iso) {
        if (typeof iso !== "string") {
            return "";
        }
        var match = /^(\\d{4})-/.exec(iso.trim());
        return match ? match[1] : "";
    }

    function safeRelativeHref(rawPath) {
        if (typeof rawPath !== "string") {
            return null;
        }
        var trimmed = rawPath.trim();
        if (!trimmed) {
            return null;
        }
        if (/[\\u0000-\\u001f\\u007f]/.test(trimmed)) {
            return null;
        }
        if (trimmed.indexOf("\\\\") !== -1) {
            return null;
        }
        if (trimmed.charAt(0) === "/") {
            return null;
        }
        if (/^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(trimmed)) {
            return null;
        }
        var segments = trimmed.split("/");
        if (segments.length === 0 || segments[0].indexOf(":") !== -1) {
            return null;
        }
        var encoded = [];
        for (var idx = 0; idx < segments.length; idx += 1) {
            var seg = segments[idx];
            if (seg === "") {
                return null;
            }
            if (seg === "." || seg === "..") {
                encoded.push(seg);
            } else {
                encoded.push(encodeURIComponent(seg));
            }
        }
        return encoded.join("/");
    }

    function tokenizeQuery(query) {
        var trimmed = (query || "").trim().toLowerCase();
        if (!trimmed) {
            return [];
        }
        return trimmed.split(/\\s+/).filter(Boolean);
    }

    function getAvailableYears() {
        var map = {};
        var years = [];
        for (var idx = 0; idx < allDocs.length; idx += 1) {
            var y = extractYear(allDocs[idx].date);
            if (y && !map[y]) {
                map[y] = true;
                years.push(y);
            }
        }
        years.sort(function (a, b) {
            return b.localeCompare(a);
        });
        return years;
    }

    function docMatchesScope(doc, scope) {
        if (scope === "work") {
            return !doc.test;
        }
        if (scope === "test") {
            return !!doc.test;
        }
        return true;
    }

    function clientMatchesScope(client, scope) {
        if (scope === "work") {
            return !client.test;
        }
        if (scope === "test") {
            return !!client.test;
        }
        return true;
    }

    function matchDocQuery(doc, tokens) {
        if (tokens.length === 0) {
            return { matched: true, matchedInLines: false };
        }
        var topText = [
            doc.num,
            String(doc.rev),
            doc.date,
            formatDate(doc.date),
            doc.company,
            doc.contact,
            doc.email,
            doc.subject,
            doc.status
        ].join(" ").toLowerCase();

        var linesParts = [];
        var lines = Array.isArray(doc.lines) ? doc.lines : [];
        for (var idx = 0; idx < lines.length; idx += 1) {
            linesParts.push(lines[idx].sku || "");
            linesParts.push(lines[idx].name || "");
        }
        var linesText = linesParts.join(" ").toLowerCase();
        var fullText = topText + " " + linesText;

        var matchedInLines = false;
        for (var t = 0; t < tokens.length; t += 1) {
            var tok = tokens[t];
            if (fullText.indexOf(tok) === -1) {
                return { matched: false, matchedInLines: false };
            }
            if (topText.indexOf(tok) === -1 && linesText.indexOf(tok) !== -1) {
                matchedInLines = true;
            }
        }
        return { matched: true, matchedInLines: matchedInLines };
    }

    function matchClientQuery(client, tokens) {
        if (tokens.length === 0) {
            return true;
        }
        var fullText = [
            client.company,
            client.contact,
            client.email,
            client.phone,
            client.inn
        ].join(" ").toLowerCase();

        for (var t = 0; t < tokens.length; t += 1) {
            if (fullText.indexOf(tokens[t]) === -1) {
                return false;
            }
        }
        return true;
    }

    function countDocsForScope(scope) {
        var count = 0;
        for (var idx = 0; idx < allDocs.length; idx += 1) {
            var d = allDocs[idx];
            if (!state.showPrevious && !d.current) {
                continue;
            }
            if (docMatchesScope(d, scope)) {
                count += 1;
            }
        }
        return count;
    }

    function countClientsForScope(scope) {
        var count = 0;
        for (var idx = 0; idx < allClients.length; idx += 1) {
            if (clientMatchesScope(allClients[idx], scope)) {
                count += 1;
            }
        }
        return count;
    }

    function countClientDocs(company, isTest) {
        var key = (company || "").trim().toLowerCase();
        if (!key) {
            return 0;
        }
        var count = 0;
        for (var idx = 0; idx < allDocs.length; idx += 1) {
            var d = allDocs[idx];
            if (!!d.test !== !!isTest) {
                continue;
            }
            if (!state.showPrevious && !d.current) {
                continue;
            }
            if ((d.company || "").trim().toLowerCase() === key) {
                count += 1;
            }
        }
        return count;
    }

    // Построение постоянной панели управления (чтобы ввод поиска не терял фокус)
    var pageEl = createEl("div", "page");

    var headerEl = createEl("header", "page-header");
    headerEl.appendChild(createEl("h1", "page-title", "Реестр коммерческих предложений"));
    headerEl.appendChild(createEl("p", "page-org", "ТОО «TROYA»"));
    pageEl.appendChild(headerEl);

    var toolbarEl = createEl("div", "toolbar");

    var viewGroup = createEl("div", "btn-group");
    viewGroup.appendChild(createEl("span", "group-label", "Раздел"));
    var btnViewDocs = createEl("button", "tab-btn", "Предложения");
    btnViewDocs.type = "button";
    var btnViewClients = createEl("button", "tab-btn", "Клиенты");
    btnViewClients.type = "button";
    viewGroup.appendChild(btnViewDocs);
    viewGroup.appendChild(btnViewClients);
    toolbarEl.appendChild(viewGroup);

    var scopeGroup = createEl("div", "btn-group");
    scopeGroup.appendChild(createEl("span", "group-label", "Показать"));
    var btnScopeWork = createEl("button", "tab-btn", "Рабочие");
    btnScopeWork.type = "button";
    var btnScopeTest = createEl("button", "tab-btn", "Тестовые");
    btnScopeTest.type = "button";
    var btnScopeAll = createEl("button", "tab-btn", "Все");
    btnScopeAll.type = "button";
    scopeGroup.appendChild(btnScopeWork);
    scopeGroup.appendChild(btnScopeTest);
    scopeGroup.appendChild(btnScopeAll);
    toolbarEl.appendChild(scopeGroup);

    pageEl.appendChild(toolbarEl);

    var filtersBar = createEl("div", "filters-bar");

    var searchField = createEl("div", "filter-field");
    var searchLabel = createEl("label", "", "Поиск");
    searchLabel.htmlFor = "search-input";
    var searchInput = createEl("input", "search-input");
    searchInput.type = "search";
    searchInput.id = "search-input";
    searchInput.placeholder = "Номер, клиент, контакт, тема, артикул";
    searchField.appendChild(searchLabel);
    searchField.appendChild(searchInput);
    filtersBar.appendChild(searchField);

    var yearField = createEl("div", "filter-field");
    var yearLabel = createEl("label", "", "Год");
    yearLabel.htmlFor = "year-select";
    var yearSelect = createEl("select", "year-select");
    yearSelect.id = "year-select";
    yearSelect.appendChild(createEl("option", "", "Все годы"));
    yearSelect.firstChild.value = "";
    var yearsList = getAvailableYears();
    for (i = 0; i < yearsList.length; i += 1) {
        var opt = createEl("option", "", yearsList[i]);
        opt.value = yearsList[i];
        yearSelect.appendChild(opt);
    }
    yearField.appendChild(yearLabel);
    yearField.appendChild(yearSelect);
    filtersBar.appendChild(yearField);

    var prevLabel = createEl("label", "checkbox-field");
    var prevCheckbox = createEl("input", "");
    prevCheckbox.type = "checkbox";
    prevCheckbox.id = "show-previous";
    prevLabel.appendChild(prevCheckbox);
    prevLabel.appendChild(createEl("span", "", "Показать предыдущие редакции"));
    filtersBar.appendChild(prevLabel);

    var resetBtn = createEl("button", "action-btn", "Сбросить фильтры");
    resetBtn.type = "button";
    filtersBar.appendChild(resetBtn);

    pageEl.appendChild(filtersBar);

    var noticesContainer = createEl("div", "");
    pageEl.appendChild(noticesContainer);

    var statusLine = createEl("p", "status-line", "");
    pageEl.appendChild(statusLine);

    var contentContainer = createEl("div", "table-wrap");
    pageEl.appendChild(contentContainer);

    clearEl(appEl);
    appEl.appendChild(pageEl);

    function currentScope() {
        return state.view === "docs" ? state.docsScope : state.clientsScope;
    }

    function setScope(scope) {
        if (state.view === "docs") {
            state.docsScope = scope;
        } else {
            state.clientsScope = scope;
        }
        renderView();
    }

    btnViewDocs.addEventListener("click", function () {
        state.view = "docs";
        renderView();
    });
    btnViewClients.addEventListener("click", function () {
        state.view = "clients";
        renderView();
    });
    btnScopeWork.addEventListener("click", function () { setScope("work"); });
    btnScopeTest.addEventListener("click", function () { setScope("test"); });
    btnScopeAll.addEventListener("click", function () { setScope("all"); });

    searchInput.addEventListener("input", function () {
        state.query = searchInput.value;
        renderView();
    });
    yearSelect.addEventListener("change", function () {
        state.year = yearSelect.value;
        renderView();
    });
    prevCheckbox.addEventListener("change", function () {
        state.showPrevious = prevCheckbox.checked;
        renderView();
    });
    resetBtn.addEventListener("click", function () {
        state.query = "";
        state.year = "";
        searchInput.value = "";
        yearSelect.value = "";
        renderView();
    });

    function buildLinesSubTable(doc) {
        var wrap = createEl("div", "");
        wrap.appendChild(createEl(
            "p",
            "detail-title",
            "Позиции предложения " + doc.num + " (ред. " + doc.rev + ")"
        ));

        var lines = Array.isArray(doc.lines) ? doc.lines : [];
        if (lines.length === 0) {
            wrap.appendChild(createEl("p", "", "Список позиций пуст."));
            return wrap;
        }

        var table = createEl("table", "lines-table");
        var thead = createEl("thead", "");
        var headRow = createEl("tr", "");
        headRow.appendChild(createEl("th", "num-col", "№"));
        headRow.appendChild(createEl("th", "", "Артикул"));
        headRow.appendChild(createEl("th", "", "Наименование"));
        headRow.appendChild(createEl("th", "num-col", "Кол-во"));
        headRow.appendChild(createEl("th", "num-col", "Цена, руб."));
        thead.appendChild(headRow);
        table.appendChild(thead);

        var tbody = createEl("tbody", "");
        for (var idx = 0; idx < lines.length; idx += 1) {
            var item = lines[idx];
            var tr = createEl("tr", "");
            tr.appendChild(createEl("td", "num-col", String(idx + 1)));
            tr.appendChild(createEl("td", "", item.sku || "—"));
            tr.appendChild(createEl("td", "", item.name || "—"));
            tr.appendChild(createEl("td", "num-col", formatInt(item.qty)));
            tr.appendChild(createEl("td", "num-col", formatRubles(item.price)));
            tbody.appendChild(tr);
        }
        table.appendChild(tbody);
        wrap.appendChild(table);
        return wrap;
    }

    function renderNotices() {
        clearEl(noticesContainer);

        if (state.view === "docs") {
            var excelNotice = createEl("div", "notice-box");
            excelNotice.appendChild(createEl("span", "notice-strong", "Excel для внутренней работы. "));
            excelNotice.appendChild(createEl("span", "", "Клиенту направлять только PDF."));
            noticesContainer.appendChild(excelNotice);

            if (!hasWorkingDocs && hasTestDocs) {
                var exampleNotice = createEl("div", "notice-box");
                exampleNotice.appendChild(createEl(
                    "span",
                    "",
                    "Рабочих предложений пока нет. Ниже доступны тестовые примеры, они помечены как ТЕСТ / ПРИМЕР и не относятся к реальным продажам."
                ));
                noticesContainer.appendChild(exampleNotice);
            }
        } else {
            if (!hasWorkingClients && hasTestClients) {
                var clientExampleNotice = createEl("div", "notice-box");
                clientExampleNotice.appendChild(createEl(
                    "span",
                    "",
                    "Рабочих клиентов пока нет. Ниже доступны тестовые примеры, они помечены как ТЕСТ / ПРИМЕР."
                ));
                noticesContainer.appendChild(clientExampleNotice);
            }
        }
    }

    function renderDocsTable() {
        var tokens = tokenizeQuery(state.query);
        var scope = state.docsScope;
        var filtered = [];

        for (var idx = 0; idx < allDocs.length; idx += 1) {
            var doc = allDocs[idx];
            if (!state.showPrevious && !doc.current) {
                continue;
            }
            if (!docMatchesScope(doc, scope)) {
                continue;
            }
            if (state.year && extractYear(doc.date) !== state.year) {
                continue;
            }
            var res = matchDocQuery(doc, tokens);
            if (!res.matched) {
                continue;
            }
            filtered.push({ doc: doc, matchedInLines: res.matchedInLines });
        }

        statusLine.textContent = "Показано предложений " + formatInt(filtered.length);
        clearEl(contentContainer);

        if (filtered.length === 0) {
            var emptyBox = createEl("div", "empty-box");
            if (allDocs.length === 0) {
                emptyBox.appendChild(createEl("p", "", "Предложений в реестре нет."));
            } else if (scope === "work" && !hasWorkingDocs && hasTestDocs) {
                emptyBox.appendChild(createEl("p", "", "Рабочих предложений пока нет."));
                var showTestBtn = createEl("button", "action-btn", "Показать тестовые примеры");
                showTestBtn.type = "button";
                showTestBtn.addEventListener("click", function () {
                    setScope("test");
                });
                emptyBox.appendChild(showTestBtn);
            } else if (
                !state.showPrevious &&
                !state.query &&
                !state.year &&
                hasAny(allDocs, function (d) { return docMatchesScope(d, scope) && !d.current; })
            ) {
                emptyBox.appendChild(createEl(
                    "p",
                    "",
                    "Текущих версий нет. Включите флажок Показать предыдущие редакции."
                ));
            } else {
                emptyBox.appendChild(createEl("p", "", "По заданным условиям ничего не найдено."));
                var clearBtn = createEl("button", "action-btn", "Сбросить фильтры");
                clearBtn.type = "button";
                clearBtn.addEventListener("click", function () {
                    state.query = "";
                    state.year = "";
                    searchInput.value = "";
                    yearSelect.value = "";
                    renderView();
                });
                emptyBox.appendChild(clearBtn);
            }
            contentContainer.appendChild(emptyBox);
            return;
        }

        var table = createEl("table", "data-table");
        var thead = createEl("thead", "");
        var headRow = createEl("tr", "");
        var headers = [
            { text: "Номер", cls: "" },
            { text: "Ред.", cls: "num-col" },
            { text: "Дата", cls: "" },
            { text: "Клиент", cls: "" },
            { text: "Контакт", cls: "" },
            { text: "Предмет", cls: "" },
            { text: "Статус", cls: "" },
            { text: "Кол-во", cls: "num-col" },
            { text: "Сумма, руб.", cls: "num-col" },
            { text: "Позиции", cls: "" },
            { text: "Файлы", cls: "" }
        ];
        for (var h = 0; h < headers.length; h += 1) {
            headRow.appendChild(createEl("th", headers[h].cls, headers[h].text));
        }
        thead.appendChild(headRow);
        table.appendChild(thead);

        var tbody = createEl("tbody", "");

        for (var r = 0; r < filtered.length; r += 1) {
            (function (entry) {
                var doc = entry.doc;
                var lines = Array.isArray(doc.lines) ? doc.lines : [];
                var explicitState = state.expanded[doc._idx];
                var isExpanded = explicitState !== undefined ? explicitState : entry.matchedInLines;

                var tr = createEl("tr", "");

                var tdNum = createEl("td", "");
                tdNum.appendChild(createEl("div", "cell-primary", doc.num || "—"));
                if (doc.test) {
                    tdNum.appendChild(createEl("div", "marker-box", "ТЕСТ / ПРИМЕР"));
                }
                if (!doc.current) {
                    tdNum.appendChild(createEl("div", "marker-box", "Предыдущая версия"));
                }
                tr.appendChild(tdNum);

                tr.appendChild(createEl("td", "num-col", String(doc.rev)));
                tr.appendChild(createEl("td", "", formatDate(doc.date) || "—"));
                tr.appendChild(createEl("td", "", doc.company || "—"));

                var tdContact = createEl("td", "");
                if (doc.contact) {
                    tdContact.appendChild(createEl("div", "", doc.contact));
                }
                if (doc.email) {
                    tdContact.appendChild(createEl("div", doc.contact ? "cell-sub" : "", doc.email));
                }
                if (!doc.contact && !doc.email) {
                    tdContact.textContent = "—";
                }
                tr.appendChild(tdContact);

                tr.appendChild(createEl("td", "", doc.subject || "—"));
                tr.appendChild(createEl("td", "", doc.status || "—"));
                tr.appendChild(createEl("td", "num-col", formatInt(doc.qty)));
                tr.appendChild(createEl("td", "num-col", formatRubles(doc.total)));

                var tdLines = createEl("td", "");
                if (lines.length > 0) {
                    var toggleBtn = createEl(
                        "button",
                        "link-btn",
                        (isExpanded ? "Скрыть (" : "Показать (") + lines.length + ")"
                    );
                    toggleBtn.type = "button";
                    toggleBtn.addEventListener("click", function () {
                        state.expanded[doc._idx] = !isExpanded;
                        renderView();
                    });
                    tdLines.appendChild(toggleBtn);
                } else {
                    tdLines.textContent = "Нет позиций";
                }
                tr.appendChild(tdLines);

                var tdFiles = createEl("td", "");
                var filesWrap = createEl("div", "files-list");
                var pdfHref = safeRelativeHref(doc.pdf);
                var excelHref = safeRelativeHref(doc.excel);

                if (pdfHref) {
                    var pdfLink = createEl("a", "", "PDF");
                    pdfLink.setAttribute("href", pdfHref);
                    pdfLink.setAttribute("target", "_blank");
                    pdfLink.setAttribute("rel", "noopener");
                    filesWrap.appendChild(pdfLink);
                }
                if (excelHref) {
                    var excelItem = createEl("div", "");
                    var excelLink = createEl("a", "", "Excel");
                    excelLink.setAttribute("href", excelHref);
                    excelLink.setAttribute("target", "_blank");
                    excelLink.setAttribute("rel", "noopener");
                    excelLink.setAttribute("title", "Excel для внутренней работы");
                    excelItem.appendChild(excelLink);
                    excelItem.appendChild(createEl("div", "file-note", "Excel для внутренней работы"));
                    filesWrap.appendChild(excelItem);
                }
                if (!pdfHref && !excelHref) {
                    tdFiles.textContent = "—";
                } else {
                    tdFiles.appendChild(filesWrap);
                }
                tr.appendChild(tdFiles);

                tbody.appendChild(tr);

                if (isExpanded && lines.length > 0) {
                    var detailTr = createEl("tr", "");
                    var detailTd = createEl("td", "detail-cell");
                    detailTd.colSpan = headers.length;
                    detailTd.appendChild(buildLinesSubTable(doc));
                    detailTr.appendChild(detailTd);
                    tbody.appendChild(detailTr);
                }
            })(filtered[r]);
        }

        table.appendChild(tbody);
        contentContainer.appendChild(table);
    }

    function renderClientsTable() {
        var tokens = tokenizeQuery(state.query);
        var scope = state.clientsScope;
        var filtered = [];

        for (var idx = 0; idx < allClients.length; idx += 1) {
            var client = allClients[idx];
            if (!clientMatchesScope(client, scope)) {
                continue;
            }
            if (!matchClientQuery(client, tokens)) {
                continue;
            }
            filtered.push(client);
        }

        statusLine.textContent = "Показано клиентов " + formatInt(filtered.length);
        clearEl(contentContainer);

        if (filtered.length === 0) {
            var emptyBox = createEl("div", "empty-box");
            if (allClients.length === 0) {
                emptyBox.appendChild(createEl("p", "", "Клиентов в реестре нет."));
            } else if (scope === "work" && !hasWorkingClients && hasTestClients) {
                emptyBox.appendChild(createEl("p", "", "Рабочих клиентов пока нет."));
                var showTestBtn = createEl("button", "action-btn", "Показать тестовые примеры");
                showTestBtn.type = "button";
                showTestBtn.addEventListener("click", function () {
                    setScope("test");
                });
                emptyBox.appendChild(showTestBtn);
            } else {
                emptyBox.appendChild(createEl("p", "", "По заданным условиям ничего не найдено."));
                var clearBtn = createEl("button", "action-btn", "Сбросить фильтры");
                clearBtn.type = "button";
                clearBtn.addEventListener("click", function () {
                    state.query = "";
                    searchInput.value = "";
                    renderView();
                });
                emptyBox.appendChild(clearBtn);
            }
            contentContainer.appendChild(emptyBox);
            return;
        }

        var table = createEl("table", "data-table");
        var thead = createEl("thead", "");
        var headRow = createEl("tr", "");
        var headers = [
            "Организация",
            "Контакт",
            "Электронная почта",
            "Телефон",
            "ИНН",
            "Предложения"
        ];
        for (var h = 0; h < headers.length; h += 1) {
            headRow.appendChild(createEl("th", "", headers[h]));
        }
        thead.appendChild(headRow);
        table.appendChild(thead);

        var tbody = createEl("tbody", "");

        for (var r = 0; r < filtered.length; r += 1) {
            (function (client) {
                var tr = createEl("tr", "");

                var tdCompany = createEl("td", "");
                tdCompany.appendChild(createEl("div", "cell-primary", client.company || "—"));
                if (client.test) {
                    tdCompany.appendChild(createEl("div", "marker-box", "ТЕСТ / ПРИМЕР"));
                }
                tr.appendChild(tdCompany);

                tr.appendChild(createEl("td", "", client.contact || "—"));
                tr.appendChild(createEl("td", "", client.email || "—"));
                tr.appendChild(createEl("td", "", client.phone || "—"));
                tr.appendChild(createEl("td", "", client.inn || "—"));

                var tdDocs = createEl("td", "");
                var docCount = countClientDocs(client.company, client.test);
                if (docCount > 0 && client.company) {
                    var openBtn = createEl("button", "link-btn", "Открыть (" + docCount + ")");
                    openBtn.type = "button";
                    openBtn.addEventListener("click", function () {
                        state.view = "docs";
                        state.docsScope = client.test ? "test" : "work";
                        state.year = "";
                        yearSelect.value = "";
                        state.query = client.company;
                        searchInput.value = client.company;
                        renderView();
                    });
                    tdDocs.appendChild(openBtn);
                } else {
                    tdDocs.textContent = "—";
                }
                tr.appendChild(tdDocs);

                tbody.appendChild(tr);
            })(filtered[r]);
        }

        table.appendChild(tbody);
        contentContainer.appendChild(table);
    }

    function updateControls() {
        var isDocs = state.view === "docs";
        var scope = currentScope();

        btnViewDocs.className = "tab-btn" + (isDocs ? " is-active" : "");
        btnViewClients.className = "tab-btn" + (!isDocs ? " is-active" : "");
        btnViewDocs.setAttribute("aria-pressed", isDocs ? "true" : "false");
        btnViewClients.setAttribute("aria-pressed", !isDocs ? "true" : "false");

        var workCount = isDocs ? countDocsForScope("work") : countClientsForScope("work");
        var testCount = isDocs ? countDocsForScope("test") : countClientsForScope("test");
        var allCount = isDocs ? countDocsForScope("all") : countClientsForScope("all");

        btnScopeWork.textContent = "Рабочие (" + workCount + ")";
        btnScopeTest.textContent = "Тестовые (" + testCount + ")";
        btnScopeAll.textContent = "Все (" + allCount + ")";

        btnScopeWork.className = "tab-btn" + (scope === "work" ? " is-active" : "");
        btnScopeTest.className = "tab-btn" + (scope === "test" ? " is-active" : "");
        btnScopeAll.className = "tab-btn" + (scope === "all" ? " is-active" : "");

        btnScopeWork.setAttribute("aria-pressed", scope === "work" ? "true" : "false");
        btnScopeTest.setAttribute("aria-pressed", scope === "test" ? "true" : "false");
        btnScopeAll.setAttribute("aria-pressed", scope === "all" ? "true" : "false");

        yearField.className = "filter-field" + (isDocs ? "" : " is-hidden");
        prevLabel.className = "checkbox-field" + (isDocs ? "" : " is-hidden");
        searchInput.placeholder = isDocs
            ? "Номер, клиент, контакт, тема, артикул"
            : "Организация, контакт, почта, телефон, ИНН";
    }

    function renderView() {
        updateControls();
        renderNotices();
        if (state.view === "docs") {
            renderDocsTable();
        } else {
            renderClientsTable();
        }
    }

    renderView();
})();
"""


def render(
    docs: Iterable[dict[str, Any]],
    clients: Iterable[dict[str, Any]],
) -> str:
    """Сформировать автономный HTML реестра коммерческих предложений ТОО «TROYA»."""
    normalized_docs = [_normalize_doc(doc) for doc in (docs or ())]
    normalized_clients = [_normalize_client(client) for client in (clients or ())]

    payload = {
        "docs": normalized_docs,
        "clients": normalized_clients,
    }
    encoded_json = _safe_json_dumps(payload)

    return (
        "<!DOCTYPE html>\n"
        '<html lang="ru">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta http-equiv="Content-Security-Policy" '
        "content=\"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'\">\n"
        "<title>Реестр коммерческих предложений — ТОО «TROYA»</title>\n"
        "<style>\n"
        f"{_CSS}"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        '<div id="app"></div>\n'
        "<noscript>"
        '<div class="page">'
        '<div class="notice-box">Для работы реестра включите JavaScript в браузере.</div>'
        "</div>"
        "</noscript>\n"
        f'<script id="registry-data" type="application/json">{encoded_json}</script>\n'
        "<script>\n"
        f"{_JS}"
        "</script>\n"
        "</body>\n"
        "</html>\n"
    )

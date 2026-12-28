import json
import os
import queue
import shutil
import sqlite3
import subprocess
import sys
import threading
import tkinter as tk
from contextlib import closing
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from base import (
    DB,
    HERE,
    INDEX,
    ROOT,
    TEMPLATE,
    calculate,
    identity,
    initialize,
    money,
    publish,
    readxlsx,
    registry,
)
from carriers import get


def run():
    initialize()
    win = tk.Tk()
    win.title("TROYA   |   Подготовка КП")
    win.configure(bg="white", padx=22, pady=19)
    win.resizable(False, False)
    win.option_add("*Font", "Arial 10")
    q = queue.Queue()

    def label(text, size=10, bold=False):
        w = tk.Label(
            win,
            text=text,
            bg="white",
            fg="black",
            font=("Arial", size, "bold" if bold else "normal"),
            justify="left",
            anchor="w",
            wraplength=610,
        )
        w.pack(fill="x", pady=5)
        return w

    label("Коммерческие предложения TROYA   |   " + ROOT.name, 16, True)
    label(
        "1. Откройте новую заявку. Заполните данные компании и позиции в Excel.\n2. Выберите доставку или самовывоз. Сохраните изменения в книге.\n3. Нажмите «Рассчитать» и выберите сохранённую заявку.",
        11,
    )

    def copy(path):
        new = (
            ROOT
            / "Черновики"
            / ("Заявка " + datetime.now().strftime("%Y-%m-%d %H%M%S %f")[:23] + ".xlsx")
        )
        if new.exists():
            return
        shutil.copyfile(path, new)
        os.startfile(str(new))

    actions = []

    def button(row, title, command):
        b = ttk.Button(row, text=title, command=command, padding=(8, 7))
        b.pack(side="left", padx=(0, 6))
        actions.append(b)

    def row():
        f = tk.Frame(win, bg="white")
        f.pack(fill="x", pady=6)
        return f

    def openindex():
        registry()
        os.startfile(str(ROOT / INDEX))

    def openold():
        f = filedialog.askopenfilename(
            title="Выберите прежнее КП для создания копии",
            initialdir=ROOT / "Архив",
            filetypes=[("Книга Excel", "*.xlsx")],
        )
        if f:
            copy(f)

    def keys():
        subprocess.Popen([sys.executable, str(HERE / "keys.pyw")])

    def asyncwork(fn, nextfn, title):
        for b in actions:
            b.state(["disabled"])
        state.config(text=title)

        def worker():
            try:
                q.put((True, fn()))
            except BaseException as e:
                q.put((False, str(e)))

        def check():
            if q.empty():
                win.after(100, check)
                return
            success, result = q.get()
            for b in actions:
                b.state(["!disabled"])
            state.config(text="Выберите действие.")
            if success:
                nextfn(result)
            else:
                messagebox.showerror("КП не выпущено", result, parent=win)

        threading.Thread(target=worker, daemon=False).start()
        win.after(100, check)

    def issue():
        file = filedialog.askopenfilename(
            initialdir=ROOT / "Черновики",
            title="Выберите заполненную заявку",
            filetypes=[("Книга Excel", "*.xlsx")],
        )
        if not file:
            return
        try:
            d = readxlsx(file)
            if d["transport"] == "КИТ":
                if not messagebox.askokcancel(
                    "Расчёт КИТ",
                    "КИТ получит города, параметры мест и объявленную стоимость по цене мебели, без подтверждающих документов. Запросить тариф?",
                    parent=win,
                ):
                    return
        except Exception as e:
            messagebox.showerror("Проверьте заявку", str(e), parent=win)
            return
        asyncwork(lambda: calculate(d), review, "Сверяю позиции и рассчитываю стоимость…")

    def review(d):
        p = tk.Toplevel(win)
        p.title("Проверка расчёта")
        p.configure(bg="white", padx=20, pady=16)
        p.transient(win)
        p.grab_set()

        def say(s, b=False):
            tk.Label(
                p,
                bg="white",
                fg="black",
                wraplength=585,
                text=s,
                justify="left",
                anchor="w",
                font=("Arial", 11, "bold" if b else "normal"),
            ).pack(fill="x", pady=4)

        say(d["mode"] + "   " + d["company"], True)
        say(d["subject"])
        say("Мебель с НДС 22%     " + money(d["goods"]) + " руб.")
        r = d["freight"]
        if r:
            say(
                r["carrier"]
                + "  "
                + r.get("tariff", "")
                + "   "
                + r["route"]
                + "\n"
                + r["scheme"]
                + "     "
                + str(r["count"])
                + " мест, "
                + str(r["volume"])
                + " м³, "
                + str(r["kg"])
                + " кг"
            )
            say(
                "Доставка     "
                + money(r["amount"])
                + " руб.    "
                + ("В пути " + str(r["days"]) + " сут." if r["days"] else "")
            )
            if d["pack"] == "NOMAD":
                say("Упаковка NOMAD тестовая. Проверьте габариты и массу для реальной поставки.")
        else:
            say("Самовывоз. Доставка не включена.")
        say("Итого     " + money(d["total"]) + " руб.", True)
        with closing(sqlite3.connect(ROOT / DB)) as db:
            prior = [
                n
                for n, body in db.execute(
                    "SELECT number,snapshot FROM current_quotes WHERE test=? ORDER BY id DESC",
                    (int(d["test"]),),
                )
                if identity(json.loads(body)) == identity(d)
            ]
        say("Сохранить под новым номером или выпустить редакцию существующего КП")
        choice = ttk.Combobox(p, state="readonly", width=42, values=["Новый номер"] + prior)
        choice.current(0)
        choice.pack(anchor="w", pady=5)

        def commit():
            n = choice.get() if choice.current() > 0 else None
            p.destroy()
            asyncwork(
                lambda: publish(d, revise=n), saved, "Формирую PDF, книгу Excel и обновляю реестр…"
            )

        ttk.Button(p, text="Сохранить КП в архиве", command=commit, padding=7).pack(
            side="left", pady=10
        )
        ttk.Button(p, text="Закрыть без выпуска", command=p.destroy, padding=7).pack(
            side="right", pady=10
        )

    def saved(pdf):
        state.config(text="Сохранено в реестре. Открываю " + pdf.name)
        os.startfile(str(pdf))

    first = row()
    button(first, "Новая заявка", lambda: copy(ROOT / TEMPLATE))
    button(first, "Копия прежнего КП", openold)
    button(first, "Рассчитать", issue)
    second = row()
    button(second, "Реестр и клиенты", openindex)
    button(second, "Архив", lambda: os.startfile(str(ROOT / "Архив")))
    button(second, "Черновики", lambda: os.startfile(str(ROOT / "Черновики")))
    button(second, "Ключи перевозчиков", keys)
    label(
        "Для клиента предназначен только PDF. В Excel есть весь прайс.\nПри повторном выпуске проверьте дату и условия. Прежняя редакция останется в архиве."
    )
    label(
        "ПЭК работает без ключа. Подключения на момент открытия окна\n"
        + "     ".join(
            k + " — " + ("ключ сохранён" if get(k) else "ключа нет") for k in ["КИТ", "СДЭК"]
        )
    )
    state = label("Выберите действие.", 10, True)
    if "--test" in sys.argv:
        win.after(400, win.destroy)
    win.mainloop()


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        messagebox.showerror("Ошибка запуска", str(exc))
        raise

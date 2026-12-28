import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from carriers import get, store

root = tk.Tk()
root.title("TROYA   |   Ключи перевозчиков")
root.configure(bg="white", padx=24, pady=18)
root.resizable(False, False)
root.option_add("*Font", "Arial 11")


def label(parent, text, size=11, bold=False):
    w = tk.Label(
        parent,
        text=text,
        fg="black",
        bg="white",
        font=("Arial", size, "bold" if bold else "normal"),
        justify="left",
        anchor="w",
    )
    w.pack(fill="x", pady=3)
    return w


label(root, "Подключение перевозчиков", 16, True)
label(
    root,
    "Войдите на сайте ТК. Вставьте только ключи API в поля ниже.\nПосле проверки они сохранятся в диспетчере учётных данных Windows.\nПароль от личного кабинета и коды из СМС здесь не нужны.",
    10,
)


def pane(kind, link, fields):
    box = tk.Frame(
        root, bg="white", padx=12, pady=9, highlightbackground="#777777", highlightthickness=1
    )
    box.pack(fill="x", pady=8)
    top = tk.Frame(box, bg="white")
    top.pack(fill="x")
    ttk.Button(top, text="Открыть кабинет", command=lambda: webbrowser.open(link)).pack(
        side="right"
    )
    label(top, kind, 12, True)
    entries = []
    for title in fields:
        line = tk.Frame(box, bg="white")
        line.pack(fill="x", pady=4)
        tk.Label(line, text=title, anchor="w", width=19, bg="white", fg="black").pack(side="left")
        e = ttk.Entry(line, show="•", width=42, exportselection=False)
        e.pack(side="left", expand=True, fill="x")

        def paste(t=e):
            t.focus_set()
            t.event_generate("<<Paste>>")

        ttk.Button(line, text="Вставить", command=paste).pack(side="left", padx=(6, 0))
        entries.append(e)
    row = tk.Frame(box, bg="white")
    row.pack(fill="x", pady=(6, 0))
    status = label(row, "Ключ уже сохранён" if get(kind) else "Нет сохранённого ключа", 10)
    status.pack_forget()
    status.pack(side="left")

    def save():
        values = [e.get().strip() for e in entries]
        if not all(values):
            status.config(text="Заполните все поля для " + kind)
            return
        if get(kind) and not messagebox.askyesno(
            "Заменить ключ?",
            "Заменить сохранённый ключ " + kind + " на этом компьютере?",
            parent=root,
        ):
            return
        status.config(text="Проверка доступа…")
        root.update_idletasks()
        try:
            store(kind, values)
            for e in entries:
                e.delete(0, tk.END)
            status.config(text="Доступ проверен. Ключ сохранён.")
        except ValueError as e:
            status.config(text="Не подключено")
            messagebox.showerror(kind, str(e), parent=root)
        except Exception:
            status.config(text="Не удалось подключить. Проверьте ключ.")

    ttk.Button(row, text="Проверить и сохранить", command=save).pack(side="right")


pane("КИТ", "https://cabinet-new.tk-kit.ru/developers/get-token", ["Токен API"])
pane(
    "СДЭК",
    "https://lk.cdek.ru/integration/index",
    ["Account / Client ID", "Secure / Client Secret"],
)
label(root, "ПЭК работает без ключа. Проверка не оформляет отправление.", 10)
ttk.Button(root, text="Закрыть", command=root.destroy).pack(anchor="e", pady=(8, 0))
root.mainloop()

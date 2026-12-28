"""Проверки без сети. Полный выпуск требует установленного Excel."""

import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import base
from catalogue import DEMO, read_catalog
from workbook import TEMPLATE


def sample():
    return dict(base.load("examples/orders.json")[0], date="2026-12-28", rated="2026-12-28")


class ProjectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        base.setup(self.root)

    def test_exported_template(self):
        form = base.readxlsx(TEMPLATE)
        self.assertTrue(form["test"])
        self.assertEqual(form["transport"], "Самовывоз")
        self.assertEqual(form["lines"], [])

    def test_manual_quote(self):
        d = base.calculate(sample(), self.root)
        self.assertEqual(d["goods"], 100000000)
        self.assertEqual(d["total"], 112000000)
        self.assertEqual(d["freight"]["volume"], 28.8)
        self.assertEqual(d["freight"]["kg"], 2000)

    def test_bad_lines(self):
        for lines in [
            [["DEMO-W", 1]],
            [["DEMO-X", 1]],
            [["DEMO-D", 1], ["demo-d", 1]],
            [["?", 1]],
            [["DEMO-D", 0]],
            [["DEMO-D", 2.5]],
            [["DEMO-D", 1]] * 81,
        ]:
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                base.calculate(dict(sample(), lines=lines, transport="Самовывоз"), self.root)

    def test_live_guard(self):
        with self.assertRaisesRegex(ValueError, "Демо-каталог"):
            base.calculate(dict(sample(), test=False, reply="Канал связи"), self.root)

    def test_no_reimport(self):
        with self.assertRaisesRegex(ValueError, "уже загружен"):
            base.setup(self.root, source=DEMO)

    def test_duplicate_key(self):
        csv = self.root / "copy.csv"
        rows = DEMO.read_text(encoding="utf-8").splitlines()
        csv.write_text("\n".join(rows + [rows[1]]), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "повторный код"):
            read_catalog(csv)

    def test_versioning_and_backups(self):
        prepared = base.calculate(sample(), self.root)

        def stub(path, d, root):
            path.write_bytes(b"Excel mock")

        with patch.object(base, "xlsx", side_effect=stub):
            pdf = base.publish(prepared, self.root)
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
            with self.assertRaises(ValueError):
                base.publish(dict(prepared, company="Другой"), self.root, revise="ТЕСТ-001")
            second = base.publish(prepared, self.root, revise="ТЕСТ-001")
        self.assertFalse(pdf.exists())
        self.assertTrue(second.is_file())
        self.assertTrue((pdf.parent.parent / "_Аннулировано" / "Редакция 01" / pdf.name).is_file())
        with closing(sqlite3.connect(self.root / base.DB)) as db:
            self.assertEqual(
                db.execute("SELECT number,rev FROM current_quotes").fetchall(), [("ТЕСТ-001", 2)]
            )
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            for pdf, excel in db.execute("SELECT pdf,excel FROM quotes"):
                for path in [pdf, excel]:
                    self.assertTrue((self.root / path).exists())
        self.assertEqual(
            len(list((self.root / base.DB).parent.glob("Резервные копии/*.sqlite3"))), 1
        )
        self.assertIn("ТЕСТ-001", (self.root / base.INDEX).read_text(encoding="utf8"))

    def test_failed_excel_keeps_previous(self):
        prepared = base.calculate(sample(), self.root)
        with patch.object(base, "xlsx", side_effect=RuntimeError("ошибка Excel")):
            with self.assertRaises(RuntimeError):
                base.publish(prepared, self.root)
        with closing(sqlite3.connect(self.root / base.DB)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM quotes").fetchone(), (0,))

    @unittest.skipUnless(os.environ.get("TROYA_KP_TEST_EXCEL") == "1", "Нужен настольный Excel")
    def test_native_excel_roundtrip(self):
        prepared = base.calculate(sample(), self.root)
        base.publish(prepared, self.root)
        file = next((self.root / base.TEST).glob("*/*/*/02*/*.xlsx"))
        reread = base.calculate(base.readxlsx(file), self.root)
        self.assertEqual(reread["total"], prepared["total"])
        self.assertEqual(reread["lines"], prepared["lines"])
        with closing(sqlite3.connect(self.root / base.DB)) as db:
            archived = json.loads(db.execute("SELECT snapshot FROM quotes").fetchone()[0])
        self.assertEqual(archived["total"], reread["total"])

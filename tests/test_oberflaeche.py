"""Oberfläche ohne Bildschirm: Dolphin-Aufbau, Verlauf, Statuszeile, Teilen, versteckte Dateien.
Aufruf: QT_QPA_PLATFORM=offscreen FM_NO_UPDATE_CHECK=1 python3 -m unittest discover -s tests"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FM_NO_UPDATE_CHECK", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fm  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)


def warten(n=15):
    import time
    for _ in range(n):
        APP.processEvents()
        time.sleep(0.02)


class FormatTest(unittest.TestCase):
    def test_groessen_wie_in_dolphin(self):
        self.assertEqual(fm.format_kib(0), "0 B")
        self.assertEqual(fm.format_kib(1023), "1023 B")
        self.assertEqual(fm.format_kib(251_700), "245,8 KiB")
        self.assertEqual(fm.format_kib(5 * 1024 ** 3), "5,0 GiB")


class OberflaecheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        (t / "a").mkdir()
        (t / "b").mkdir()
        (t / "c").mkdir()
        for n in range(9):
            (t / f"datei{n}.txt").write_text("x" * 100)
        (t / ".versteckt").write_text("v")
        self.pfad = t
        self.w = fm.MainWindow(t)
        self.w.show()
        warten()

    def tearDown(self):
        self.w.close()
        self.tmp.cleanup()

    def test_terminal_hier_oeffnen_waehlt_term_vor_konsole(self):
        from unittest import mock
        ziel = Path("/tmp")
        with mock.patch("fm.shutil.which", side_effect=lambda n: f"/usr/bin/{n}" if n in ("visual-death-term", "konsole") else None):
            self.assertEqual(fm.terminal_befehl(ziel), ("/usr/bin/visual-death-term", ["--ordner", "/tmp"]))
        with mock.patch("fm.shutil.which", side_effect=lambda n: "/usr/bin/konsole" if n == "konsole" else None):
            self.assertEqual(fm.terminal_befehl(ziel), ("/usr/bin/konsole", ["--workdir", "/tmp"]))
        with mock.patch("fm.shutil.which", return_value=None):
            self.assertIsNone(fm.terminal_befehl(ziel))

    def test_terminal_hier_oeffnen_startet_im_aktuellen_ordner(self):
        from unittest import mock
        pane = self.w.active_pane
        with mock.patch("fm.terminal_befehl", return_value=("/bin/true", ["x"])), mock.patch("fm.subprocess.Popen") as popen:
            pane.open_terminal_here()
        self.assertEqual(popen.call_args.args[0], ["/bin/true", "x"])
        self.assertEqual(popen.call_args.kwargs["cwd"], str(pane.current_path))
        self.assertTrue(popen.call_args.kwargs["start_new_session"])

    def test_statuszeile_wie_dolphin(self):
        self.assertEqual(self.w.status_text.text(), "3 Ordner, 9 Dateien (900 B)")

    def test_start_in_symbolansicht_ohne_zweite_ansicht(self):
        self.assertEqual(self.w.left.view_mode(), "grid")
        self.assertFalse(self.w.right.isVisible())
        self.assertTrue(self.w.top_breadcrumb.isVisible())
        self.assertFalse(self.w.left.tab_row_widget.isVisible())

    def test_teilen_zeigt_zweite_ansicht_und_eigene_pfadleisten(self):
        self.w.split_btn.setChecked(True)
        warten()
        self.assertTrue(self.w.right.isVisible())
        self.assertTrue(self.w.left.breadcrumb.isVisible() and self.w.right.breadcrumb.isVisible())
        self.assertFalse(self.w.top_breadcrumb.isVisible())
        self.w.split_btn.setChecked(False)
        warten()
        self.assertFalse(self.w.right.isVisible())
        self.assertTrue(self.w.top_breadcrumb.isVisible())

    def test_verlauf_zurueck_und_vor(self):
        p = self.w.left
        self.assertFalse(p.can_back())
        p.navigate_to(self.pfad / "a")
        p.navigate_to(self.pfad / "b")
        self.assertTrue(p.can_back() and not p.can_forward())
        p.go_back()
        self.assertEqual(p.current_path, self.pfad / "a")
        p.go_forward()
        self.assertEqual(p.current_path, self.pfad / "b")
        p.go_back()
        p.navigate_to(self.pfad / "c")  # neuer Weg verwirft „vor“
        self.assertFalse(p.can_forward())

    def test_obere_leiste_folgt_dem_ordner(self):
        self.w.left.navigate_to(self.pfad / "a")
        warten()
        self.assertEqual(self.w.top_breadcrumb._path, self.pfad / "a")
        self.assertTrue(self.w.back_btn.isEnabled())
        self.assertIn("a — Visual Death Dateien", self.w.windowTitle())

    def test_versteckte_dateien_erst_auf_wunsch(self):
        self.assertEqual(self.w.left._folder_stats[1], 9)    # Versteckte zählen nicht mit
        modell = self.w.left.model
        wurzel = modell.index(str(self.pfad))
        warten(30)
        namen = {modell.fileName(modell.index(i, 0, wurzel)) for i in range(modell.rowCount(wurzel))}
        self.assertNotIn(".versteckt", namen)
        self.w._toggle_hidden(True)
        warten(30)
        wurzel = modell.index(str(self.pfad))
        namen = {modell.fileName(modell.index(i, 0, wurzel)) for i in range(modell.rowCount(wurzel))}
        self.assertIn(".versteckt", namen)
        self.assertEqual(self.w.left._folder_stats[1], 10)

    def test_zuletzt_verwendet_merkt_orte(self):
        merker = Path(self.tmp.name) / "zuletzt.json"
        alt = fm.RECENT_FILE
        fm.RECENT_FILE = merker
        try:
            fm.recent_add("orte", self.pfad / "a")
            fm.recent_add("orte", self.pfad / "b")
            fm.recent_add("orte", self.pfad / "a")
            self.assertEqual(fm.recent_load()["orte"], [str(self.pfad / "a"), str(self.pfad / "b")])
        finally:
            fm.RECENT_FILE = alt

    def test_orte_leiste_hat_die_dolphin_abschnitte(self):
        namen = [self.w.bookmarks_panel.tree.topLevelItem(i).text(0) for i in range(self.w.bookmarks_panel.tree.topLevelItemCount())]
        self.assertEqual(namen, ["Orte", "Fremdgerät", "Zuletzt verwendet", "Geräte"])


class ZwischenablageTest(unittest.TestCase):
    """Kopieren muss in der Zwischenablage des Systems landen, nicht nur im Programm."""

    def test_auswahl_in_der_kachelansicht_zaehlt(self):
        from PySide6.QtCore import QItemSelectionModel
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.txt").write_text("x")
            w = fm.MainWindow(Path(d))
            warten(40)
            p = w.active_pane
            p.selection_model.select(p.model.index(str(Path(d) / "a.txt")), QItemSelectionModel.ClearAndSelect)   # nur Spalte 0
            self.assertEqual([x.name for x in p._selected_paths()], ["a.txt"])
            w.close()

    def test_bild_kopieren_und_ausschneiden(self):
        from PySide6.QtGui import QColor, QImage
        with tempfile.TemporaryDirectory() as d:
            pfad = Path(d) / "tux.png"
            bild = QImage(4, 4, QImage.Format_RGB32)
            bild.fill(QColor("#f5a623"))
            bild.save(str(pfad))
            c = fm.Clipboard()
            c.set([pfad], "copy")
            daten = APP.clipboard().mimeData()
            self.assertEqual([u.toLocalFile() for u in daten.urls()], [str(pfad)])
            self.assertTrue(daten.hasImage())
            self.assertEqual((c.paths, c.mode), ([pfad], "copy"))
            c.set([pfad], "cut")
            self.assertEqual(c.mode, "cut")
            APP.clipboard().setText("etwas anderes")
            self.assertEqual(c.paths, [])


if __name__ == "__main__":
    unittest.main()

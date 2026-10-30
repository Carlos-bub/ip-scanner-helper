"""Exercise maintenance confirmations and aging using a real temporary database."""

from datetime import datetime, timezone
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest.mock import Mock
import sys

ROOT = Path(__file__).resolve().parents[2]

from PySide6.QtCore import QObject, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import shiboken6

from ip_scanner_helper.application.history_service import HistoryService
from ip_scanner_helper.domain.preferences import Preferences
from ip_scanner_helper.infrastructure.history_store import SqliteHistoryStore
from ip_scanner_helper.infrastructure.preferences import JsonPreferencesStore
from ip_scanner_helper.presentation.qt_app import create_window
from ip_scanner_helper.presentation.qt_controller import ScannerController
from tests.history_fixtures import snapshot


def main(capture=False):
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        store = SqliteHistoryStore(folder / "inventory.db", clock=lambda: datetime(2026, 10, 28, 12, tzinfo=timezone.utc))
        store.initialize()
        store.save_session(snapshot("old", started_at="2020-01-01T12:00:00+00:00", finished_at="2020-01-01T12:00:02+00:00"))
        store.save_session(snapshot("recent", devices=[]))
        store.save_reservation("lab-a", "192.0.2.2", "Crítico", ["Andar 3"])
        preferences = JsonPreferencesStore(folder / "settings.json")
        preferences.save(Preferences())
        service = HistoryService(store)
        network = SimpleNamespace(events=Queue(), running=False, start=Mock(), cancel=Mock())
        c = ScannerController(network, SimpleNamespace(), history_service=service, auto_discover=False,
                              preferences=preferences.load(), preferences_store=preferences)
        c.history._retention_due = time.monotonic() + 100000
        engine, window = create_window(c)

        def item(name):
            found = window.findChild(QObject, name)
            if found is not None:
                return found
            pending = [window.contentItem()]
            while pending:
                candidate = pending.pop()
                if candidate.objectName() == name:
                    return candidate
                pending.extend(candidate.childItems())
            raise AssertionError(name)

        def wait(predicate):
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                if predicate():
                    return
                QTest.qWait(25)
                time.sleep(.005)  # Let the Python storage worker run between QtTest event pumps.
            raise AssertionError({"pending": {key: value[0] for key, value in c.history._pending.items()},
                                  "status": c.history.state["maintenanceStatus"]})

        def idle():
            return c.history.state["canMaintain"]

        def click(name):
            control = item(name)
            if name.startswith("database") and not name.startswith("databaseConfirm"):
                view = item("databaseScroll")
                flick = view.property("contentItem")
                y = control.mapToItem(view, QPointF(0, 0)).y()
                if y < 0 or y + control.height() > view.height():
                    flick.setProperty("contentY", max(0, flick.property("contentY") + y - view.height() / 2))
                    QTest.qWait(80)
            assert control.isVisible() and control.isEnabled(), name
            point = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
            assert 0 <= point.x() <= window.width() and 0 <= point.y() <= window.height(), (name, point)
            QTest.mouseClick(window, Qt.LeftButton, pos=point)
            QTest.qWait(100)

        try:
            QTest.qWait(200)
            wait(idle)
            click("openHistory")
            wait(idle)
            click("historySession:recent")
            wait(lambda: c.history.state["selectedId"] == "recent" and idle())
            click("historyAddresses")
            wait(lambda: len(c.history.state["addressRows"]) == 3 and idle())
            assert c.history.state["addressRows"][0]["aged"]
            assert c.history.state["addressRows"][0]["stateCode"] == "no_response"
            assert c.history.state["addressRows"][1]["stateCode"] == "reserved"
            click("preferencesButton")
            click("preferencesTab5")
            wait(idle)
            click("preferenceRetention")
            wait(lambda: item("preferenceRetention").property("highlightedIndex") >= 0)
            QTest.keyClick(window, Qt.Key_Home)
            QTest.qWait(30)
            for _ in range(3):
                QTest.keyClick(window, Qt.Key_Down)
                QTest.qWait(30)
            QTest.keyClick(window, Qt.Key_Return)
            QTest.qWait(100)
            assert item("preferenceRetention").property("currentIndex") == 3
            click("databasePrune")
            assert not c.history.state["maintenancePreview"]
            assert "Salve" in item("databaseMaintenanceStatus").property("text")
            click("preferencesSave")
            assert preferences.load().history_retention_days == 90, {
                "saved": preferences.load().history_retention_days,
                "index": item("preferenceRetention").property("currentIndex"),
                "text": item("preferenceRetention").property("currentText"),
                "status": item("databaseMaintenanceStatus").property("text"),
            }
            assert window.property("currentPage") == 4
            wait(idle)
            if capture:
                item("databaseScroll").setProperty("locations", {
                    "database": r"C:\Demo\IPScannerHelper\inventory.db",
                    "settings": r"C:\Demo\IPScannerHelper\settings.json",
                    "logs": r"C:\Demo\IPScannerHelper\scanner.log",
                })
                QTest.qWait(100)
                assert window.grabWindow().save(str(Path(__file__).resolve().parents[2] / "docs/assets/screenshots/desktop-database.png"))
            click("databasePrune")
            wait(lambda: item("databaseConfirmDialog").property("visible"))
            assert c.history.state["maintenancePreview"]["count"] == 1
            click("databaseConfirmCancel")
            assert len(store.list_sessions()) == 2
            click("databasePrune")
            wait(lambda: item("databaseConfirmDialog").property("visible"))
            click("databaseConfirmAccept")
            wait(idle)
            assert store.load_session("old") is None
            assert store.load_session("recent") is not None
            assert len(store.list_reservations("lab-a")) == 1
            assert list(folder.glob("inventory.pre-prune-*.sqlite"))
            click("databaseVacuum")
            wait(idle)
            assert list(folder.glob("inventory.pre-vacuum-*.sqlite"))
            c.devices = snapshot()["devices"]
            c._refresh()
            click("databaseReset")
            wait(lambda: item("databaseConfirmDialog").property("visible"))
            click("databaseConfirmAccept")
            wait(idle)
            assert store.list_sessions() == []
            assert c.table.rowCount() == 0
            assert len(store.list_reservations("lab-a")) == 1
            for width, height in ((960, 640), (1100, 720), (1440, 900)):
                window.resize(width, height)
                QTest.qWait(120)
                click("databaseVacuum")
                wait(idle)
                assert item("databasePath").width() > 300
            network.start.assert_not_called()
            assert not engine.qml_warnings, "\n".join(engine.qml_warnings)
        finally:
            c.close()
            window.setProperty("discardOnExit", True)
            window.close()
            shiboken6.delete(engine)
    print("Banco OK: retenção, prévia/cancelar/confirmar, backups, VACUUM, reset com reservas preservadas, aging e três tamanhos; sem rede real.")


if __name__ == "__main__":
    main("--capture" in sys.argv)

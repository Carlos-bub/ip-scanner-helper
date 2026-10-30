"""Exercise the actual schedule UI with temporary preferences and simulated I/O."""

from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock
import sys

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import shiboken6

from ip_scanner_helper.application.scan_service import ScanEvent
from ip_scanner_helper.application.scheduling import RecurringSchedule
from ip_scanner_helper.domain.interfaces import LocalInterface
from ip_scanner_helper.domain.preferences import Preferences
from ip_scanner_helper.infrastructure.preferences import JsonPreferencesStore
from ip_scanner_helper.presentation.qt_app import create_window
from ip_scanner_helper.presentation.qt_controller import ScannerController


def main(capture=False):
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory() as directory:
        store = JsonPreferencesStore(Path(directory) / "settings.json")
        store.save(Preferences())
        interface = LocalInterface("Ethernet · laboratório", "192.0.2.100", 24, "192.0.2.1", "fixture")
        network = SimpleNamespace(events=Queue(), start=Mock(return_value="fixture-1"), cancel=Mock(), running=False)
        desktop = SimpleNamespace(discover_interfaces=Mock(return_value=[interface]))
        c = ScannerController(network, desktop, auto_discover=False, preferences=store.load(), preferences_store=store)
        c._interfaces = [interface]
        c.selectInterface(0)
        c.setTarget("192.0.2.1-192.0.2.10")
        c.setEnvironmentName("Laboratório")
        agenda = c.scheduler
        agenda.timer.stop()
        clock = [0.0, 100000.0]
        agenda.policy = RecurringSchedule(monotonic=lambda: clock[0], wall_clock=lambda: clock[1])
        engine, window = create_window(c)

        def item(name):
            pending = [window.contentItem()]
            while pending:
                candidate = pending.pop()
                if candidate.objectName() == name:
                    return candidate
                pending.extend(candidate.childItems())
            raise AssertionError(name)

        def click(name):
            button = item(name)
            assert button.isVisible() and button.isEnabled(), name
            point = button.mapToScene(QPointF(button.width() / 2, button.height() / 2)).toPoint()
            QTest.mouseClick(window, Qt.LeftButton, pos=point)
            QTest.qWait(100)

        def advance(seconds):
            for _ in range(seconds):
                clock[0] += 1
                clock[1] += 1
                agenda.poll()

        def wait_for(predicate):
            for _ in range(40):
                if predicate():
                    return
                QTest.qWait(25)
            raise AssertionError(f"A operação simulada não terminou: {agenda.state}; início={network.start.call_count}; jobs={c._jobs}; coleta={c.state['scanning']}")

        def finish():
            network.events.put(ScanEvent("fixture-1", "finished", {"completed": 10, "total": 10, "errors": 0, "cancelled": False}))
            wait_for(lambda: not c.state["scanning"])

        try:
            QTest.qWait(250)
            click("preferencesButton")
            click("preferencesTab6")
            assert item("scheduleStatus").property("text") == "Inativa"
            click("preferenceScheduleInterval")
            QTest.keyClick(window, Qt.Key_Down)
            QTest.keyClick(window, Qt.Key_Return)
            QTest.qWait(100)
            click("scheduleActivate")
            assert not agenda.policy.active, "Rascunho não salvo foi usado"
            assert "Salve" in item("scheduleMessage").property("text")
            network.start.assert_not_called()
            click("preferencesSave")
            assert store.load().schedule_interval_minutes == 15
            assert window.property("currentPage") == 4
            click("scheduleActivate")
            assert agenda.policy.phase == "armed"
            assert item("scheduleNextRun").property("visible")
            network.start.assert_not_called()
            for width, height in ((960, 640), (1100, 720), (1440, 900)):
                window.resize(width, height)
                QTest.qWait(120)
                button = item("schedulePause")
                point = button.mapToScene(QPointF(button.width(), button.height()))
                assert point.x() <= width and point.y() <= height - 34, (width, point)
            if capture:
                assert window.grabWindow().save(str(Path(__file__).resolve().parents[2] / "docs" / "assets" / "screenshots" / "desktop-schedule.png"))
            advance(900)
            wait_for(lambda: c.state["scanning"])
            assert network.start.call_count == 1
            assert item("scheduleStatus").property("text") == "Em execução"
            assert c.state["scanTrigger"] == "scheduled"
            click("schedulePause")
            assert agenda.policy.phase == "paused"
            network.cancel.assert_not_called()
            assert c.state["scanning"]
            finish()
            click("scheduleActivate")
            clock[0] += 3600
            clock[1] += 3600
            agenda.poll()
            assert agenda.policy.remaining == 900
            assert network.start.call_count == 1
            advance(900)
            wait_for(lambda: network.start.call_count == 2)
            finish()
            click("navInventory")
            c.setTarget("192.0.2.10")
            assert agenda.policy.phase == "paused"
            click("scheduleIndicator")
            assert window.property("currentPage") == 4
            assert item("preferencesDialog").property("currentTab") == 6
            assert not engine.qml_warnings, "\n".join(engine.qml_warnings)
        finally:
            c.close()
            window.setProperty("discardOnExit", True)
            window.close()
            shiboken6.delete(engine)
        restarted = ScannerController(network, desktop, auto_discover=False, preferences=store.load())
        try:
            assert restarted.scheduler.state["intervalMinutes"] == 15
            assert restarted.scheduler.state["phase"] == "off", "Reabertura ativou agenda automaticamente"
        finally:
            restarted.close()
    print("Agenda OK: salvar/ativar/pausar, rede e relógio simulados, execução sequencial, retomada, contexto e três tamanhos; sem sondagens reais.")


if __name__ == "__main__":
    main("--capture" in sys.argv)

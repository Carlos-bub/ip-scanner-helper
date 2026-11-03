"""Real QML interactions against disposable, fictitious environments."""

from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import QEvent, QObject, QPointF, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import shiboken6

from ip_scanner_helper.application.history_service import HistoryService
from ip_scanner_helper.domain.operations import environment_key
from ip_scanner_helper.infrastructure.environment_store import SqliteEnvironmentStore
from ip_scanner_helper.infrastructure.history_store import SqliteHistoryStore
from ip_scanner_helper.infrastructure.operations_store import OperationsStore
from ip_scanner_helper.presentation.qt_app import create_window
from ip_scanner_helper.presentation.qt_controller import ScannerController
from tests.infrastructure.test_environment_store import environment_snapshot


def main():
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        history = SqliteHistoryStore(folder / "inventory.db")
        history.initialize()
        operations = OperationsStore(folder / "operations.db")
        for label, identifier in (("Matriz", "matrix"), ("Filial", "branch")):
            history.save_session(environment_snapshot(identifier, label))
            history.save_reservation(environment_key(label), "192.0.2.2", "Reserva fictícia", ["Demonstração"])
            operations.toggle_favorite(label, "192.0.2.2", "Switch de exemplo")
            operations.save_device_label(label, "192.0.2.2", "Switch de exemplo", "Switch")
        repository = SqliteEnvironmentStore(history, operations)
        service = HistoryService(history, environments=repository)
        network = SimpleNamespace(events=Queue(), running=False, start=Mock(), cancel=Mock())
        c = ScannerController(network, SimpleNamespace(), history_service=service,
                              operations_repository=operations, auto_discover=False)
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
                time.sleep(.005)
            raise AssertionError(c.environments.state)

        def click(name):
            control = item(name)
            if name.startswith(("archiveEnvironment:", "deleteEnvironment:")):
                view = item("environmentsScroll")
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

        def idle():
            return c.environments.state["canModify"]

        def type_text(text):
            for character in text:
                key = getattr(Qt, "Key_" + character.upper())
                modifiers = Qt.ShiftModifier if character.isupper() else Qt.NoModifier
                app.sendEvent(window, QKeyEvent(QEvent.KeyPress, key, modifiers, character))
                app.sendEvent(window, QKeyEvent(QEvent.KeyRelease, key, modifiers, character))

        key = environment_key("Matriz")
        try:
            wait(lambda: len(c.environments.state["rows"]) == 2 and idle())
            c.setEnvironmentName("Matriz")
            wait(idle)
            click("preferencesButton")
            click("preferencesTab7")
            wait(idle)
            for width, height in ((960, 640), (1440, 900)):
                window.resize(width, height)
                QTest.qWait(120)
                click("archiveEnvironment:" + key)
                wait(lambda: c.environments.is_archived("Matriz") and idle())
                assert "Matriz" not in c.operations.state["environmentOptions"]
                assert history.load_session("matrix") is not None
                click("archiveEnvironment:" + key)
                wait(lambda: not c.environments.is_archived("Matriz") and idle())
                assert "Matriz" in c.operations.state["environmentOptions"]
            captures = Path(__file__).resolve().parents[2] / "build" / "functionality"
            captures.mkdir(parents=True, exist_ok=True)
            assert window.grabWindow().save(str(captures / "environments.png"))
            window.resize(960, 640)
            QTest.qWait(120)
            click("deleteEnvironment:" + key)
            wait(lambda: item("environmentConfirmDialog").property("visible") and idle())
            summary = item("environmentConfirmSummary").property("text")
            assert "1 coleta, 1 reserva" in summary and "1 favorito e 1 identificação" in summary
            assert not item("environmentConfirmAccept").isEnabled()
            click("environmentConfirmCancel")
            assert history.load_session("matrix") is not None
            click("deleteEnvironment:" + key)
            wait(lambda: item("environmentConfirmDialog").property("visible") and idle())
            click("environmentConfirmName")
            type_text("Filial")
            assert not item("environmentConfirmAccept").isEnabled()
            QTest.keyClick(window, Qt.Key_A, Qt.ControlModifier)
            type_text("Matriz")
            QTest.qWait(50)
            assert item("environmentConfirmAccept").isEnabled(), (item("environmentConfirmName").property("text"),
                item("environmentConfirmName").property("activeFocus"), c.environments.state)
            click("environmentConfirmAccept")
            wait(lambda: len(c.environments.state["rows"]) == 1 and idle())
            assert history.load_session("matrix") is None
            assert history.load_session("branch") is not None
            assert operations.list_favorites("Matriz") == []
            assert len(operations.list_favorites("Filial")) == 1
            assert list(folder.glob("pre-environment-delete-*/inventory.sqlite"))
            assert list(folder.glob("pre-environment-delete-*/operations.sqlite"))
            network.start.assert_not_called()
            assert not engine.qml_warnings, "\n".join(engine.qml_warnings)
        finally:
            c.close()
            window.setProperty("discardOnExit", True)
            window.close()
            shiboken6.delete(engine)
    print("Ambientes OK: arquivar/restaurar, dois tamanhos, prévia/cancelamento/nome exato, exclusão isolada e backups dos dois bancos; sem rede real.")


if __name__ == "__main__":
    main()

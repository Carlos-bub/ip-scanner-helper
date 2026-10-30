"""Real pointer input for favorites and Windows tools; every remote action is fake."""

from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock
from threading import Event
import time
import sys

from PySide6.QtCore import QObject, QPointF, QMetaObject, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import shiboken6
from tests.smoke.ui_input import reveal, find_item

from ip_scanner_helper.application.scan_service import ScanEvent
from ip_scanner_helper.bootstrap import create_desktop_services
from ip_scanner_helper.domain.network_context import NetworkContext
from ip_scanner_helper.infrastructure.operations_store import OperationsStore
from ip_scanner_helper.presentation.qt_app import create_window
from ip_scanner_helper.presentation.qt_controller import ScannerController


class SimulatedWindows:
    def __init__(self):
        self.calls = []
        self.blocked = False
        self.entered = Event()

    def request(self, request, cancelled):
        self.calls.append(dict(request))
        if self.blocked:
            self.entered.set()
            cancelled.wait(5)
            raise OSError("Consulta Windows cancelada; dados inconclusivos.")
        if request["action"] == "users":
            return {"users": [{"username": "ana.silva", "domain": "EXEMPLO", "state": "Ativa"},
                              {"username": "bruno.lima", "domain": "EXEMPLO", "state": "Desconectada"}],
                    "source": "WTS", "partial": False, "note": "Dados fictícios de sessões."}
        if request["action"] == "shares":
            return {"shares": [{"name": "Publico", "type": 0, "remark": "Documentos do laboratório"},
                               {"name": "C$", "type": 0x80000000, "remark": "Administrativo"},
                               {"name": "IPC$", "type": 3}], "note": "Listagem simulada; acesso não verificado."}
        return {"accepted": True, "note": "Solicitação simulada aceita; conclusão não confirmada."}


def main(capture=False):
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory() as directory:
        repository = OperationsStore(Path(directory) / "operations.db")
        service = SimpleNamespace(events=Queue(), running=False, start=Mock(return_value="favorites"), cancel=Mock())
        windows = SimulatedWindows()
        c = ScannerController(service, create_desktop_services(), auto_discover=False,
                              operations_repository=repository, windows_administration=windows)
        engine, window = create_window(c)
        def item(name):
            return find_item(window, name)
        def wait(predicate):
            deadline = time.monotonic() + 5
            while not predicate() and time.monotonic() < deadline:
                QTest.qWait(25)
                time.sleep(.005)
            assert predicate(), c.operations.state
        def click(name):
            control = item(name)
            reveal(control)
            assert control.isVisible() and control.isEnabled(), name
            point = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
            assert 0 <= point.x() < window.width() and 0 <= point.y() < window.height(), (name, point)
            QTest.mouseClick(window, Qt.LeftButton, pos=point)
            QTest.qWait(100)
        def save(name):
            if capture:
                assert window.grabWindow().save(str(Path(__file__).resolve().parents[2] / "docs" / "assets" / "screenshots" / name))
        sample = {"ip": "192.0.2.10", "nome": "PC-LAB", "tipo": "Estação", "mac": "00:11:22:33:44:55", "coleta_completa": True}
        try:
            c.setEnvironmentName("Matriz")
            wait(lambda: not c.operations.state["favoritesBusy"])
            c.devices = [dict(sample)]
            c._inventory_context = NetworkContext.for_scan("", environment_label="Matriz", environment_confirmed=True).snapshot("initial", [sample["ip"]])
            c._session = "initial"
            c._refresh()
            c.selectRow(0)
            c.openDetails()
            QTest.qWait(150)
            click("toggleFavorite")
            wait(lambda: c.operations.state["favoriteCount"] == 1 and not c.operations.state["favoritesBusy"])
            assert repository.list_favorites("Matriz")[0]["ip"] == sample["ip"]
            c.closeDetails()
            click("favoritesFilter")
            click("scanButton")
            assert service.start.call_args.args[0] == [sample["ip"]]
            service.events.put(ScanEvent("favorites", "device", {"device": dict(sample)}))
            service.events.put(ScanEvent("favorites", "finished", {"completed": 1, "total": 1, "errors": 0, "cancelled": False, "limited_targets": 0}))
            wait(lambda: not c.state["scanning"])
            click("inventoryToolsButton")
            click("queryInventoryUsers")
            wait(lambda: not c.operations.state["windowsBusy"])
            assert "EXEMPLO\\ana.silva" in c.devices[0]["usuarios_windows"]
            save("desktop-favorites.png")
            item("searchField").setProperty("text", "ana.silva")
            wait(lambda: c.table.rowCount() == 1)
            c.selectRow(0)
            c.openDetails()
            QTest.qWait(100)
            click("inspectorTab3")
            assert not c.operations.state["windowsBusy"]
            windows.blocked = True
            click("queryWindowsUsers")
            wait(windows.entered.is_set)
            assert c.operations.state["windowsBusy"]
            click("cancelWindows")
            wait(lambda: not c.operations.state["windowsBusy"])
            assert "cancelada" in c.operations.state["windowsStatus"]
            windows.blocked = False
            click("queryWindowsUsers")
            wait(lambda: not c.operations.state["windowsBusy"])
            assert [r["state"] for r in c.operations.state["users"]] == ["Ativa", "Desconectada"]
            save("desktop-windows-sessions.png")
            QTest.qWait(120)
            click("queryWindowsShares")
            wait(lambda: not c.operations.state["windowsBusy"])
            assert [r["name"] for r in c.operations.state["shares"]] == ["Publico", "C$"]
            if capture:
                reveal(item("windowsSharesList"))
                QTest.qWait(100)
            save("desktop-windows-shares.png")
            click("windowsEnergy")
            click("remoteShutdown")
            assert item("powerConfirmDialog").property("visible")
            assert "192.0.2.10" in item("powerDestination").property("text")
            save("desktop-remote-power.png")
            click("powerCancel")
            assert not any(r["action"] == "shutdown" for r in windows.calls)
            click("remoteReboot")
            click("powerAccept")
            wait(lambda: not c.operations.state["windowsBusy"])
            assert any(r["action"] == "reboot" and r["delay"] == 60 for r in windows.calls)
            click("powerCancel")
            click("remoteAbort")
            wait(lambda: not c.operations.state["windowsBusy"])
            assert any(r["action"] == "abort" for r in windows.calls)
            click("remoteShutdown")
            click("powerAccept")
            wait(lambda: not c.operations.state["windowsBusy"])
            assert any(r["action"] == "shutdown" for r in windows.calls)
            click("powerCancel")
            for width, height in ((960, 640), (1100, 720), (1440, 900)):
                window.resize(width, height)
                QTest.qWait(150)
                control = item("remoteReboot")
                reveal(control)
                corner = control.mapToScene(QPointF(control.width(), control.height()))
                assert 0 < corner.x() < width and 0 < corner.y() < height
            c.closeDetails()
            c.setEnvironmentName("Filial")
            wait(lambda: not c.operations.state["favoritesBusy"])
            assert c.operations.state["favoriteCount"] == 0
            c.closeDetails()
            wait(lambda: len(c.operations.state["environmentOptions"]) > 1)
            click("savedEnvironmentsButton")
            click("savedEnvironment:Matriz")
            wait(lambda: c.state["environmentName"] == "Matriz" and c.operations.state["favoriteCount"] == 1)
            assert not engine.qml_warnings, "\n".join(engine.qml_warnings)
        finally:
            c.close()
            window.setProperty("discardOnExit", True)
            window.close()
            shiboken6.delete(engine)
    print("Operações OK: favoritos isolados/persistentes, alvos exatos, usuários pesquisáveis, SMB, confirmação/cancelamento/reboot/shutdown simulados e três tamanhos; nenhuma ação remota real.")


if __name__ == "__main__":
    main("--capture" in sys.argv)

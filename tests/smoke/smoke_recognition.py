"""Exercise manual identification with rendered Qt controls and a temporary DB."""

from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import QObject, QPointF, QMetaObject, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import shiboken6
from tests.smoke.ui_input import reveal

from ip_scanner_helper.bootstrap import create_desktop_services
from ip_scanner_helper.domain.network_context import NetworkContext
from ip_scanner_helper.infrastructure.operations_store import OperationsStore
from ip_scanner_helper.presentation.qt_app import create_window
from ip_scanner_helper.presentation.qt_controller import ScannerController


def main(capture=False):
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory() as directory:
        repository = OperationsStore(Path(directory) / "operations.db")
        service = SimpleNamespace(events=Queue(), running=False, cancel=Mock())
        c = ScannerController(service, create_desktop_services(), auto_discover=False, operations_repository=repository)
        engine, window = create_window(c)

        def wait(predicate):
            end = time.monotonic() + 5
            while not predicate() and time.monotonic() < end:
                QTest.qWait(25)
            assert predicate(), c.recognition.state

        def item(name):
            result = window.findChild(QObject, name)
            assert result is not None, name
            return result

        def click(name):
            control = item(name)
            reveal(control)
            assert control.isVisible() and control.isEnabled(), name
            point = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
            assert 0 <= point.x() < window.width() and 0 <= point.y() < window.height(), (name, point)
            QTest.mouseClick(window, Qt.LeftButton, pos=point)
            QTest.qWait(100)

        try:
            c.setTarget("192.0.2.1-192.0.2.3")
            c.setEnvironmentName("Matriz de exemplo")
            wait(lambda: not c.recognition.state["busy"] and not c.operations.state["favoritesBusy"])
            c.devices = [dict(ip=f"192.0.2.{index}", nome="Dispositivo ativo", tipo="Dispositivo não identificado",
                              mac=f"00:11:22:33:44:{index:02X}", origem_mac="ARP atual", coleta_completa=True)
                         for index in (1, 2, 3)]
            c._inventory_context = NetworkContext.for_scan("192.0.2.1-192.0.2.3", environment_label="Matriz de exemplo", environment_confirmed=True).snapshot("sample", [d["ip"] for d in c.devices])
            c._session = "sample"
            c._refresh()
            cases = ((0, 1, "Firewall principal", "Firewall"), (1, 2, "Roteador filial", "Roteador"),
                     (2, 7, "Impressora recepção", "Impressora"))
            for row, category_index, name, category in cases:
                c.selectRow(row)
                c.openDetails()
                QTest.qWait(150)
                click("editIdentificationButton")
                wait(lambda: c.recognition.state["editorOpen"])
                item("identificationName").setProperty("text", name)
                click("identificationCategory")
                QTest.keyClick(window, Qt.Key_Home)
                for _ in range(category_index):
                    QTest.keyClick(window, Qt.Key_Down)
                QTest.keyClick(window, Qt.Key_Return)
                QTest.qWait(100)
                assert item("identificationCategory").property("currentIndex") == category_index
                click("identificationSave")
                wait(lambda: not c.recognition.state["busy"] and not c.recognition.state["editorOpen"])
                assert c.table.records[row]["tipo"] == category
                assert c.table.records[row]["nome"] == name
                assert c.devices[row]["tipo"] == "Dispositivo não identificado"
            nodes = c.topologySnapshot()["nodes"]
            assert [(node["tipo"], node["icon"]) for node in nodes] == [("Firewall", "router"), ("Roteador", "router"), ("Impressora", "printer")]
            for width, height in ((960, 640), (1100, 720), (1440, 900)):
                window.resize(width, height)
                QTest.qWait(150)
                click("editIdentificationButton")
                wait(lambda: c.recognition.state["editorOpen"])
                control = item("identificationSave")
                assert control.mapToScene(QPointF(control.width(), control.height())).x() < width
                if capture and width == 1440:
                    reveal(control)
                    QTest.qWait(100)
                    assert window.grabWindow().save(str(Path(__file__).resolve().parents[2] / "docs" / "assets" / "screenshots" / "desktop-identification.png"))
                c.recognition.discard()
                QTest.qWait(180)
            click("editIdentificationButton")
            click("identificationReset")
            wait(lambda: not c.recognition.state["busy"] and not c.recognition.state["editorOpen"])
            assert c.table.records[2]["tipo"] == "Dispositivo não identificado"
            assert len(OperationsStore(repository.path).list_device_labels("Matriz de exemplo")) == 2
            # Naming the already collected inventory must not demand a new scan.
            window.resize(960, 640)
            QTest.qWait(150)
            c.setEnvironmentName("")
            wait(lambda: not c.recognition.state["busy"] and not c.operations.state["favoritesBusy"])
            c._session = "unnamed"
            c._inventory_context = NetworkContext.for_scan("").snapshot("unnamed", [d["ip"] for d in c.devices])
            original_context = dict(c._inventory_context)
            c._refresh()
            c.selectRow(2)
            c.openDetails()
            QTest.qWait(150)
            click("editIdentificationButton")
            wait(lambda: c.recognition.state["editorOpen"])
            assert not item("messageDialog").property("visible")
            assert c.recognition.state["needsEnvironment"]
            assert not item("identificationSave").isEnabled()
            item("identificationEnvironment").setProperty("text", "Rede confirmada no editor")
            item("identificationName").setProperty("text", "Impressora do atendimento")
            click("identificationSave")
            wait(lambda: not c.recognition.state["busy"] and not c.recognition.state["editorOpen"])
            assert c.table.records[2]["nome"] == "Impressora do atendimento"
            assert c._inventory_context == original_context
            assert c._session == "unnamed"
            assert repository.list_device_labels("Rede confirmada no editor")[0]["name"] == "Impressora do atendimento"
            assert not engine.qml_warnings, "\n".join(engine.qml_warnings)
        finally:
            c.close()
            window.close()
            shiboken6.delete(engine)
    print("Qt identificação OK: firewall, roteador e impressora; persistência, mapa, restauração e três tamanhos; sem consultas reais.")


if __name__ == "__main__":
    main("--capture" in sys.argv)

"""Rendered bulk-category workflow with fictitious devices and disposable storage."""

from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import shiboken6

from ip_scanner_helper.bootstrap import create_desktop_services
from ip_scanner_helper.domain.network_context import NetworkContext
from ip_scanner_helper.infrastructure.operations_store import OperationsStore
from ip_scanner_helper.presentation.qt_app import create_window
from ip_scanner_helper.presentation.qt_controller import ScannerController
from tests.smoke.ui_input import find_item, reveal


def main():
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory() as folder:
        repository = OperationsStore(Path(folder) / "operations.db")
        repository.save_device_label("Rede de exemplo", "192.0.2.1", "Apelido preservado", "", "00:11:22:33:44:01")
        network = SimpleNamespace(events=Queue(), running=False, start=Mock(), cancel=Mock())
        c = ScannerController(network, create_desktop_services(), operations_repository=repository, auto_discover=False)
        engine, window = create_window(c)

        def item(name):
            return find_item(window, name)

        def wait(predicate):
            deadline = time.monotonic() + 7
            while not predicate() and time.monotonic() < deadline:
                QTest.qWait(25)
                time.sleep(.005)
            assert predicate(), c.bulkCategories.state

        def click(name):
            control = item(name)
            reveal(control)
            assert control.isVisible() and control.isEnabled(), name
            point = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
            assert 0 <= point.x() <= window.width() and 0 <= point.y() <= window.height(), (name, point)
            QTest.mouseClick(window, Qt.LeftButton, pos=point)
            QTest.qWait(100)

        def choose(index):
            click("bulkCategoryChoice")
            QTest.keyClick(window, Qt.Key_Home)
            for _ in range(index):
                QTest.keyClick(window, Qt.Key_Down)
            QTest.keyClick(window, Qt.Key_Return)
            QTest.qWait(80)
            assert item("bulkCategoryChoice").property("currentIndex") == index

        captures = Path(__file__).resolve().parents[2] / "build" / "functionality"
        captures.mkdir(parents=True, exist_ok=True)
        try:
            c.setEnvironmentName("Rede de exemplo")
            wait(lambda: not c.recognition.state["busy"] and not c.operations.state["favoritesBusy"])
            c.devices = [dict(ip=f"192.0.2.{index}", nome=f"1234{index}-SETOR", tipo="Dispositivo não identificado",
                              mac=f"00:11:22:33:44:{index:02X}", origem_mac="ARP atual") for index in (1, 2)]
            c.devices.append(dict(ip="192.0.2.3", nome="SW-EXEMPLO", tipo="Switch", confianca="Alta"))
            c._session = "fixture"
            c._inventory_context = NetworkContext.for_scan("192.0.2.1-192.0.2.3", environment_label="Rede de exemplo",
                environment_confirmed=True).snapshot("fixture", [row["ip"] for row in c.devices])
            c._refresh()
            for theme, width, height in (("light", 1440, 900), ("dark", 960, 640)):
                assert c.applyPreferences({"theme": theme})
                window.resize(width, height)
                QTest.qWait(150)
                click("unknownCategoryFilter")
                assert c.table.rowCount() == 2
                click("bulkSelectionButton")
                click("bulkCheck:192.0.2.1")
                assert c.bulkCategories.state["count"] == 1
                click("bulkCheck:192.0.2.2")
                assert c.bulkCategories.state["count"] == 2
                click("bulkOpenEditor")
                wait(lambda: item("bulkCategoryDialog").property("visible"))
                assert not item("bulkCategorySave").isEnabled()
                assert len(c.bulkCategories.state["rows"]) == 2
                click("bulkCategoryCancel")
                assert len(repository.list_device_labels("Rede de exemplo")) == 1
                click("bulkOpenEditor")
                wait(lambda: item("bulkCategoryDialog").property("visible"))
                choose(6)
                assert window.grabWindow().save(str(captures / f"bulk-category-review-{theme}.png"))
                click("bulkCategorySave")
                wait(lambda: not c.bulkCategories.busy and not c.bulkCategories.state["editorOpen"])
                assert c.table.rowCount() == 0
                assert all(row["tipo"] == "Dispositivo não identificado" for row in c.devices[:2])
                click("unknownCategoryFilter")
                wait(lambda: c.table.rowCount() == 3)
                assert c.table.records[0]["nome"] == "Apelido preservado"
                assert item("categoryBadge:192.0.2.1").isVisible()
                assert not item("categoryBadge:192.0.2.3").isVisible()
                assert window.grabWindow().save(str(captures / f"bulk-category-table-{theme}.png"))
                click("bulkSelectionButton")
                click("bulkSelectVisible")
                assert c.bulkCategories.state["count"] == 3
                click("bulkOpenEditor")
                wait(lambda: item("bulkCategoryDialog").property("visible"))
                choose(0)
                click("bulkCategorySave")
                wait(lambda: not c.bulkCategories.busy and not c.bulkCategories.state["editorOpen"])
                assert c.table.records[0]["tipo"] == "Dispositivo não identificado"
                assert c.table.records[0]["nome"] == "Apelido preservado"
            network.start.assert_not_called()
            assert not engine.qml_warnings, "\n".join(engine.qml_warnings)
        finally:
            c.close()
            window.setProperty("discardOnExit", True)
            window.close()
            shiboken6.delete(engine)
    print("Categorias em lote OK: seleção por checkbox, filtro, prévia/cancelamento, preservação de apelidos, origem manual e restauração automática; temas claro/escuro e dois tamanhos, sem rede real.")


if __name__ == "__main__":
    main()

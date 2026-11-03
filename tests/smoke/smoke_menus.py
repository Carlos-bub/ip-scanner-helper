"""Exercise menu contrast and cascading device actions without remote I/O."""

from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
import time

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

ROOT = Path(__file__).resolve().parents[2]


def contrast(first, second):
    def luminance(color):
        channels = [color.redF(), color.greenF(), color.blueF()]
        channels = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels]
        return sum(c * weight for c, weight in zip(channels, (.2126, .7152, .0722)))
    low, high = sorted((luminance(first), luminance(second)))
    return (high + .05) / (low + .05)


def main():
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory() as directory:
        remote = SimpleNamespace(request=Mock(return_value={"accepted": True}))
        service = SimpleNamespace(events=Queue(), running=False, cancel=Mock())
        c = ScannerController(service, create_desktop_services(), auto_discover=False,
                              operations_repository=OperationsStore(Path(directory) / "operations.db"),
                              windows_administration=remote)
        engine, window = create_window(c)
        output = ROOT / "build" / "functionality"
        output.mkdir(parents=True, exist_ok=True)

        def item(name):
            return find_item(window, name)

        def wait(predicate):
            deadline = time.monotonic() + 5
            while not predicate() and time.monotonic() < deadline:
                QTest.qWait(30)
            assert predicate(), engine.qml_warnings

        def point(control):
            reveal(control)
            return control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()

        def click(control):
            control = item(control) if isinstance(control, str) else control
            assert control.isVisible() and control.isEnabled(), control.objectName()
            QTest.mouseClick(window, Qt.LeftButton, pos=point(control))
            QTest.qWait(140)

        def entries():
            pending = [window.contentItem()]
            while pending:
                candidate = pending.pop()
                yield candidate
                pending.extend(candidate.childItems())

        def submenu(name):
            menu = item(name)
            entry = next(control for control in entries()
                         if control.isVisible() and control.property("text") == menu.property("title")
                         and control.property("foregroundColor") is not None)
            # Keep keyboard navigation independent of pointer hover timers.
            entry.forceActiveFocus()
            QTest.keyClick(window, Qt.Key_Right)
            wait(lambda: menu.property("visible"))
            return menu

        def inside(menu):
            origin = menu.property("contentItem").mapToScene(QPointF(0, 0))
            padding = menu.property("padding")
            assert origin.x() - padding >= -1 and origin.y() - padding >= -1
            assert origin.x() - padding + menu.property("width") <= window.width() + 1
            assert origin.y() - padding + menu.property("height") <= window.height() + 1

        def open_context(row=0):
            table = item("inventoryTable")
            position = table.mapToScene(QPointF(table.width() - 24, row * 42 + 21)).toPoint()
            QTest.mouseClick(window, Qt.RightButton, pos=position)
            wait(lambda: item("inventoryContextMenu").property("visible"))
            inside(item("inventoryContextMenu"))

        def dismiss():
            # Escape closes the current submenu first, then its parent.
            for _ in range(3):
                QTest.keyClick(window, Qt.Key_Escape)
                QTest.qWait(60)

        try:
            c.setEnvironmentName("Laboratório")
            wait(lambda: not c.operations.state["favoritesBusy"] and not c.recognition.state["busy"])
            c.devices = [
                {"ip": "192.0.2.10", "nome": "PC-LAB", "tipo": "Estação", "mac": "00:11:22:33:44:55", "portas": "SMB(445) RDP(3389)", "coleta_completa": True},
                {"ip": "192.0.2.20", "nome": "SW-LAB", "tipo": "Switch", "mac": "00:11:22:33:44:66", "portas": "SSH(22) Telnet(23) FTP(21) HTTPS(443)", "coleta_completa": True},
            ]
            c._inventory_context = NetworkContext.for_scan("", environment_label="Laboratório", environment_confirmed=True).snapshot("fixture", [device["ip"] for device in c.devices])
            c._session = "fixture"
            c._refresh()
            QTest.qWait(200)
            for theme in ("light", "dark"):
                assert c.applyPreferences({"theme": theme})
                for width, height in ((960, 640), (1100, 720), (1440, 900)):
                    window.resize(width, height)
                    QTest.qWait(180)
                    click("identificationFilterButton")
                    quality = item("qualityMenu")
                    wait(lambda: quality.property("visible"))
                    origin = quality.property("contentItem").mapToScene(QPointF(0, 0))
                    button = item("identificationFilterButton")
                    button_bottom = button.mapToScene(QPointF(0, button.height())).y()
                    assert abs(origin.y() - quality.property("padding") - button_bottom - 6) < 2, "Filtro abriu longe do botão"
                    option = item("qualityOption:Sem MAC")
                    QTest.mouseMove(window, point(option))
                    QTest.qWait(180)
                    assert option.property("highlighted") or option.property("hovered")
                    assert contrast(option.property("contentItem").property("color"), option.property("background").property("color")) >= 4.5
                    assert option.width() - option.property("leftPadding") - option.property("rightPadding") >= item("qualityOption:Categoria não identificada").property("contentItem").property("implicitWidth")
                    assert window.grabWindow().save(str(output / f"menu-filter-{theme}-{width}.png"))
                    dismiss()
                    open_context()
                    assert c.state["selectedIp"] == "192.0.2.10"
                    tools = submenu("contextTools")
                    inside(tools)
                    assert item("contextRdp").isEnabled() and item("contextWol").isEnabled()
                    assert not item("contextFtp").isEnabled() and not item("contextTelnet").isEnabled()
                    disabled = item("contextFtp")
                    assert contrast(disabled.property("contentItem").property("color"), tools.property("background").property("color")) >= 4.5
                    assert window.grabWindow().save(str(output / f"menu-context-{theme}-{width}.png"))
                    dismiss()
            with patch("ip_scanner_helper.presentation.qt_controller.subprocess.Popen") as popen:
                open_context()
                submenu("contextTools")
                click("contextTracert")
                assert popen.call_args.args[0] == ["cmd.exe", "/k", "tracert", "-d", "192.0.2.10"]
            clipboard = Mock()
            with patch("ip_scanner_helper.presentation.qt_controller.QGuiApplication.clipboard", return_value=clipboard):
                open_context()
                submenu("contextCopy")
                click("contextCopyIp")
                clipboard.setText.assert_called_once_with("192.0.2.10")
            open_context(1)
            submenu("contextTools")
            assert item("contextTelnet").isEnabled() and item("contextFtp").isEnabled()
            assert not item("contextWol").isEnabled()
            dismiss()
            open_context(1)
            submenu("contextAdvanced")
            assert item("contextL2").isEnabled()
            assert not item("contextShutdown").isEnabled()
            dismiss()
            open_context()
            submenu("contextAdvanced")
            click("contextShutdown")
            wait(lambda: item("powerConfirmDialog").property("visible"))
            assert "192.0.2.10" in item("powerDestination").property("text")
            click("powerCancel")
            remote.request.assert_not_called()
            open_context()
            submenu("contextTools")
            c.selectRow(1)
            QTest.qWait(100)
            assert not item("contextTracert").isEnabled(), "Mudança de seleção redirecionou ação do menu"
            dismiss()
            assert not engine.qml_warnings, "\n".join(engine.qml_warnings)
        finally:
            c.close()
            window.setProperty("discardOnExit", True)
            window.close()
            shiboken6.delete(engine)
    print("Menus OK: contraste claro/escuro, três tamanhos, submenus, ações contextuais, destino e confirmação de energia; sem ações remotas reais.")


if __name__ == "__main__":
    main()

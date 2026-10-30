import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: pane
    property var operations: scanner.operations
    property var state: operations.state
    property string deviceIp: ""
    property bool allowed: !scanner.state.demo && !scanner.state.scanning && scanner.state.viewMode !== "history"
    readonly property bool targetReady: state.adminIp === deviceIp && deviceIp.length > 0
    signal powerRequested(string action)
    spacing: 10

    Text { text: "Windows"; color: Theme.ink; font.pixelSize: 14; font.weight: Font.DemiBold }
    Text { text: "Consultas opcionais com a identidade Windows atual."; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
    AppButton {
        objectName: "openWindows"; text: "Selecionar este equipamento"
        visible: !pane.targetReady; enabled: pane.allowed && !pane.state.windowsBusy
        Layout.fillWidth: true; onClicked: pane.operations.openWindows()
    }
    AppButton { text: "Interromper consulta anterior"; visible: !pane.targetReady && pane.state.windowsBusy && !pane.state.powerInFlight; Layout.fillWidth: true; onClicked: pane.operations.cancelWindows() }
    ColumnLayout {
        visible: pane.targetReady; Layout.fillWidth: true; spacing: 10
        RowLayout {
            Layout.fillWidth: true
            AppButton { objectName: "queryWindowsUsers"; text: "Consultar usuários"; Layout.fillWidth: true; enabled: pane.allowed && !pane.state.windowsBusy; onClicked: pane.operations.queryUsers() }
            AppButton { objectName: "cancelWindows"; text: "Parar"; visible: pane.state.windowsBusy && !pane.state.powerInFlight; onClicked: pane.operations.cancelWindows() }
        }
        Text { text: pane.state.windowsStatus; visible: text.length > 0; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true; textFormat: Text.PlainText }
        Text { text: pane.state.usersNote; visible: text.length > 0; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true; textFormat: Text.PlainText }
        ListView {
            id: usersList; objectName: "windowsUsersList"
            Layout.fillWidth: true; Layout.preferredHeight: Math.min(count * 68, 220)
            visible: count > 0; model: pane.state.users; clip: true; spacing: 3
            ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                required property var modelData
                width: usersList.width; height: 65; color: Theme.subtle; radius: 4
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 8; spacing: 4
                    Text { text: modelData.account; color: Theme.ink; font.pixelSize: 12; elide: Text.ElideRight; Layout.fillWidth: true; textFormat: Text.PlainText }
                    Text { text: modelData.state + " · " + modelData.source; color: Theme.muted; font.pixelSize: 11; elide: Text.ElideRight; Layout.fillWidth: true; textFormat: Text.PlainText }
                }
            }
        }
        AppButton { objectName: "queryWindowsShares"; text: "Listar compartilhamentos"; Layout.fillWidth: true; enabled: pane.allowed && !pane.state.windowsBusy; onClicked: pane.operations.queryShares() }
        Text { text: pane.state.sharesNote; visible: text.length > 0; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true; textFormat: Text.PlainText }
        ListView {
            id: sharesList; objectName: "windowsSharesList"
            Layout.fillWidth: true; Layout.preferredHeight: Math.min(count * 100, 240)
            visible: count > 0; model: pane.state.shares; clip: true; spacing: 4
            ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                required property var modelData
                width: sharesList.width; height: 96; color: Theme.subtle; radius: 4
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 8; spacing: 4
                    Text { text: modelData.path; color: Theme.ink; font.pixelSize: 12; elide: Text.ElideRight; Layout.fillWidth: true; textFormat: Text.PlainText }
                    Text { text: modelData.kind + (modelData.remark ? " · " + modelData.remark : ""); color: Theme.muted; font.pixelSize: 11; elide: Text.ElideRight; Layout.fillWidth: true; textFormat: Text.PlainText }
                    AppButton { text: "Abrir pasta"; implicitHeight: 28; enabled: pane.allowed; onClicked: pane.operations.openShare(modelData.name) }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        AppButton { id: energy; objectName: "windowsEnergy"; text: checked ? "Recolher ações de energia" : "Ações de energia…"; checkable: true; variant: "quiet"; Layout.fillWidth: true }
        ColumnLayout {
            visible: energy.checked; Layout.fillWidth: true; spacing: 8
            Text { text: "Desligamento e reinício exigem permissão no destino e confirmação."; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
            RowLayout {
                Layout.fillWidth: true
                AppButton { objectName: "remoteShutdown"; text: "Desligar…"; Layout.fillWidth: true; enabled: pane.allowed && !pane.state.windowsBusy; onClicked: pane.powerRequested("shutdown") }
                AppButton { objectName: "remoteReboot"; text: "Reiniciar…"; Layout.fillWidth: true; enabled: pane.allowed && !pane.state.windowsBusy; onClicked: pane.powerRequested("reboot") }
            }
            AppButton { objectName: "remoteAbort"; text: "Cancelar se pendente"; visible: pane.state.canAbortPower; enabled: pane.allowed && !pane.state.windowsBusy; onClicked: pane.operations.abortPower() }
            Text { text: pane.state.powerStatus; visible: text.length > 0; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true; textFormat: Text.PlainText }
        }
    }
}

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dialog
    objectName: "powerConfirmDialog"
    property var operations: scanner.operations
    property var state: operations.state
    property var destination: ({})
    property bool submitted: false
    anchors.centerIn: parent; modal: true
    width: Math.min(530, parent.width - 40); padding: 22
    closePolicy: state.powerInFlight ? Popup.NoAutoClose : Popup.CloseOnEscape
    background: Rectangle { color: Theme.surface; radius: 8; border.color: Theme.border }
    function request(action) {
        if (!operations.preparePower(action)) return;
        destination = operations.state.powerPending;
        submitted = false; delay.text = "60"; reason.text = "Manutenção de TI";
        open();
    }
    onClosed: operations.discardPower()
    contentItem: ColumnLayout {
        spacing: 14
        Text { text: dialog.destination.action === "reboot" ? "Reiniciar equipamento" : "Desligar equipamento"; color: Theme.ink; font.pixelSize: 20; font.weight: Font.DemiBold }
        Text { objectName: "powerDestination"; text: String(dialog.destination.name || "") + "\n" + String(dialog.destination.ip || "") + " · " + String(dialog.destination.environment || ""); textFormat: Text.PlainText; color: Theme.ink; wrapMode: Text.Wrap; Layout.fillWidth: true }
        Text { text: "Confira o destino. Aplicativos com alterações não salvas não serão forçados a fechar."; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
        Text { text: "Contagem em segundos (30–600)"; color: Theme.muted; font.pixelSize: 12; visible: !dialog.submitted }
        AppField { id: delay; objectName: "powerDelay"; text: "60"; validator: IntValidator { bottom: 30; top: 600 } Layout.fillWidth: true; visible: !dialog.submitted }
        Text { text: "Mensagem para os usuários"; color: Theme.muted; font.pixelSize: 12; visible: !dialog.submitted }
        AppField { id: reason; objectName: "powerReason"; maximumLength: 240; text: "Manutenção de TI"; Layout.fillWidth: true; visible: !dialog.submitted }
        Text { text: dialog.state.powerInFlight ? "Enviando solicitação…" : dialog.state.powerStatus; visible: dialog.submitted; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true; textFormat: Text.PlainText }
        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            AppButton { objectName: "powerCancel"; text: dialog.submitted ? "Fechar" : "Voltar"; enabled: !dialog.state.powerInFlight; onClicked: dialog.close() }
            AppButton {
                objectName: "powerAccept"; text: "Confirmar solicitação"; variant: "danger"
                visible: !dialog.submitted; enabled: delay.acceptableInput && reason.text.trim().length > 0
                onClicked: {
                    dialog.submitted = true;
                    dialog.operations.confirmPower(Number(delay.text), reason.text);
                    if (!dialog.operations.state.powerInFlight) dialog.close();
                }
            }
        }
    }
}

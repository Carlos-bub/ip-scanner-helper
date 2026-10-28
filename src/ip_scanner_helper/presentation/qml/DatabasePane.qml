import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: pane
    objectName: "databaseScroll"
    property var locations: ({})
    property int retentionIndex: 0
    property int agingIndex: 0
    property string actionError: ""
    readonly property var history: scanner.history
    readonly property var snapshot: history.state
    readonly property bool canMaintain: snapshot.canMaintain && !scanner.state.scanning && !scanner.state.switchBusy && !scanner.state.l2Busy
    signal actionRequested(string action)
    contentWidth: availableWidth
    clip: true
    onVisibleChanged: if (visible) history.refreshDatabaseInfo()
    function bytes(value) { return ((value || 0) / 1048576).toFixed(2) + " MB"; }
    ColumnLayout {
        width: pane.availableWidth; spacing: 16
        Text { text: "Banco de dados e retenção"; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 18; font.weight: Font.DemiBold }
        Text {
            text: pane.locations.database || "Banco indisponível nesta execução"; objectName: "databasePath"
            textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WrapAnywhere
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            AppButton { objectName: "openFolder_database"; text: "Abrir pasta"; enabled: !!pane.locations.database; onClicked: scanner.openStorageFolder("database") }
            AppButton { objectName: "settingsBackup"; text: "Backup do banco"; enabled: pane.snapshot.enabled && !pane.snapshot.busy; onClicked: pane.history.backup() }
            AppButton { objectName: "settingsRestore"; text: "Restaurar backup"; enabled: pane.snapshot.canRestore && !pane.snapshot.busy; onClicked: pane.history.restore() }
        }
        RowLayout {
            Layout.fillWidth: true
            Text {
                objectName: "databaseStats"; text: (pane.snapshot.databaseInfo.session_count || 0) + " coletas · " + (pane.snapshot.databaseInfo.reservation_count || 0) + " reservas · " + pane.bytes(pane.snapshot.databaseInfo.size_bytes) + " de " + pane.bytes(pane.snapshot.databaseInfo.limit_bytes)
                textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.Wrap
            }
            AppButton { objectName: "databaseRefresh"; text: "Atualizar"; variant: "quiet"; enabled: pane.snapshot.enabled && !pane.snapshot.busy; onClicked: pane.history.refreshDatabaseInfo() }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        GridLayout {
            columns: 2; Layout.fillWidth: true; columnSpacing: 18; rowSpacing: 7
            Text { text: "Destacar observações antigas após"; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.Wrap }
            Text { text: "Expurgar coletas encerradas após"; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.Wrap }
            AppCombo {
                objectName: "preferenceAging"; model: ["15 dias", "30 dias", "60 dias", "90 dias"]; Layout.fillWidth: true
                currentIndex: pane.agingIndex; onActivated: pane.agingIndex = currentIndex
            }
            AppCombo {
                objectName: "preferenceRetention"; model: ["Sem expurgo automático", "30 dias", "60 dias", "90 dias", "180 dias", "365 dias"]; Layout.fillWidth: true
                currentIndex: pane.retentionIndex; onActivated: pane.retentionIndex = currentIndex
            }
        }
        Text {
            text: "A idade é informativa no IPAM e considera os registros até a data da coleta selecionada. Um IP sem resposta, mesmo por muitos dias, não está confirmado como livre. Reservas e tags manuais não expiram com as coletas."
            textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
        Text {
            text: "Ao salvar um prazo de expurgo, você ativa a limpeza automática: após o primeiro minuto de execução e depois uma vez por dia, quando não houver operações pendentes. Um backup completo será preservado antes de cada exclusão. Backups não são removidos automaticamente."
            textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            AppButton { objectName: "databasePrune"; text: "Revisar expurgo"; enabled: pane.canMaintain; onClicked: pane.actionRequested("prune") }
            AppButton { objectName: "databaseVacuum"; text: "Otimizar banco (VACUUM)"; enabled: pane.canMaintain; onClicked: pane.actionRequested("vacuum") }
        }
        Text {
            text: "VACUUM reorganiza o arquivo e recupera espaço de páginas vazias. Não altera as observações e pode precisar de espaço temporário em disco. A manutenção manual pausa a agenda; reative quando desejar."
            textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        AppButton {
            objectName: "databaseReset"; text: "Zerar histórico e reiniciar inventário"; enabled: pane.canMaintain
            onClicked: pane.actionRequested("reset")
        }
        Text {
            text: "A limpeza pede confirmação, mantém um backup e preserva reservas, tags, preferências e cofre. Sessões sem encerramento registrado impedem zerar o histórico. Feche outras instâncias antes da manutenção."
            textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
        Text {
            objectName: "databaseMaintenanceStatus"; text: pane.actionError || pane.snapshot.maintenanceStatus
            visible: text.length > 0; textFormat: Text.PlainText; color: pane.actionError ? Theme.danger : Theme.accent
            font.pixelSize: 12; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        Text { text: "Outros arquivos locais"; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 14; font.weight: Font.DemiBold }
        Repeater {
            model: [{key:"settings", label:"Preferências"}, {key:"logs", label:"Registro da aplicação"}]
            delegate: RowLayout {
                required property var modelData
                Layout.fillWidth: true; spacing: 10
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 5
                    Text { text: modelData.label; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 12 }
                    Text { text: pane.locations[modelData.key] || "Indisponível nesta execução"; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 11; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true }
                }
                AppButton { objectName: "openFolder_" + modelData.key; text: "Abrir pasta"; enabled: !!pane.locations[modelData.key]; onClicked: scanner.openStorageFolder(modelData.key) }
            }
        }
    }
    Connections {
        target: pane.history
        function onConfirmationRequested() { confirmation.open(); }
    }
    Dialog {
        id: confirmation; objectName: "databaseConfirmDialog"
        property var plan: ({})
        onAboutToShow: plan = pane.snapshot.maintenancePreview
        parent: Overlay.overlay
        anchors.centerIn: parent; modal: true; width: Math.min(540, parent.width - 60)
        padding: 22; closePolicy: Popup.CloseOnEscape
        onClosed: pane.history.cancelMaintenance()
        background: Rectangle { color: Theme.surface; radius: 8; border.color: Theme.border }
        contentItem: ColumnLayout {
            spacing: 16
            Text { text: confirmation.plan.action === "reset" ? "Zerar histórico?" : "Confirmar expurgo?"; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 20; font.weight: Font.DemiBold }
            Text {
                objectName: "databaseConfirmSummary"; text: "Serão removidas " + (confirmation.plan.count || 0) + " coletas. O banco atual será preservado em um backup antes da exclusão. Reservas e tags manuais permanecerão."
                textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.Wrap
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                AppButton { objectName: "databaseConfirmCancel"; text: "Cancelar"; onClicked: confirmation.close() }
                AppButton { objectName: "databaseConfirmAccept"; text: "Confirmar exclusão"; variant: "primary"; onClicked: { pane.history.confirmMaintenance(); confirmation.close(); } }
            }
        }
    }
}

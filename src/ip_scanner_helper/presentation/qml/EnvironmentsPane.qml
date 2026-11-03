import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: pane
    objectName: "environmentsScroll"
    property var manager: scanner.environments
    property var snapshot: manager.state
    function countLabel(value, singular, plural) { return value + " " + (value === 1 ? singular : plural); }
    contentWidth: availableWidth
    clip: true
    ColumnLayout {
        width: pane.availableWidth; spacing: 16
        RowLayout {
            Layout.fillWidth: true
            Text { text: "Ambientes"; color: Theme.ink; font.pixelSize: 18; font.weight: Font.DemiBold }
            Item { Layout.fillWidth: true }
            AppButton { objectName: "environmentsRefresh"; text: "Atualizar"; enabled: pane.snapshot.enabled && !pane.snapshot.busy; onClicked: pane.manager.refresh() }
        }
        Text {
            text: "Arquive redes fora de uso para retirá-las da seleção. O histórico, as reservas, os favoritos e as identificações continuam disponíveis."
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.muted; font.pixelSize: 13
        }
        Text {
            text: !pane.snapshot.enabled ? "Gestão de ambientes indisponível nesta execução." : pane.snapshot.busy ? "Carregando…" : "Nenhum ambiente salvo. Ambientes de coletas, favoritos e identificações aparecem aqui."
            visible: !pane.snapshot.enabled || pane.snapshot.rows.length === 0
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.muted; font.pixelSize: 13
        }
        Repeater {
            model: pane.snapshot.rows
            delegate: Rectangle {
                required property var modelData
                Layout.fillWidth: true
                implicitHeight: rowContent.implicitHeight + 28
                radius: 6; color: Theme.surface
                border.color: pane.snapshot.selectedId === modelData.id ? Theme.accent : Theme.border
                ColumnLayout {
                    id: rowContent
                    anchors.fill: parent; anchors.margins: 14; spacing: 8
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: modelData.label; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 14; font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                        Text { text: modelData.archived ? "Arquivado" : "Disponível"; color: Theme.muted; font.pixelSize: 12 }
                    }
                    Text {
                        text: pane.countLabel(modelData.sessionCount, "coleta", "coletas") + " · " + pane.countLabel(modelData.reservationCount, "reserva", "reservas") + " · " + pane.countLabel(modelData.favoriteCount, "favorito", "favoritos") + " · " + pane.countLabel(modelData.labelCount, "identificação", "identificações")
                        Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.muted; font.pixelSize: 12
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Item { Layout.fillWidth: true }
                        AppButton {
                            objectName: "archiveEnvironment:" + modelData.id
                            text: modelData.archived ? "Restaurar" : "Arquivar"
                            enabled: pane.snapshot.canModify
                            onClicked: { pane.manager.select(modelData.id); pane.manager.setArchived(!modelData.archived); }
                        }
                        AppButton {
                            objectName: "deleteEnvironment:" + modelData.id
                            text: "Excluir…"; variant: "quiet"
                            enabled: pane.snapshot.canModify
                            onClicked: { pane.manager.select(modelData.id); pane.manager.previewDeletion(); }
                        }
                    }
                }
            }
        }
        Text {
            text: pane.snapshot.status; textFormat: Text.PlainText
            visible: text.length > 0; Layout.fillWidth: true; wrapMode: Text.WrapAnywhere
            color: Theme.muted; font.pixelSize: 12
        }
        Text {
            text: "A exclusão definitiva pede revisão e mantém um backup dos dois bancos. Credenciais SNMP e preferências são preservadas. A política de retenção do histórico também se aplica aos ambientes arquivados. Aguarde as operações em andamento antes de alterar ambientes."
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.muted; font.pixelSize: 12
        }
    }
    Connections {
        target: pane.manager
        function onConfirmationRequested() { confirmation.open(); }
    }
    Dialog {
        id: confirmation; objectName: "environmentConfirmDialog"
        property var plan: ({})
        parent: Overlay.overlay; anchors.centerIn: parent
        modal: true; padding: 22; width: Math.min(560, parent.width - 40)
        closePolicy: Popup.CloseOnEscape
        onAboutToShow: { plan = pane.snapshot.preview; nameField.text = ""; }
        onClosed: pane.manager.cancelDeletion()
        background: Rectangle { color: Theme.surface; radius: 8; border.color: Theme.border }
        contentItem: ColumnLayout {
            spacing: 16
            Text { text: "Excluir ambiente definitivamente?"; color: Theme.ink; font.pixelSize: 20; font.weight: Font.DemiBold; wrapMode: Text.Wrap; Layout.fillWidth: true }
            Text {
                objectName: "environmentConfirmSummary"
                text: (confirmation.plan.label || "") + "\n\nA exclusão removerá " + pane.countLabel(confirmation.plan.sessionCount || 0, "coleta", "coletas") + ", " + pane.countLabel(confirmation.plan.reservationCount || 0, "reserva", "reservas") + " e suas tags, " + pane.countLabel(confirmation.plan.favoriteCount || 0, "favorito", "favoritos") + " e " + pane.countLabel(confirmation.plan.labelCount || 0, "identificação", "identificações") + ". Os outros ambientes e as credenciais SNMP serão preservados."
                textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 13; wrapMode: Text.Wrap; Layout.fillWidth: true
            }
            Text { text: "Digite o nome exato do ambiente para confirmar:"; color: Theme.ink; font.pixelSize: 13; wrapMode: Text.Wrap; Layout.fillWidth: true }
            AppField { id: nameField; objectName: "environmentConfirmName"; Layout.fillWidth: true; maximumLength: 128 }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                AppButton { objectName: "environmentConfirmCancel"; text: "Cancelar"; onClicked: confirmation.close() }
                AppButton {
                    objectName: "environmentConfirmAccept"; text: "Excluir definitivamente"; variant: "danger"
                    enabled: pane.snapshot.canModify && nameField.text === confirmation.plan.label
                    onClicked: { pane.manager.confirmDeletion(nameField.text); confirmation.close(); }
                }
            }
        }
    }
}

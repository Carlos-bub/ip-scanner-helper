import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: pane
    property int intervalIndex: 0
    property string actionError: ""
    property var agenda: scanner.scheduler.state
    signal activateRequested()
    contentWidth: availableWidth
    clip: true
    ColumnLayout {
        width: pane.availableWidth
        spacing: 18
        Text { text: "Agenda de varreduras"; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 18; font.weight: Font.DemiBold }
        Text {
            text: "Repita a coleta enquanto o aplicativo estiver aberto. Cada execução usa a faixa, o ambiente, a interface e os parâmetros confirmados ao ativar."
            textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 13; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 7
            Text { text: "Intervalo entre coletas"; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 13 }
            AppCombo {
                objectName: "preferenceScheduleInterval"; Layout.fillWidth: true
                model: ["Desativado", "15 minutos", "30 minutos", "1 hora", "6 horas", "Diário · 24 horas"]
                currentIndex: pane.intervalIndex
                onActivated: { pane.intervalIndex = currentIndex; pane.actionError = ""; }
            }
            Text {
                text: "Salve o intervalo antes de ativar. A primeira coleta aguarda esse intervalo; as próximas contam a partir do término da anterior."
                textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true
            }
        }
        Rectangle {
            Layout.fillWidth: true; implicitHeight: scheduleStatus.implicitHeight + 32
            color: Theme.subtle; radius: 8; border.color: Theme.border
            ColumnLayout {
                id: scheduleStatus; anchors.fill: parent; anchors.margins: 16; spacing: 10
                RowLayout {
                    Layout.fillWidth: true
                    Rectangle { width: 7; height: 7; radius: 4; color: pane.agenda.active ? Theme.accent : Theme.muted }
                    Text { objectName: "scheduleStatus"; text: pane.agenda.label; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 15; font.weight: Font.DemiBold }
                    Item { Layout.fillWidth: true }
                }
                Text {
                    objectName: "scheduleNextRun"; visible: pane.agenda.nextRun.length > 0; text: "Próxima coleta · " + pane.agenda.nextRun
                    textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 13; wrapMode: Text.Wrap; Layout.fillWidth: true
                }
                Text {
                    visible: pane.agenda.summary.length > 0; text: pane.agenda.summary
                    textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true
                }
                Text {
                    objectName: "scheduleMessage"; text: pane.actionError || pane.agenda.message
                    textFormat: Text.PlainText; color: pane.actionError ? Theme.danger : Theme.muted
                    font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            AppButton {
                objectName: "scheduleActivate"; text: "Ativar nesta sessão"; variant: "primary"
                enabled: !scanner.state.demo && !pane.agenda.active && !scanner.state.scanning
                onClicked: { pane.actionError = ""; pane.activateRequested(); }
            }
            AppButton {
                objectName: "schedulePause"; text: "Pausar agenda"; enabled: pane.agenda.active
                onClicked: { pane.actionError = ""; scanner.scheduler.pause(); }
            }
            Item { Layout.fillWidth: true }
        }
        Text {
            text: "Defina a interface e o ambiente no Inventário. Mudanças nesses dados ou nos parâmetros pausam a agenda. Uma coleta manual também a pausa. Pausar a agenda permite que a coleta atual termine; use Interromper no Inventário para cancelá-la."
            textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
        Text {
            text: "Se houver outra operação, o horário será adiado sem formar fila. Ao retomar o computador, um novo intervalo será aguardado. Fechar o aplicativo encerra a agenda; reabrir exige nova ativação."
            textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
    }
}

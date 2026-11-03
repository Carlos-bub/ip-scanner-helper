import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dialog
    objectName: "bulkCategoryDialog"
    property var manager: scanner.bulkCategories
    property var snapshot: manager.state
    parent: Overlay.overlay; anchors.centerIn: parent
    width: Math.min(590, parent.width - 40)
    height: Math.min(540, parent.height - 40, 330 + Math.min(snapshot.rows.length, 6) * 32 + (snapshot.needsEnvironment ? 44 : 0))
    modal: true; padding: 22; closePolicy: snapshot.busy ? Popup.NoAutoClose : Popup.CloseOnEscape
    onRejected: manager.cancel()
    background: Rectangle { color: Theme.surface; radius: 8; border.color: Theme.border }
    Connections {
        target: dialog.manager
        function onStateChanged() {
            if (dialog.snapshot.editorOpen && !dialog.visible) dialog.open();
            else if (!dialog.snapshot.editorOpen && dialog.visible) dialog.close();
        }
    }
    onAboutToShow: { category.currentIndex = -1; environment.text = snapshot.environmentName; }
    contentItem: ColumnLayout {
        spacing: 14
        Text { text: "Definir categoria em lote"; color: Theme.ink; font.pixelSize: 20; font.weight: Font.DemiBold; wrapMode: Text.Wrap; Layout.fillWidth: true }
        Text { text: dialog.snapshot.note; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
        Text { text: dialog.snapshot.needsEnvironment ? "Confirme o ambiente destes resultados" : "Ambiente: " + dialog.snapshot.environmentName; textFormat: Text.PlainText; color: Theme.ink; font.pixelSize: 13; wrapMode: Text.Wrap; Layout.fillWidth: true }
        AppField { id: environment; objectName: "bulkCategoryEnvironment"; visible: dialog.snapshot.needsEnvironment; enabled: !dialog.snapshot.busy; maximumLength: 120; Layout.fillWidth: true; placeholderText: "Nome exclusivo desta rede" }
        AppCombo { id: category; objectName: "bulkCategoryChoice"; model: dialog.snapshot.categoryOptions; currentIndex: -1; displayText: currentIndex < 0 ? "Escolha uma categoria" : currentText; enabled: !dialog.snapshot.busy; Layout.fillWidth: true }
        Text { text: category.currentIndex === 0 ? "Automática remove apenas a categoria manual dos selecionados. Apelidos serão mantidos." : "A categoria escolhida será definida por você neste ambiente."; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
        ListView {
            objectName: "bulkCategoryPreview"
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true
            model: dialog.snapshot.rows
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            delegate: RowLayout {
                required property var modelData
                width: ListView.view.width; height: 32; spacing: 14
                Text { text: modelData.ip; color: Theme.ink; font.family: "Consolas"; font.pixelSize: 12; Layout.preferredWidth: 130 }
                Text { text: modelData.name; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; elide: Text.ElideRight; Layout.fillWidth: true }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            AppButton { objectName: "bulkCategoryCancel"; text: "Cancelar"; enabled: !dialog.snapshot.busy; onClicked: dialog.manager.cancel() }
            AppButton {
                objectName: "bulkCategorySave"; text: dialog.snapshot.busy ? "Salvando…" : "Aplicar aos selecionados"; variant: "primary"
                enabled: !dialog.snapshot.busy && category.currentIndex >= 0 && (!dialog.snapshot.needsEnvironment || environment.text.trim().length > 0)
                onClicked: dialog.manager.save(category.currentIndex, environment.text)
            }
        }
    }
}

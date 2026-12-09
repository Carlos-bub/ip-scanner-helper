import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models

Rectangle {
    id: bar
    property bool compact: false
    implicitHeight: controls.implicitHeight + (compact ? 24 : 32)
    color: Theme.surface; radius: Theme.radius; border.color: Theme.border
    property var state: scanner.state
    property var ops: scanner.operations.state
    readonly property string community: communityField.text
    readonly property int workers: Number(workersField.text)
    readonly property real targetTimeout: Number(timeoutField.text)
    signal settingsRequested(int tab)

    function syncSettings() {
        let settings = scanner.state;
        modeBox.currentIndex = settings.mode === "Rápido" ? 0 : 1;
        workersField.text = String(settings.workers);
        timeoutField.text = String(settings.targetTimeout);
    }
    function rememberDefaults() {
        if (workersField.acceptableInput && timeoutField.acceptableInput)
            scanner.setScanDefaults(modeBox.currentText, bar.workers, bar.targetTimeout);
    }
    function focusEnvironment() { environmentField.forceActiveFocus(); }
    Component.onCompleted: syncSettings()
    Connections { target: scanner; function onSettingsChanged() { bar.syncSettings(); } }

    RowLayout {
        id: controls
        anchors.fill: parent; anchors.margins: bar.compact ? 12 : 16; spacing: 12
        ColumnLayout {
            Layout.fillWidth: true; Layout.preferredWidth: 240; Layout.maximumWidth: 300; Layout.minimumWidth: 165; spacing: 6
            Text { text: "Ambiente"; color: Theme.muted; font.pixelSize: 11; font.weight: Font.DemiBold }
            AppField {
                id: environmentField; objectName: "environmentField"
                Layout.fillWidth: true; maximumLength: 120; rightPadding: 34
                text: bar.state.environmentName; placeholderText: "Nome da rede"
                enabled: !bar.state.scanning && !scanner.bulkCategories.state.busy
                onTextEdited: scanner.setEnvironmentName(text)
                Accessible.description: "Nome exclusivo desta rede para favoritos, identificação e histórico."
                AppButton {
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    implicitWidth: 30; implicitHeight: 30
                    objectName: "savedEnvironmentsButton"
                    iconName: "chevronDown"; iconOnly: true; text: "Ambientes salvos"; variant: "quiet"
                    visible: bar.ops.environmentOptions.length > 1
                    onClicked: environments.popup()
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true; Layout.preferredWidth: 360; Layout.minimumWidth: 190; spacing: 6
            Text { text: bar.ops.onlyFavorites ? "Alvos da coleta" : "Faixa de IPs"; color: Theme.muted; font.pixelSize: 11; font.weight: Font.DemiBold }
            AppField {
                objectName: "targetField"; Layout.fillWidth: true
                text: bar.ops.onlyFavorites ? "" : bar.state.target
                placeholderText: bar.ops.onlyFavorites ? bar.ops.favoriteCount + " favoritos deste ambiente" : "192.168.1.0/24"
                enabled: !bar.state.scanning && !bar.ops.onlyFavorites
                onTextEdited: scanner.setTarget(text)
                onAccepted: scanButton.clicked()
            }
        }
        ColumnLayout {
            spacing: 6
            Text { text: "Identificação"; color: Theme.muted; font.pixelSize: 11; font.weight: Font.DemiBold }
            AppCombo {
                id: modeBox; objectName: "modeBox"; Layout.preferredWidth: 110
                model: ["Rápido", "Completo"]; enabled: !bar.state.scanning
                onActivated: { scanner.setMode(currentText); bar.rememberDefaults(); }
            }
        }
        AppButton {
            id: parametersButton; objectName: "optionsButton"; text: "Parâmetros"
            Layout.alignment: Qt.AlignBottom; hint: "Interface, credencial SNMP e limites da próxima coleta"
            onClicked: parameters.visible ? parameters.close() : parameters.open()
        }
        AppButton {
            id: scanButton; objectName: "scanButton"
            Layout.preferredWidth: 158; Layout.alignment: Qt.AlignBottom
            iconName: bar.state.scanning ? "stop" : "scan"
            text: bar.state.stopping ? "Encerrando…" : bar.state.scanning ? "Parar coleta" : bar.ops.onlyFavorites ? "Varrer favoritos" : "Varrer rede"
            variant: bar.state.scanning ? "danger" : "primary"
            enabled: !bar.state.demo && !bar.state.stopping && (bar.state.scanning || (!bar.ops.onlyFavorites || (bar.ops.favoriteCount > 0 && !bar.ops.favoritesBusy)))
            onClicked: {
                if (!enabled) return;
                if (bar.state.scanning) scanner.stopScan();
                else if (bar.ops.onlyFavorites) scanner.operations.scanFavorites(bar.community, bar.workers, bar.targetTimeout);
                else scanner.startScan(bar.community, bar.workers, bar.targetTimeout);
            }
        }
    }

    AppMenu {
        id: environments
        Instantiator {
            model: bar.ops.environmentOptions.slice(1)
            delegate: AppMenuItem { required property string modelData; objectName: "savedEnvironment:" + modelData; text: modelData; onTriggered: scanner.setEnvironmentName(modelData) }
            onObjectAdded: function(index, object) { environments.insertItem(index, object); }
            onObjectRemoved: function(index, object) { environments.removeItem(object); }
        }
    }
    Popup {
        id: parameters; objectName: "scanParameters"
        parent: parametersButton
        width: Math.min(610, Overlay.overlay.width - 40); padding: 20
        x: Math.max(20 - parametersButton.mapToItem(Overlay.overlay, 0, 0).x, parent.width - width)
        y: parent.height + 8
        focus: true; closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
        background: Rectangle { color: Theme.surface; radius: Theme.radius; border.color: Theme.menuBorder }
        contentItem: ColumnLayout {
            spacing: 14
            Text { text: "Parâmetros da coleta"; color: Theme.ink; font.pixelSize: 17; font.weight: Font.DemiBold }
            Text { text: "Aplicados à próxima execução."; color: Theme.muted; font.pixelSize: 12 }
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                AppCombo {
                    Layout.fillWidth: true; model: bar.state.interfaceLabels; currentIndex: bar.state.interfaceIndex
                    displayText: currentIndex >= 0 ? currentText : "Interface · faixa informada manualmente"
                    enabled: !bar.state.demo && !bar.state.scanning
                    onActivated: scanner.selectInterface(currentIndex)
                }
                AppButton { text: "Atualizar"; enabled: !bar.state.demo && !bar.state.scanning && !bar.state.interfacesBusy; onClicked: scanner.refreshInterfaces() }
            }
            Text { text: "Credencial SNMP"; color: Theme.muted; font.pixelSize: 12 }
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                AppCombo { Layout.fillWidth: true; model: bar.state.credentialLabels; currentIndex: bar.state.credentialIndex; enabled: !bar.state.scanning && !bar.state.demo; onActivated: scanner.selectCredential(bar.state.credentialIds[currentIndex]) }
                AppButton { text: "Gerenciar"; onClicked: { parameters.close(); bar.settingsRequested(3); } }
            }
            AppField {
                id: communityField; Layout.fillWidth: true; text: "public"; echoMode: TextInput.Password
                visible: bar.state.credentialId.length === 0
                enabled: !bar.state.scanning; placeholderText: "Comunidade SNMP de leitura"
                onTextEdited: scanner.scheduler.pause("Comunidade manual alterada. Ative a agenda novamente para confirmar seu uso.")
            }
            RowLayout {
                Layout.fillWidth: true; spacing: 16
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 5
                    Text { text: "Consultas simultâneas"; color: Theme.muted; font.pixelSize: 12 }
                    AppField { id: workersField; objectName: "workersField"; Layout.fillWidth: true; validator: IntValidator { bottom: 1; top: 128 } enabled: !bar.state.scanning; onEditingFinished: bar.rememberDefaults() }
                }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 5
                    Text { text: "Limite por IP (s)"; color: Theme.muted; font.pixelSize: 12 }
                    AppField { id: timeoutField; objectName: "targetTimeoutField"; Layout.fillWidth: true; validator: DoubleValidator { bottom: 0.01; top: 300; decimals: 2; locale: "C" } enabled: !bar.state.scanning; onEditingFinished: bar.rememberDefaults() }
                }
            }
            Text { text: bar.state.portProfile + " · " + bar.state.portCount + " portas TCP"; color: Theme.muted; font.pixelSize: 12; textFormat: Text.PlainText }
            AppButton { text: "Configurar portas e tempos"; variant: "quiet"; onClicked: { parameters.close(); bar.settingsRequested(0); } }
        }
    }
}

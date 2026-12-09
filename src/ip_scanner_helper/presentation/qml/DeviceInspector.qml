import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: inspector
    property var device: ({})
    property bool interactive: true
    property string evidenceText: ""
    property int currentTab: 0
    property string inspectedIp: ""
    property var recognition: scanner.recognition
    readonly property var editState: recognition.state
    readonly property var ops: scanner.operations.state
    readonly property var actions: device.actions || ({copyIp: true, ping: true})
    readonly property bool editing: interactive && editState.editorOpen && editState.ip === device.ip
    signal closed()
    signal inspectRequested(string ip)
    signal mapRequested()
    signal l2Requested()
    signal powerRequested(string action)
    color: Theme.surface; border.color: Theme.border; radius: Theme.radius

    function fieldValue(key) { return String(device[key] || "Não disponível"); }
    function nameText() {
        if (device.displayName) return device.displayName;
        let name = String(device.nome || "");
        return !name || name === "Dispositivo ativo" ? "Nome não obtido" : name;
    }
    onDeviceChanged: {
        let ip = String(device.ip || "");
        if (inspectedIp !== ip) { inspectedIp = ip; currentTab = 0; }
    }
    onCurrentTabChanged: {
        if (currentTab === 3 && interactive && device.ip && ops.adminIp !== device.ip && !ops.windowsBusy)
            scanner.operations.openWindows();
    }
    onEditingChanged: {
        if (editing) { nameField.text = editState.name; categoryField.currentIndex = editState.categoryIndex; environmentField.text = editState.environmentName; currentTab = 0; }
    }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 16; spacing: 12
        RowLayout {
            Layout.fillWidth: true
            Text { text: "Equipamento"; color: Theme.muted; font.pixelSize: 11; Layout.fillWidth: true }
            AppButton { text: "Fechar"; variant: "quiet"; implicitHeight: 28; onClicked: { if (inspector.editing) inspector.recognition.discard(); inspector.closed(); } }
        }
        Text { text: inspector.nameText(); color: Theme.ink; font.pixelSize: 19; font.weight: Font.DemiBold; wrapMode: Text.Wrap; Layout.fillWidth: true; maximumLineCount: 3; elide: Text.ElideRight; textFormat: Text.PlainText }
        RowLayout {
            Layout.fillWidth: true
            Text { text: inspector.device.ip || ""; color: Theme.muted; font.family: "Consolas"; font.pixelSize: 12; Layout.fillWidth: true; textFormat: Text.PlainText }
            AppButton { objectName: "toggleFavorite"; visible: inspector.interactive; iconName: "star"; iconOnly: true; text: inspector.ops.favoriteIps.indexOf(inspector.device.ip) >= 0 ? "Remover favorito" : "Favoritar"; variant: inspector.ops.favoriteIps.indexOf(inspector.device.ip) >= 0 ? "normal" : "quiet"; implicitHeight: 30; enabled: !inspector.ops.favoritesBusy; onClicked: scanner.operations.toggleFavorite() }
        }
        Text { text: inspector.device.collectionState || inspector.device.status || ""; visible: text.length > 0; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true; textFormat: Text.PlainText }
        RowLayout {
            Layout.fillWidth: true; spacing: 0
            Repeater {
                model: ["Identidade", "Serviços", "Evidências", "Ações"]
                delegate: AppButton {
                    required property int index
                    required property string modelData
                    text: modelData; variant: "quiet"; implicitWidth: 60; implicitHeight: 34; Layout.fillWidth: true
                    font.pixelSize: 11
                    onClicked: inspector.currentTab = index
                    objectName: inspector.interactive ? "inspectorTab" + index : "topologyInspectorTab" + index
                    Rectangle { height: 2; width: parent.width - 12; anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; radius: 1; color: inspector.currentTab === index ? Theme.accent : "transparent" }
                }
            }
        }
        ScrollView {
            id: scroll; Layout.fillWidth: true; Layout.fillHeight: true; contentWidth: availableWidth; clip: true
            ColumnLayout {
                width: scroll.availableWidth; spacing: 14
                ColumnLayout {
                    visible: inspector.currentTab === 0; Layout.fillWidth: true; spacing: 12
                    Repeater {
                        model: [{k:"tipo",l:"Categoria"},{k:"fabricante",l:"Fabricante"},{k:"mac",l:"Endereço MAC"}]
                        delegate: InfoField { required property var modelData; Layout.fillWidth: true; label: modelData.l; value: inspector.fieldValue(modelData.k); mono: modelData.k === "mac" }
                    }
                    Text { text: inspector.device.identitySource || inspector.device.origem || ""; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true; textFormat: Text.PlainText }
                    AppButton { objectName: "editIdentificationButton"; text: "Editar nome e categoria"; visible: inspector.interactive && !inspector.editing; Layout.fillWidth: true; enabled: !scanner.state.demo && !scanner.state.scanning && !inspector.editState.busy && scanner.state.viewMode !== "history"; onClicked: inspector.recognition.openEditor() }
                    ColumnLayout {
                        visible: inspector.editing; Layout.fillWidth: true; spacing: 10
                        Text { text: "Ambiente dos resultados atuais"; visible: inspector.editState.needsEnvironment; color: Theme.muted; font.pixelSize: 12 }
                        AppField { id: environmentField; objectName: "identificationEnvironment"; visible: inspector.editState.needsEnvironment; Layout.fillWidth: true; maximumLength: 120; placeholderText: "Ex.: Matriz ou Casa"; enabled: !inspector.editState.busy }
                        Text { text: "Nome / apelido para exibição"; color: Theme.muted; font.pixelSize: 12 }
                        AppField { id: nameField; objectName: "identificationName"; Layout.fillWidth: true; maximumLength: 120; placeholderText: "Vazio para usar o nome automático"; enabled: !inspector.editState.busy }
                        Text { text: "Categoria"; color: Theme.muted; font.pixelSize: 12 }
                        AppCombo { id: categoryField; objectName: "identificationCategory"; Layout.fillWidth: true; model: inspector.editState.categoryOptions; enabled: !inspector.editState.busy }
                        Text { text: inspector.editState.note; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true; textFormat: Text.PlainText }
                        RowLayout {
                            Layout.fillWidth: true
                            AppButton { text: "Cancelar"; enabled: !inspector.editState.busy; onClicked: inspector.recognition.discard() }
                            AppButton { objectName: "identificationSave"; text: inspector.editState.busy ? "Salvando…" : inspector.editState.needsEnvironment ? "Salvar e associar" : "Salvar"; variant: "primary"; Layout.fillWidth: true; enabled: !inspector.editState.busy && (!inspector.editState.needsEnvironment || environmentField.text.trim().length > 0); onClicked: inspector.recognition.save(nameField.text, categoryField.currentIndex, environmentField.text) }
                        }
                        AppButton { objectName: "identificationReset"; text: "Restaurar automático"; visible: !inspector.editState.needsEnvironment; variant: "quiet"; Layout.fillWidth: true; enabled: !inspector.editState.busy; onClicked: inspector.recognition.save("", 0) }
                    }
                }
                ColumnLayout {
                    visible: inspector.currentTab === 1; Layout.fillWidth: true; spacing: 12
                    Repeater {
                        model: [{k:"portas",l:"Serviços TCP"},{k:"latencia",l:"Latência ICMP"},{k:"usuarios_windows",l:"Usuários observados"},{k:"web_title",l:"Título da página"},{k:"ssl_cn",l:"Certificado"}]
                        delegate: InfoField { required property var modelData; Layout.fillWidth: true; label: modelData.l; value: inspector.fieldValue(modelData.k) }
                    }
                }
                ColumnLayout {
                    visible: inspector.currentTab === 2; Layout.fillWidth: true; spacing: 12
                    Repeater {
                        model: [{k:"origem",l:"Origem do nome"},{k:"identityNote",l:"Sobre a identificação"},{k:"identification_note",l:"Cadastro neste ambiente"},{k:"nome_detectado",l:"Nome automático"},{k:"category_origin",l:"Origem da categoria"},{k:"tipo_detectado",l:"Categoria automática"},{k:"confianca",l:"Confiança da categoria"},{k:"evidencia_categoria",l:"Evidência da categoria"},{k:"origem_mac",l:"Origem do MAC"},{k:"so_estimado",l:"Hipótese de SO (TTL)"},{k:"evidenciasTexto",l:"Respostas recebidas"},{k:"dns_ptr",l:"DNS reverso"},{k:"netbios_name",l:"Nome local"},{k:"local_name_source",l:"Protocolo do nome local"},{k:"snmp_descr",l:"Descrição SNMP"}]
                        delegate: InfoField { required property var modelData; visible: !!inspector.device[modelData.k]; Layout.fillWidth: true; label: modelData.l; value: inspector.fieldValue(modelData.k) }
                    }
                    TextArea { visible: inspector.evidenceText.length > 0; text: inspector.evidenceText; textFormat: TextEdit.PlainText; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; color: Theme.ink; font.pixelSize: 12; background: null; Layout.fillWidth: true }
                }
                ColumnLayout {
                    visible: inspector.currentTab === 3 && inspector.interactive; Layout.fillWidth: true; spacing: 14
                    GridLayout {
                        columns: 2; Layout.fillWidth: true; columnSpacing: 6; rowSpacing: 6
                        AppButton { objectName: "actionCopyIp"; text: "Copiar IP"; Layout.fillWidth: true; onClicked: scanner.copy("ip") }
                        AppButton { objectName: "actionCopyMac"; text: "Copiar MAC"; visible: !!inspector.actions.copyMac; Layout.fillWidth: true; onClicked: scanner.copy("mac") }
                        Repeater {
                            model: [{k:"ping",l:"Ping contínuo"},{k:"http",l:"Abrir HTTP"},{k:"https",l:"Abrir HTTPS"},{k:"rdp",l:"Acesso RDP"},{k:"ssh",l:"Terminal SSH"},{k:"smb",l:"Pastas SMB"},{k:"wol",l:"Wake-on-LAN"},{k:"radmin",l:"Radmin"}]
                            delegate: AppButton {
                                required property var modelData
                                objectName: inspector.interactive ? "action" + modelData.k.charAt(0).toUpperCase() + modelData.k.slice(1) : ""
                                visible: !!inspector.actions[modelData.k]; text: modelData.k === "wol" && scanner.state.wolBusy ? "Enviando…" : modelData.l; Layout.fillWidth: true
                                enabled: !scanner.state.demo && !(modelData.k === "wol" && scanner.state.wolBusy)
                                onClicked: scanner.action(modelData.k)
                            }
                        }
                    }
                    AppButton { text: "Mapear portas do switch"; visible: !!inspector.actions.switchTools; Layout.fillWidth: true; enabled: !scanner.state.demo && !scanner.state.scanning && !scanner.state.l2Busy && !scanner.state.switchBusy; onClicked: inspector.mapRequested() }
                    AppButton { objectName: "openL2"; text: "Consultar vizinhos e VLANs"; visible: !!inspector.actions.switchTools; Layout.fillWidth: true; enabled: !scanner.state.demo && !scanner.state.scanning && !scanner.state.switchBusy && !scanner.state.l2Busy; onClicked: inspector.l2Requested() }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
                    WindowsToolsPane { Layout.fillWidth: true; deviceIp: String(inspector.device.ip || ""); onPowerRequested: function(action) { inspector.powerRequested(action); } }
                }
                Text { visible: inspector.currentTab === 3 && !inspector.interactive; text: "Abra este equipamento na lista de dispositivos para editar a identificação e acessar as ferramentas."; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
            }
        }
        AppButton { objectName: inspector.interactive ? "" : "topologyInspect"; visible: !inspector.interactive; text: "Ver nos dispositivos"; Layout.fillWidth: true; onClicked: inspector.inspectRequested(inspector.device.ip) }
    }
}

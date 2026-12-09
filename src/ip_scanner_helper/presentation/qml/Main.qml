import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models

ApplicationWindow {
    id: root
    objectName: "scannerWindow"
    width: 1440; height: 900
    minimumWidth: 960; minimumHeight: 640
    visible: true
    title: "IP Scanner Helper"
    color: Theme.background
    font.family: Theme.font
    font.pixelSize: 14
    palette.window: Theme.surface
    palette.windowText: Theme.ink
    palette.base: Theme.surface
    palette.text: Theme.ink
    palette.button: Theme.surface
    palette.buttonText: Theme.ink
    palette.highlight: Theme.accent
    palette.highlightedText: Theme.accentInk
    property int currentPage: 0
    readonly property bool compact: height < 720
    property int pendingPage: 0
    property bool discardOnExit: false
    onClosing: function(event) {
        if (!discardOnExit && currentPage === 4 && preferencesDialog.hasChanges()) {
            event.accepted = false; pendingPage = -1; unsavedDialog.open();
        }
    }
    function navigate(index) {
        if (index === currentPage) return;
        if (currentPage === 4 && preferencesDialog.hasChanges()) {
            pendingPage = index;
            unsavedDialog.open();
            return;
        }
        activatePage(index);
    }
    function activatePage(index) {
        if (index === -1) { discardOnExit = true; root.close(); return; }
        if (currentPage === 4 && index !== 4) preferencesDialog.close();
        currentPage = index;
        scanner.history.setAddressView(index === 2);
        if (index === 4) { preferencesDialog.requestedTab = 0; preferencesDialog.open(); }
        if (index === 2 || index === 3) historyDialog.open();
        if (index === 1) topologyPage.refresh(true);
    }
    function openSettings(tab) {
        if (currentPage !== 4) navigate(4);
        if (currentPage === 4) preferencesDialog.currentTab = tab;
    }
    property string qualityFilter: "Todos"
    function clearFilters() {
        searchField.clear(); categoryBox.currentIndex = 0; qualityFilter = "Todos";
        scanner.category("Todas as categorias"); scanner.quality("Todos");
        scanner.operations.showFavorites(false);
    }
    property string hoveredIp: ""
    property string switchMethod: "snmp"
    property real savedScroll: 0
    property var state: scanner.state
    property var ops: scanner.operations.state
    property var bulk: scanner.bulkCategories.state
    function syncSettings() { Theme.mode = scanner.state.theme; scanToolbar.syncSettings(); }
    Component.onCompleted: syncSettings()
    Connections { target: scanner; function onSettingsChanged() { root.syncSettings(); } function onColumnsChanged() { table.clearColumnWidths(); table.forceLayout(); } }

    Shortcut { sequence: "Ctrl+F"; onActivated: { root.navigate(0); if (root.currentPage === 0) searchField.forceActiveFocus(); } }
    Shortcut { sequence: "Escape"; enabled: root.currentPage === 0; onActivated: root.clearFilters() }

    Rectangle {
        id: appbar
        height: root.compact ? 56 : 68
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        color: Theme.surface
        Rectangle { height: 1; color: Theme.border; anchors.bottom: parent.bottom; width: parent.width }
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 20; anchors.rightMargin: 20; spacing: 6
            Rectangle {
                Layout.preferredWidth: 40; Layout.preferredHeight: 40
                color: Theme.accentSoft; radius: 12
                Image {
                    objectName: "appLogo"
                    source: "../assets/app.png"
                    sourceSize.width: 96; sourceSize.height: 96
                    anchors.centerIn: parent; width: 30; height: 30
                    fillMode: Image.PreserveAspectFit
                    smooth: true; mipmap: true
                }
            }
            ColumnLayout {
                spacing: 2; Layout.leftMargin: 4; Layout.rightMargin: root.width < 1200 ? 6 : 20
                Text { text: root.width < 1200 ? "Scanner" : "IP Scanner Helper"; font.pixelSize: 14; font.weight: Font.DemiBold; color: Theme.ink; textFormat: Text.PlainText }
                Text { visible: root.width >= 1200; text: "INVENTÁRIO DE REDE"; font.pixelSize: 9; font.letterSpacing: 1.2; color: Theme.muted }
            }
            AppButton { objectName: "navInventory"; text: "Dispositivos"; iconName: root.width >= 1280 ? "inventory" : ""; variant: root.currentPage === 0 ? "selected" : "quiet"; font.weight: root.currentPage === 0 ? Font.DemiBold : Font.Normal; onClicked: root.navigate(0) }
            AppButton { objectName: "navTopology"; text: "Topologia"; iconName: root.width >= 1280 ? "topology" : ""; variant: root.currentPage === 1 ? "selected" : "quiet"; onClicked: root.navigate(1) }
            AppButton { objectName: "navAddresses"; text: "Endereços IP"; iconName: root.width >= 1280 ? "addresses" : ""; variant: root.currentPage === 2 ? "selected" : "quiet"; onClicked: root.navigate(2) }
            AppButton { objectName: "openHistory"; text: "Histórico"; iconName: root.width >= 1280 ? "history" : ""; variant: root.currentPage === 3 ? "selected" : "quiet"; onClicked: root.navigate(3) }
            Item { Layout.fillWidth: true }
            Rectangle {
                visible: root.state.demo && root.width > 1150
                implicitWidth: demoLabel.implicitWidth + 20; implicitHeight: 26; radius: 13
                color: Theme.subtle; border.color: Theme.border; Layout.rightMargin: 10
                Text { id: demoLabel; anchors.centerIn: parent; text: "Demonstração"; font.pixelSize: 11; color: Theme.muted }
            }
            AppButton { objectName: "preferencesButton"; text: "Configurações"; iconName: "settings"; iconOnly: root.width < 1100; variant: root.currentPage === 4 ? "selected" : "quiet"; onClicked: root.navigate(4) }
        }
    }
    AppMenu {
        id: exportMenu
        AppMenuItem { objectName: "exportCsv"; text: "Planilha CSV · todos os IPs"; enabled: root.state.canExportCsv; onTriggered: scanner.export("csv") }
        AppMenuItem { text: "Inventário em JSON"; enabled: root.state.deviceCount > 0; onTriggered: scanner.export("json") }
        AppMenuSeparator {}
        AppMenuItem { objectName: "exportDrawio"; text: "Diagrama Draw.io (.drawio / .xml)"; enabled: root.state.deviceCount > 0; onTriggered: scanner.export("drawio") }
        AppMenuItem { objectName: "exportDot"; text: "Diagrama Graphviz (.dot)"; enabled: root.state.deviceCount > 0; onTriggered: scanner.export("dot") }
    }

    ColumnLayout {
        id: inventoryPage
        objectName: "inventoryPage"
        visible: root.currentPage === 0
        anchors.top: appbar.bottom; anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: footer.top
        anchors.margins: 16
        spacing: 12
        RowLayout {
            Layout.fillWidth: true; Layout.preferredHeight: root.compact ? 42 : 62
            Layout.leftMargin: 4; Layout.rightMargin: 4; spacing: 24
            ColumnLayout {
                Layout.fillWidth: true; spacing: 4
                Text { text: "Inventário de rede"; color: Theme.ink; font.pixelSize: root.width < 1100 ? 23 : 26; font.weight: Font.DemiBold }
                Text { visible: !root.compact; text: "Equipamentos, serviços e identificação em um só lugar."; color: Theme.muted; font.pixelSize: 12; Layout.fillWidth: true; elide: Text.ElideRight }
            }
            Repeater {
                model: [
                    {label: "Observados", value: root.state.deviceCount, tone: "normal"},
                    {label: "Com categoria", value: root.state.deviceCount - root.state.metrics.sem_categoria, tone: "accent"},
                    {label: "Sem categoria", value: root.state.metrics.sem_categoria, tone: "warning"}
                ]
                delegate: RowLayout {
                    required property var modelData
                    spacing: 20
                    Rectangle { implicitWidth: 1; implicitHeight: 32; color: Theme.border }
                    ColumnLayout {
                        spacing: 1; Layout.minimumWidth: 78
                        Text { text: String(modelData.value); color: modelData.tone === "accent" ? Theme.accent : modelData.tone === "warning" && modelData.value > 0 ? Theme.warning : Theme.ink; font.pixelSize: 24; font.weight: Font.DemiBold }
                        Text { text: modelData.label; color: Theme.muted; font.pixelSize: 11 }
                    }
                }
            }
        }
        ScanToolbar {
            id: scanToolbar; Layout.fillWidth: true
            compact: root.compact
            onSettingsRequested: function(tab) { root.openSettings(tab); }
        }

        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 12
            Rectangle {
                id: inventoryPanel
                Layout.fillWidth: true; Layout.fillHeight: true
                color: Theme.surface; radius: Theme.radius; border.color: Theme.border; clip: true
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 1; spacing: 0
                    RowLayout {
                        Layout.fillWidth: true; Layout.margins: 12; spacing: 8
                        ColumnLayout {
                            Layout.preferredWidth: 130; Layout.maximumWidth: 160; spacing: 3
                            Text { text: "Dispositivos"; color: Theme.ink; font.pixelSize: 18; font.weight: Font.DemiBold }
                            Text { text: root.state.networkContext.environment_label || "Coleta sem ambiente"; visible: root.state.networkContext.target_count > 0; color: Theme.muted; font.pixelSize: 11; Layout.fillWidth: true; elide: Text.ElideRight; textFormat: Text.PlainText }
                        }
                        Text { visible: inventoryPanel.width > 800; text: root.ops.onlyFavorites ? root.state.visibleCount + " favoritos" : root.state.visibleCount + " de " + root.state.deviceCount; color: Theme.muted; font.pixelSize: 12 }
                        AppField { id: searchField; objectName: "searchField"; leadingIcon: "search"; Layout.fillWidth: true; Layout.minimumWidth: 140; placeholderText: "Buscar IP, nome, usuário ou serviço"; onTextChanged: scanner.search(text) }
                        AppButton { id: columnsButton; objectName: "columnsButton"; text: "Colunas"; iconName: "columns"; iconOnly: true; variant: "quiet"; onClicked: columnsPopup.visible ? columnsPopup.close() : columnsPopup.open() }
                        AppButton { objectName: "detailsButton"; text: root.state.detailsOpen ? "Fechar detalhes" : "Detalhes"; iconName: "panel"; iconOnly: inventoryPanel.width < 1000; enabled: root.state.selectedIp.length > 0; variant: "quiet"; onClicked: root.state.detailsOpen ? scanner.closeDetails() : scanner.openDetails() }
                        AppButton { id: exportButton; objectName: "exportButton"; text: "Exportar"; iconName: "export"; iconOnly: inventoryPanel.width < 1000; variant: "quiet"; enabled: root.state.canExportCsv && !root.state.scanning; onClicked: exportMenu.popup() }
                    }
                    RowLayout {
                        Layout.fillWidth: true; Layout.leftMargin: 12; Layout.rightMargin: 12; Layout.bottomMargin: 10; spacing: 6
                        AppButton { objectName: "allDevicesFilter"; text: "Todos"; variant: root.ops.onlyFavorites ? "quiet" : "selected"; implicitHeight: 32; onClicked: scanner.operations.showFavorites(false) }
                        AppButton { objectName: "favoritesFilter"; text: "Favoritos · " + root.ops.favoriteCount; variant: root.ops.onlyFavorites ? "selected" : "quiet"; implicitHeight: 32; onClicked: { if (!root.state.environmentName.length) scanToolbar.focusEnvironment(); scanner.operations.showFavorites(true); } }
                        AppButton { objectName: "unknownCategoryFilter"; text: "Sem categoria"; visible: inventoryPanel.width >= 750; implicitHeight: 32; variant: root.qualityFilter === "Categoria não identificada" ? "normal" : "quiet"; onClicked: { let active = root.qualityFilter === "Categoria não identificada"; root.clearFilters(); if (!active) { root.qualityFilter = "Categoria não identificada"; scanner.quality(root.qualityFilter); } } }
                        AppCombo { id: categoryBox; objectName: "categoryCombo"; Layout.preferredWidth: inventoryPanel.width < 1000 ? 152 : 190; implicitHeight: 32; model: root.state.categories; onActivated: scanner.category(currentText) }
                        AppButton { id: qualityButton; objectName: "identificationFilterButton"; text: root.qualityFilter === "Todos" ? "Identificação" : root.qualityFilter; iconName: "filter"; iconOnly: inventoryPanel.width < 1050; implicitHeight: 32; variant: root.qualityFilter === "Todos" ? "quiet" : "normal"; onClicked: qualityMenu.visible ? qualityMenu.close() : qualityMenu.open() }
                        AppButton { text: "Limpar busca e filtros"; iconName: "close"; iconOnly: true; implicitWidth: 30; implicitHeight: 32; leftPadding: 6; rightPadding: 6; variant: "quiet"; visible: searchField.text.length > 0 || categoryBox.currentIndex > 0 || root.qualityFilter !== "Todos"; onClicked: root.clearFilters() }
                        Item { Layout.fillWidth: true }
                        AppButton { objectName: "bulkSelectionButton"; text: root.bulk.active ? "Concluir seleção" : "Selecionar"; visible: inventoryPanel.width >= 750; implicitHeight: 32; enabled: root.bulk.available; onClicked: scanner.bulkCategories.setActive(!root.bulk.active) }
                        AppButton { objectName: "inventoryToolsButton"; text: "Ferramentas da lista"; iconName: "more"; iconOnly: true; implicitHeight: 32; variant: "quiet"; onClicked: inventoryTools.popup() }
                    }
                    RowLayout {
                        visible: root.bulk.active; Layout.fillWidth: true; Layout.leftMargin: 12; Layout.rightMargin: 12; Layout.bottomMargin: 10; spacing: 8
                        Text { text: root.bulk.count + (root.bulk.count === 1 ? " selecionado" : " selecionados"); color: Theme.ink; font.pixelSize: 12 }
                        AppButton { objectName: "bulkSelectVisible"; text: root.bulk.allVisible ? "Desmarcar visíveis" : "Selecionar visíveis"; implicitHeight: 32; enabled: root.bulk.available; onClicked: scanner.bulkCategories.selectVisible() }
                        AppButton { objectName: "bulkClearSelection"; text: "Limpar seleção"; variant: "quiet"; implicitHeight: 32; enabled: root.bulk.count > 0 && !root.bulk.busy; onClicked: scanner.bulkCategories.clear() }
                        Item { Layout.fillWidth: true }
                        AppButton { objectName: "bulkOpenEditor"; text: "Definir categoria…"; variant: "primary"; implicitHeight: 32; enabled: root.bulk.available && root.bulk.count > 0; onClicked: scanner.bulkCategories.openEditor() }
                    }
                    Text { visible: root.bulk.status.length > 0 && !root.bulk.active; text: root.bulk.status; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12; Layout.leftMargin: 12; Layout.rightMargin: 12; Layout.bottomMargin: 8; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
                    HorizontalHeaderView {
                        id: header
                        objectName: "tableHeader"
                        Layout.fillWidth: true; implicitHeight: 38
                        syncView: table
                        clip: true
                        resizableColumns: false
                        delegate: Rectangle {
                            required property int column
                            required property var display
                            implicitWidth: scanner.columnWidth(column); implicitHeight: 38
                            color: Theme.tableHeader
                            Text { textFormat: Text.PlainText; anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 14; verticalAlignment: Text.AlignVCenter; text: { let state = scanner.state; return scanner.columnTitle(column); } color: Theme.muted; font.pixelSize: 12; font.weight: Font.DemiBold; elide: Text.ElideRight }
                            Rectangle { width: 1; height: 14; color: Theme.border; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter }
                            TapHandler { onTapped: scanner.sortColumn(column) }
                            MouseArea {
                                anchors.right: parent.right; width: 10; height: parent.height
                                cursorShape: Qt.SizeHorCursor
                                property real startX: 0
                                property real startWidth: 0
                                onPressed: function(mouse) { startX = mapToItem(root.contentItem, mouse.x, 0).x; startWidth = parent.width; }
                                onPositionChanged: function(mouse) {
                                    if (pressed) { let size = Math.max(60, Math.min(1200, startWidth + mapToItem(root.contentItem, mouse.x, 0).x - startX)); table.setColumnWidth(column, size); scanner.resizeColumn(column, size); }
                                }
                            }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
                    TableView {
                        id: table
                        objectName: "inventoryTable"
                        Layout.fillWidth: true; Layout.fillHeight: true
                        clip: true
                        model: inventoryModel
                        rowSpacing: 0; columnSpacing: 0
                        reuseItems: true
                        property bool selectionActive: root.bulk.active
                        onSelectionActiveChanged: forceLayout()
                        activeFocusOnTab: true
                        boundsBehavior: Flickable.StopAtBounds
                        columnWidthProvider: function(column) {
                            let explicit = explicitColumnWidth(column);
                            if (explicit >= 0) return column === 0 && root.bulk.active ? Math.max(184, explicit) : explicit;
                            let natural = scanner.columnWidth(column);
                            if (column === 0 && root.bulk.active) natural = Math.max(184, natural);
                            // Share spare space across the descriptive columns,
                            // while preserving every explicit user width.
                            let weight = function(index) { return index === 1 ? 2 : index === 2 || index === columns - 1 ? 1 : 0; };
                            if (weight(column) > 0) {
                                let used = 0, flexible = 0;
                                for (let i = 0; i < columns; i++) {
                                    let w = explicitColumnWidth(i);
                                    let base = w >= 0 ? w : scanner.columnWidth(i);
                                    used += i === 0 && root.bulk.active ? Math.max(184, base) : base;
                                    if (w < 0) flexible += weight(i);
                                }
                                return natural + Math.max(0, width - used) * weight(column) / Math.max(1, flexible);
                            }
                            return natural;
                        }
                        onWidthChanged: forceLayout()
                        rowHeightProvider: function(row) { return 42; }
                        resizableColumns: false
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                        ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }
                        Keys.onReturnPressed: scanner.openDetails()
                        Keys.onEnterPressed: scanner.openDetails()
                        Keys.onDownPressed: { let row = scanner.moveSelection(1); if (row >= 0) positionViewAtRow(row, TableView.Contain); }
                        Keys.onUpPressed: { let row = scanner.moveSelection(-1); if (row >= 0) positionViewAtRow(row, TableView.Contain); }
                        delegate: Rectangle {
                            id: cell
                            required property int row
                            required property int column
                            required property string display
                            required property string rowIp
                            required property string columnKey
                            required property string categoryOrigin
                            implicitWidth: scanner.columnWidth(column); implicitHeight: 42
                            color: root.state.selectedIp === rowIp || root.bulk.selectedIps.indexOf(rowIp) >= 0 ? Theme.selection : root.hoveredIp === rowIp ? Theme.hover : row % 2 ? Theme.rowAlternate : Theme.surface
                            Rectangle { height: 1; width: parent.width; anchors.bottom: parent.bottom; color: Theme.separator }
                            Rectangle { visible: column === 0 && root.state.selectedIp === rowIp; anchors.left: parent.left; height: parent.height; width: 3; color: Theme.accent }
                            Text { visible: cell.columnKey !== "status"; anchors.fill: parent; anchors.leftMargin: cell.columnKey === "ip" && root.bulk.active ? 42 : 16; anchors.rightMargin: manualBadge.visible ? 62 : 14; text: cell.display; textFormat: Text.PlainText; color: cell.columnKey === "origem" || cell.display === "Nome não obtido" || cell.display === "Identificando…" ? Theme.muted : Theme.ink; font.family: cell.columnKey === "ip" || cell.columnKey === "mac" ? "Consolas" : Theme.font; font.pixelSize: 13; font.weight: cell.columnKey === "nome" ? Font.Medium : Font.Normal; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                            Rectangle {
                                visible: cell.columnKey === "status"
                                readonly property bool confirmed: cell.display === "Resposta confirmada"
                                readonly property bool incomplete: cell.display === "Coleta incompleta"
                                readonly property color tone: confirmed ? Theme.accent : incomplete ? Theme.warning : Theme.muted
                                anchors.left: parent.left; anchors.leftMargin: 14; anchors.verticalCenter: parent.verticalCenter
                                width: Math.min(statusLabel.implicitWidth + 30, Math.max(0, parent.width - 28)); height: 25; radius: 6
                                color: confirmed ? Theme.accentSoft : incomplete ? Theme.warningSoft : Theme.subtle
                                Rectangle { x: 9; anchors.verticalCenter: parent.verticalCenter; width: 5; height: 5; radius: 3; color: parent.tone }
                                Text { id: statusLabel; anchors.fill: parent; anchors.leftMargin: 21; anchors.rightMargin: 9; verticalAlignment: Text.AlignVCenter; text: cell.display; textFormat: Text.PlainText; font.pixelSize: 11; font.weight: Font.Medium; color: parent.tone; elide: Text.ElideRight }
                            }
                            Text { id: manualBadge; objectName: cell.columnKey === "tipo" ? "categoryBadge:" + cell.rowIp : ""; visible: cell.columnKey === "tipo" && cell.categoryOrigin === "Manual"; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; text: "Manual"; color: Theme.accent; font.pixelSize: 10 }
                            HoverHandler { id: cellHover; onHoveredChanged: root.hoveredIp = hovered ? cell.rowIp : "" }
                            ToolTip.visible: cellHover.hovered && cell.display.length > 24
                            ToolTip.text: cell.columnKey === "tipo" ? cell.display + " · " + cell.categoryOrigin : cell.display
                            ToolTip.delay: 800
                            TapHandler {
                                acceptedButtons: Qt.LeftButton | Qt.RightButton
                                onTapped: function(point, button) { if (button === Qt.LeftButton && root.bulk.active && cell.columnKey === "ip" && point.position.x < 40) return; scanner.selectRow(cell.row); table.forceActiveFocus(); if (button === Qt.RightButton) rowMenu.popup(); else if (root.bulk.active) scanner.bulkCategories.toggle(cell.rowIp); }
                                onDoubleTapped: { if (!root.bulk.active) { scanner.selectRow(cell.row); scanner.openDetails(); } }
                            }
                            SelectionCheckBox { objectName: cell.columnKey === "ip" ? "bulkCheck:" + cell.rowIp : ""; visible: cell.columnKey === "ip" && root.bulk.active; anchors.left: parent.left; anchors.leftMargin: 6; anchors.verticalCenter: parent.verticalCenter; checked: root.bulk.selectedIps.indexOf(cell.rowIp) >= 0; enabled: root.bulk.available && root.bulk.eligibleIps.indexOf(cell.rowIp) >= 0; onClicked: scanner.bulkCategories.toggle(cell.rowIp); Accessible.name: "Selecionar " + cell.rowIp }
                        }
                        Text { textFormat: Text.PlainText;
                            id: emptyState
                            parent: table
                            objectName: "inventoryEmptyState"
                            anchors.centerIn: parent; visible: root.state.visibleCount === 0
                            width: Math.min(460, parent.width - 48); wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter
                            text: root.ops.onlyFavorites
                                  ? (!root.state.environmentName.length ? "Escolha um ambiente na barra de coleta para consultar seus favoritos."
                                     : root.ops.favoritesBusy ? "Carregando favoritos…"
                                     : !root.ops.favoriteCount ? "Nenhum favorito neste ambiente. Abra um equipamento e marque a estrela para adicioná-lo."
                                     : "Nenhum favorito corresponde aos filtros.")
                                  : root.state.deviceCount ? "Nenhum resultado para estes filtros." : root.state.scanning ? "Aguardando respostas da rede…" : "Informe uma faixa de IPs para iniciar."
                            font.pixelSize: 15; color: Theme.muted
                        }
                        Rectangle {
                            parent: table; visible: emptyState.visible && table.height >= 230
                            anchors.horizontalCenter: emptyState.horizontalCenter
                            anchors.bottom: emptyState.top; anchors.bottomMargin: emptyHeading.implicitHeight + 20
                            width: 52; height: 52; radius: 16; color: Theme.accentSoft
                            NavIcon { anchors.centerIn: parent; name: "search"; size: 24; color: Theme.accent }
                        }
                        Text {
                            id: emptyHeading; parent: table; visible: emptyState.visible
                            anchors.horizontalCenter: emptyState.horizontalCenter
                            anchors.bottom: emptyState.top; anchors.bottomMargin: 8
                            text: root.state.scanning ? "Coleta em andamento" : root.state.deviceCount || root.ops.onlyFavorites ? "Nenhum resultado para exibir" : "Comece uma nova coleta"
                            font.pixelSize: 16; font.weight: Font.DemiBold; color: Theme.ink
                        }
                    }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
                    RowLayout {
                        Layout.fillWidth: true; Layout.margins: 14
                        Text { textFormat: Text.PlainText; text: root.ops.onlyFavorites ? root.state.visibleCount + " favoritos exibidos" : root.state.visibleCount + " de " + root.state.deviceCount + " dispositivos"; color: Theme.muted; font.pixelSize: 12 }
                        Item { Layout.fillWidth: true }
                        Text { textFormat: Text.PlainText; text: "Duplo clique ou Enter para abrir os detalhes"; color: Theme.disabledInk; font.pixelSize: 12 }
                    }
                }
            }

            DeviceInspector {
                id: deviceInspector
                objectName: "detailPanel"; visible: root.state.detailsOpen
                Layout.preferredWidth: root.width >= 1280 ? 360 : 320
                Layout.fillHeight: true; device: root.state.selected
                onClosed: scanner.closeDetails()
                onMapRequested: { scanner.mapSwitch(scanToolbar.community); switchDialog.open(); }
                onL2Requested: { scanner.collectL2(scanToolbar.community); l2Dialog.open(); }
                onPowerRequested: function(action) { powerDialog.request(action); }
            }
        }
    }
    Rectangle {
        id: footer
        anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
        height: 36; color: Theme.surface
        Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: Theme.border }
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 24; anchors.rightMargin: 24; spacing: 16
            Rectangle { width: 6; height: 6; radius: 3; color: root.state.scanning ? Theme.accent : Theme.muted }
            Text { textFormat: Text.PlainText; text: root.ops.windowsBusy ? (root.ops.powerInFlight ? "Solicitação remota em andamento…" : "Consultando Windows…") : root.state.status; color: Theme.muted; font.pixelSize: 12; Layout.fillWidth: true; Layout.minimumWidth: 60; elide: Text.ElideRight }
            ProgressBar { visible: root.state.total > 0; value: root.state.progress; Layout.preferredWidth: 140; Layout.preferredHeight: 3; background: Rectangle { color: Theme.border; radius: 2 } contentItem: Item { Rectangle { width: parent.width * root.state.progress; height: parent.height; radius: 2; color: Theme.accent } } }
            Text { textFormat: Text.PlainText; visible: root.state.total > 0; text: root.state.completed + "/" + root.state.total; color: Theme.muted; font.pixelSize: 12 }
            AppButton {
                objectName: "scheduleIndicator"; visible: scanner.scheduler.state.phase !== "off"
                text: "Agenda · " + scanner.scheduler.state.label; variant: "quiet"; implicitHeight: 26
                onClicked: root.openSettings(6)
            }
            AppButton { objectName: "scanSummaryButton"; visible: !!root.state.scanSummary && !root.state.scanning; text: "Resumo"; variant: "quiet"; implicitHeight: 26; onClicked: { messageTitle.text = "Resultado da coleta"; messageBody.text = root.state.scanSummary; messageDialog.open(); } }
            AppButton { objectName: "incompleteButton"; visible: root.state.limitedCount > 0; text: root.state.limitedCount + " incompletas"; variant: "quiet"; implicitHeight: 26; onClicked: { messageTitle.text = "Coletas incompletas"; messageBody.text = root.state.limitedTargetsText; messageDialog.open(); } }
            Text { textFormat: Text.PlainText; visible: !root.state.demo; text: root.state.elapsed; color: Theme.muted; font.pixelSize: 12; font.family: "Consolas" }
            AppButton { text: root.state.errorCount + " falhas"; visible: root.state.errorCount > 0; variant: "quiet"; implicitHeight: 26; onClicked: { messageTitle.text = "Erros da varredura"; messageBody.text = root.state.errorsText; messageDialog.open(); } }
        }
    }

    Popup {
        id: columnsPopup
        objectName: "columnsPopup"
        parent: columnsButton
        property point buttonPosition: Qt.point(0, 0)
        readonly property real spaceBelow: Math.max(0, root.height - buttonPosition.y - columnsButton.height - 22)
        readonly property real spaceAbove: Math.max(0, buttonPosition.y - 22)
        readonly property bool opensBelow: spaceBelow >= Math.min(implicitHeight, 240) || spaceBelow >= spaceAbove
        function reposition() { buttonPosition = columnsButton.mapToItem(Overlay.overlay, 0, 0); }
        onAboutToShow: reposition()
        onOpened: columnsScroll.contentItem.contentY = 0
        Connections {
            target: root
            function onWidthChanged() { if (columnsPopup.visible) Qt.callLater(columnsPopup.reposition); }
            function onHeightChanged() { if (columnsPopup.visible) Qt.callLater(columnsPopup.reposition); }
        }
        x: Math.max(16 - buttonPosition.x, Math.min(parent.width - width, root.width - 16 - buttonPosition.x - width))
        y: opensBelow ? parent.height + 6 : -height - 6
        width: Math.min(290, root.width - 32); padding: 12
        implicitHeight: Math.min(600, columnsLayout.implicitHeight + topPadding + bottomPadding)
        height: Math.min(implicitHeight, opensBelow ? spaceBelow : spaceAbove)
        margins: 16
        focus: true; closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
        background: Rectangle { color: Theme.surface; radius: 8; border.color: Theme.border }
        contentItem: ColumnLayout {
            id: columnsLayout
            spacing: 8
            Text { text: "Colunas visíveis"; color: Theme.ink; font.pixelSize: 13; font.weight: Font.DemiBold; Layout.fillWidth: true }
            ScrollView {
                id: columnsScroll; objectName: "columnsScroll"
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.preferredHeight: columnChoices.implicitHeight
                Layout.minimumHeight: 44
                contentWidth: availableWidth; clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                Column {
                    id: columnChoices; width: columnsScroll.availableWidth; spacing: 2
                    Repeater {
                        model: root.state.columnOptions
                        delegate: CheckBox { required property var modelData; objectName: "columnOption:" + modelData.key; width: parent.width; text: modelData.label; checked: modelData.checked; enabled: !modelData.mandatory; font.pixelSize: 13; onToggled: scanner.setColumn(modelData.key, checked) }
                    }
                }
            }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
            AppButton { objectName: "resetColumnsButton"; text: "Usar colunas essenciais"; Layout.fillWidth: true; variant: "quiet"; onClicked: { scanner.resetColumns(); columnsPopup.close(); } }
        }
    }
    Rectangle {
        id: workspace
        anchors.top: appbar.bottom; anchors.bottom: footer.top; anchors.left: parent.left; anchors.right: parent.right
        anchors.margins: 16; color: Theme.surface; radius: 8; border.color: Theme.border
        visible: root.currentPage !== 0
        SettingsPage {
            id: preferencesDialog
            anchors.fill: parent; anchors.margins: 22; visible: root.currentPage === 4
            onOpened: root.currentPage = 4
            onClosed: root.currentPage = 0
            onLeaveRequested: root.navigate(0)
            onScheduleStartRequested: scanner.scheduler.activate(scanToolbar.community)
        }
        HistoryPage {
            id: historyDialog; history: scanner.history; addressesMode: root.currentPage === 2
            anchors.fill: parent; anchors.margins: 20; visible: root.currentPage === 2 || root.currentPage === 3
            onOpened: { if (root.currentPage !== 2 && root.currentPage !== 3) root.currentPage = 3; }
            onAddressesRequested: root.navigate(2)
            onClosed: root.currentPage = 0
        }
        TopologyPage {
            id: topologyPage; objectName: "topologyPage"
            anchors.fill: parent; anchors.margins: 18; visible: root.currentPage === 1
            onExportRequested: exportMenu.popup()
            onInspectRequested: function(ip) {
                root.activatePage(0);
                root.clearFilters();
                scanner.selectDeviceByIp(ip);
            }
        }
    }
    Dialog {
        id: unsavedDialog; objectName: "unsavedSettingsDialog"
        anchors.centerIn: parent; modal: true; width: Math.min(500, root.width - 60)
        padding: 22; closePolicy: Popup.CloseOnEscape
        background: Rectangle { color: Theme.surface; radius: 8; border.color: Theme.border }
        contentItem: ColumnLayout {
            spacing: 16
            Text { textFormat: Text.PlainText; text: "Alterações não salvas"; font.pixelSize: 20; color: Theme.ink; font.weight: Font.DemiBold }
            Text { textFormat: Text.PlainText; text: "Deseja salvar as configurações antes de sair desta página?"; color: Theme.muted; Layout.fillWidth: true; wrapMode: Text.Wrap }
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                AppButton { objectName: "settingsKeepEditing"; text: "Continuar editando"; onClicked: unsavedDialog.close() }
                Item { Layout.fillWidth: true }
                AppButton { objectName: "settingsDiscard"; text: "Descartar"; onClicked: { unsavedDialog.close(); root.activatePage(root.pendingPage); } }
                AppButton { objectName: "settingsSaveAndLeave"; text: "Salvar"; variant: "primary"; onClicked: { let saved = preferencesDialog.saveDraft(); unsavedDialog.close(); if (saved) root.activatePage(root.pendingPage); } }
            }
        }
    }
    BulkCategoryDialog { }
    AppMenu {
        id: qualityMenu
        objectName: "qualityMenu"
        parent: qualityButton; y: qualityButton.height + 6
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
        Instantiator {
            model: ["Todos", "Sem nome", "Sem MAC", "Categoria não identificada"]
            delegate: AppMenuItem { required property string modelData; objectName: "qualityOption:" + modelData; text: modelData; checkable: true; autoExclusive: true; checked: root.qualityFilter === modelData; onTriggered: { root.qualityFilter = modelData; scanner.quality(modelData); } }
            onObjectAdded: function(index, object) { qualityMenu.insertItem(index, object); }
            onObjectRemoved: function(index, object) { qualityMenu.removeItem(object); }
        }
    }
    AppMenu {
        id: inventoryTools
        AppMenuItem { objectName: "bulkSelectionMenu"; text: "Selecionar para definir categoria…"; enabled: root.bulk.available; onTriggered: scanner.bulkCategories.setActive(true) }
        AppMenuItem { objectName: "queryInventoryUsers"; text: "Consultar usuários dos resultados filtrados"; enabled: !root.state.demo && !root.state.scanning && !root.ops.windowsBusy; onTriggered: scanner.operations.queryInventoryUsers() }
        AppMenuItem { text: "Interromper consulta de usuários"; visible: root.ops.windowsBusy && !root.ops.powerInFlight; height: visible ? implicitHeight : 0; onTriggered: scanner.operations.cancelWindows() }
        AppMenuSeparator {}
        AppMenuItem { text: "Resumo da coleta"; enabled: !!root.state.scanSummary; onTriggered: { messageTitle.text = "Resultado da coleta"; messageBody.text = root.state.scanSummary; messageDialog.open(); } }
    }
    AppMenu {
        id: rowMenu
        objectName: "inventoryContextMenu"
        property string targetIp: ""
        readonly property bool targetMatches: targetIp.length > 0 && targetIp === root.state.selectedIp
        readonly property bool canLaunch: targetMatches && !root.state.demo
        readonly property bool canAdmin: canLaunch && !root.state.scanning && root.state.viewMode !== "history" && (!!acts.smb || !!acts.rdp)
        onAboutToShow: targetIp = root.state.selectedIp
        readonly property var acts: (root.state.selected && root.state.selected.actions) ? root.state.selected.actions : ({copyIp: true, ping: true})
        function requestPower(action) {
            if (!canAdmin || root.ops.windowsBusy) return;
            scanner.operations.openWindows();
            powerDialog.request(action);
        }
        AppMenuItem { objectName: "contextDetails"; text: "Detalhes"; enabled: rowMenu.targetMatches; onTriggered: scanner.openDetails() }
        AppMenuItem { objectName: "contextExplore"; text: "Explorar pastas compartilhadas"; enabled: rowMenu.canLaunch && !!rowMenu.acts.smb; onTriggered: scanner.action("smb") }
        AppMenu {
            objectName: "contextTools"; title: "Ferramentas"
            AppMenuItem { objectName: "contextPing"; text: "Ping contínuo"; enabled: rowMenu.canLaunch; onTriggered: scanner.action("ping") }
            AppMenuItem { objectName: "contextTracert"; text: "Tracert"; enabled: rowMenu.canLaunch; onTriggered: scanner.action("tracert") }
            AppMenuSeparator {}
            AppMenuItem { objectName: "contextTelnet"; text: "Telnet"; enabled: rowMenu.canLaunch && !!rowMenu.acts.telnet; onTriggered: scanner.action("telnet") }
            AppMenuItem { objectName: "contextSsh"; text: "SSH"; enabled: rowMenu.canLaunch && !!rowMenu.acts.ssh; onTriggered: scanner.action("ssh") }
            AppMenuItem { objectName: "contextHttp"; text: "HTTP"; enabled: rowMenu.canLaunch && !!rowMenu.acts.http; onTriggered: scanner.action("http") }
            AppMenuItem { objectName: "contextHttps"; text: "HTTPS"; enabled: rowMenu.canLaunch && !!rowMenu.acts.https; onTriggered: scanner.action("https") }
            AppMenuItem { objectName: "contextFtp"; text: "FTP"; enabled: rowMenu.canLaunch && !!rowMenu.acts.ftp; onTriggered: scanner.action("ftp") }
            AppMenuItem { objectName: "contextRdp"; text: "RDP"; enabled: rowMenu.canLaunch && !!rowMenu.acts.rdp; onTriggered: scanner.action("rdp") }
            AppMenuItem { objectName: "contextRadmin"; text: "Radmin"; enabled: rowMenu.canLaunch && !!rowMenu.acts.radmin; onTriggered: scanner.action("radmin") }
            AppMenuSeparator {}
            AppMenuItem { objectName: "contextWol"; text: root.state.wolBusy ? "Wake-on-LAN · enviando…" : "Wake-on-LAN"; enabled: rowMenu.canLaunch && !!rowMenu.acts.wol && !root.state.wolBusy; onTriggered: scanner.action("wol") }
        }
        AppMenu {
            objectName: "contextCopy"; title: "Copiar"
            AppMenuItem { objectName: "contextCopyIp"; text: "Endereço IP"; enabled: rowMenu.targetMatches; onTriggered: scanner.copy("ip") }
            AppMenuItem { objectName: "contextCopyMac"; text: "Endereço MAC"; enabled: rowMenu.targetMatches && !!rowMenu.acts.copyMac; onTriggered: scanner.copy("mac") }
            AppMenuItem { objectName: "contextCopyName"; text: "Nome"; enabled: rowMenu.targetMatches && !!root.state.selected.nome && root.state.selected.displayName !== "Nome não obtido" && root.state.selected.displayName !== "Identificando…"; onTriggered: scanner.copy("nome") }
        }
        AppMenu {
            title: "Salvar inventário"
            AppMenuItem { text: "CSV · todos os IPs"; enabled: root.state.canExportCsv && !root.state.scanning; onTriggered: scanner.export("csv") }
            AppMenuItem { text: "JSON"; enabled: !root.state.scanning; onTriggered: scanner.export("json") }
            AppMenuItem { text: "Draw.io"; enabled: !root.state.scanning; onTriggered: scanner.export("drawio") }
            AppMenuItem { text: "Graphviz"; enabled: !root.state.scanning; onTriggered: scanner.export("dot") }
        }
        AppMenuSeparator {}
        AppMenuItem { objectName: "favoriteMenuItem"; text: root.ops.favoriteIps.indexOf(root.state.selectedIp) >= 0 ? "Remover dos favoritos" : "Adicionar aos favoritos"; enabled: rowMenu.targetMatches && !root.ops.favoritesBusy && !root.state.demo; onTriggered: scanner.operations.toggleFavorite() }
        AppMenuItem { objectName: "contextRename"; text: "Renomear / classificar…"; enabled: rowMenu.targetMatches && !root.state.demo && !root.state.scanning && root.state.viewMode !== "history" && !scanner.recognition.state.busy; onTriggered: { scanner.openDetails(); scanner.recognition.openEditor(); } }
        AppMenuSeparator {}
        AppMenu {
            objectName: "contextAdvanced"; title: "Avançado"
            AppMenuItem { objectName: "contextWindows"; text: "Usuários e compartilhamentos…"; enabled: rowMenu.canAdmin; onTriggered: { scanner.openDetails(); deviceInspector.currentTab = 3; } }
            AppMenuItem { objectName: "contextSwitchPorts"; text: "Mapear portas do switch"; enabled: rowMenu.canLaunch && !!rowMenu.acts.switchTools && !root.state.scanning && !root.state.l2Busy && !root.state.switchBusy; onTriggered: { scanner.mapSwitch(scanToolbar.community); switchDialog.open(); } }
            AppMenuItem { objectName: "contextL2"; text: "Vizinhos LLDP/CDP e VLANs"; enabled: rowMenu.canLaunch && !!rowMenu.acts.switchTools && !root.state.scanning && !root.state.switchBusy && !root.state.l2Busy; onTriggered: { scanner.collectL2(scanToolbar.community); l2Dialog.open(); } }
            AppMenuSeparator {}
            AppMenuItem { objectName: "contextShutdown"; text: "Desligar…"; enabled: rowMenu.canAdmin && !root.ops.windowsBusy; onTriggered: rowMenu.requestPower("shutdown") }
            AppMenuItem { objectName: "contextReboot"; text: "Reiniciar…"; enabled: rowMenu.canAdmin && !root.ops.windowsBusy; onTriggered: rowMenu.requestPower("reboot") }
        }
    }

    Dialog {
        id: messageDialog
        objectName: "messageDialog"
        anchors.centerIn: parent
        width: Math.min(600, root.width - 80); height: Math.min(400, root.height - 80)
        modal: true; standardButtons: Dialog.Ok
        background: Rectangle { color: Theme.surface; radius: 10; border.color: Theme.border }
        ColumnLayout {
            anchors.fill: parent; spacing: 16
            Text { textFormat: Text.PlainText; id: messageTitle; font.pixelSize: 20; font.weight: Font.DemiBold; color: Theme.ink }
            ScrollView { Layout.fillWidth: true; Layout.fillHeight: true; contentWidth: availableWidth; TextArea { id: messageBody; objectName: "messageBody"; readOnly: true; wrapMode: TextEdit.Wrap; color: Theme.muted; font.pixelSize: 14; background: null; textFormat: TextEdit.PlainText } }
        }
    }
    RemotePowerDialog { id: powerDialog }
    Connections { target: scanner; function onNotice(title, message) { messageTitle.text = title; messageBody.text = message; messageDialog.open(); } }
    Connections { target: inventoryModel; function onModelAboutToBeReset() { root.savedScroll = table.contentY; } function onModelReset() { Qt.callLater(function() { table.contentY = Math.min(root.savedScroll, Math.max(0, table.contentHeight - table.height)); }); } }

    L2Dialog { id: l2Dialog; state: root.state; onCollectRequested: scanner.collectL2(scanToolbar.community); onCancelRequested: scanner.cancelL2() }

    Dialog {
        id: switchDialog
        objectName: "switchDialog"
        onClosed: scanner.cancelSwitch()
        anchors.centerIn: parent
        width: Math.min(1100, root.width - 60); height: Math.min(680, root.height - 60)
        modal: true; padding: 20
        background: Rectangle { radius: 10; color: Theme.surface; border.color: Theme.border }
        ColumnLayout {
            anchors.fill: parent; spacing: 12
            RowLayout {
                Layout.fillWidth: true
                ColumnLayout { spacing: 4; Text { textFormat: Text.PlainText; text: "Portas e endereços aprendidos"; font.pixelSize: 21; font.weight: Font.DemiBold; color: Theme.ink } Text { textFormat: Text.PlainText; text: root.state.switchTitle + "  ·  " + root.state.switchIp; color: Theme.muted; font.pixelSize: 13 } }
                Item { Layout.fillWidth: true }
                AppButton { text: "Interromper"; visible: root.state.switchCancellable; onClicked: scanner.cancelSwitch() }
                AppButton { text: "Fechar"; onClicked: switchDialog.close() }
            }
            RowLayout {
                AppButton { text: "SNMP"; variant: root.switchMethod === "snmp" ? "primary" : "normal"; onClicked: root.switchMethod = "snmp" }
                AppButton { text: "Colar tabela MAC"; variant: root.switchMethod === "text" ? "primary" : "normal"; onClicked: root.switchMethod = "text" }
                AppButton { text: "Telnet"; variant: root.switchMethod === "telnet" ? "primary" : "normal"; onClicked: root.switchMethod = "telnet" }
                Item { Layout.fillWidth: true }
                AppButton { text: "Consultar SNMP"; enabled: !root.state.switchBusy; onClicked: scanner.mapSwitch(scanToolbar.community) }
            }
            RowLayout {
                visible: root.switchMethod === "text"; Layout.fillWidth: true
                ScrollView { Layout.fillWidth: true; Layout.preferredHeight: 100; TextArea { id: macInput; placeholderText: "Cole a saída da tabela MAC do switch"; font.family: "Consolas"; font.pixelSize: 12; wrapMode: TextEdit.Wrap } }
                AppButton { text: "Importar"; enabled: !root.state.switchBusy; onClicked: scanner.importMacTable(macInput.text) }
            }
            RowLayout {
                visible: root.switchMethod === "telnet"; Layout.fillWidth: true
                AppField { id: telnetUser; text: "admin"; placeholderText: "Usuário"; Layout.preferredWidth: 140 }
                AppField { id: telnetPassword; echoMode: TextInput.Password; placeholderText: "Senha"; Layout.preferredWidth: 150 }
                AppField { id: telnetPort; text: "23"; Layout.preferredWidth: 60; validator: IntValidator { bottom: 1; top: 65535 } }
                AppButton { text: "Coletar"; enabled: !root.state.switchBusy; onClicked: { scanner.collectTelnet(telnetUser.text, telnetPassword.text, Number(telnetPort.text)); telnetPassword.clear(); } }
                Text { textFormat: Text.PlainText; text: "Telnet transmite credenciais sem criptografia."; color: Theme.muted; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.Wrap }
            }
            Text { textFormat: Text.PlainText; text: root.state.switchStatus; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
            Rectangle {
                Layout.fillWidth: true; height: 36; color: Theme.subtle
                RowLayout { anchors.fill: parent; anchors.margins: 10; Text { color: Theme.ink; textFormat: Text.PlainText; text: "Interface"; Layout.preferredWidth: 130; font.pixelSize: 12 } Text { color: Theme.ink; textFormat: Text.PlainText; text: "Estado"; Layout.preferredWidth: 105; font.pixelSize: 12 } Text { color: Theme.ink; textFormat: Text.PlainText; text: "MAC"; Layout.preferredWidth: 165; font.pixelSize: 12 } Text { color: Theme.ink; textFormat: Text.PlainText; text: "Equipamento / IP"; Layout.fillWidth: true; font.pixelSize: 12 } }
            }
            ListView {
                Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                model: root.state.switchRows
                ScrollBar.vertical: ScrollBar {}
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    width: ListView.view.width; height: 44; color: index % 2 ? Theme.subtle : Theme.surface
                    RowLayout { anchors.fill: parent; anchors.margins: 10; Text { color: Theme.ink; textFormat: Text.PlainText; text: modelData.port; Layout.preferredWidth: 130; elide: Text.ElideRight; font.pixelSize: 13 } Text { color: Theme.ink; textFormat: Text.PlainText; text: modelData.status; Layout.preferredWidth: 105; elide: Text.ElideRight; font.pixelSize: 12 } Text { color: Theme.ink; textFormat: Text.PlainText; text: modelData.mac; Layout.preferredWidth: 165; font.family: "Consolas"; font.pixelSize: 12 } Text { color: Theme.ink; textFormat: Text.PlainText; text: modelData.host + " · " + modelData.ip; Layout.fillWidth: true; elide: Text.ElideRight; font.pixelSize: 13 } }
                }
            }
        }
    }
}

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../resources/templates/topology-layout.js" as Geometry

Item {
    id: page
    signal inspectRequested(string ip)
    property var graph: ({nodes: [], edges: [], groupings: {category: [], switch: []}})
    property var geometry: ({cards: [], width: 960, height: 300})
    property var treeLinks: []
    property var expanded: ({})
    property var selected: ({})
    property var hoveredCard: ({})
    property real hoverX: 0
    property real hoverY: 0
    property var customPositions: ({})
    property string healthFilter: "all"
    property bool showHierarchyLines: true
    property bool showMinimap: true
    property real zoom: 1
    property real panX: 0
    property real panY: 0
    property int revision: -1
    readonly property int cardCount: geometry.cards.length

    readonly property int totalNodes: (graph.nodes || []).length
    readonly property int healthyCount: (graph.nodes || []).filter(function(n) { return nodeHealth(n) === "healthy"; }).length
    readonly property int warningCount: (graph.nodes || []).filter(function(n) { return nodeHealth(n) !== "healthy"; }).length
    readonly property int infraCount: (graph.nodes || []).filter(function(n) { return n.category === "infrastructure" || n.is_gateway; }).length
    readonly property int l2EdgeCount: (graph.edges || []).length

    function nodeHealth(node) {
        if (!node) return "healthy";
        if (node.state === "partial") return "warning";
        let ms = node.latencia_ms;
        if (typeof ms === "number" && !isNaN(ms)) {
            if (ms >= 80) return "critical";
            if (ms >= 20) return "warning";
        }
        return "healthy";
    }

    function healthColor(stateStr) {
        if (stateStr === "critical") return Theme.danger;
        if (stateStr === "warning") return Theme.warning;
        return Theme.dark ? "#3fb950" : "#2da44e";
    }

    function refresh(fit) {
        graph = scanner.topologySnapshot();
        revision = scanner.state.inventoryRevision;
        if (selected.id) selected = (graph.nodes || []).find(function(node) { return node.id === selected.id; }) || ({});
        arrange(fit);
    }

    function matchesFilter(node, query, l2Connected) {
        if (query) {
            let text = (node.ip + " " + node.nome + " " + node.tipo + " " + (node.fabricante || "") + " " + (node.mac || "")).toLowerCase();
            if (text.indexOf(query) < 0) return false;
        }
        if (healthFilter === "healthy") return nodeHealth(node) === "healthy";
        if (healthFilter === "warning") return nodeHealth(node) !== "healthy";
        if (healthFilter === "infra") return node.category === "infrastructure" || node.is_gateway;
        if (healthFilter === "l2") return !!l2Connected[node.id];
        return true;
    }

    function arrange(fit) {
        let cards = [], links = [], query = search.text.trim().toLowerCase(), nodes = graph.nodes || [];
        let l2Connected = {};
        (graph.edges || []).forEach(function(e) { l2Connected[e.from] = true; l2Connected[e.to] = true; });

        function makeCard(node, depth, parentId) {
            let vendor = (node.fabricante && node.fabricante !== "Não disponível") ? node.fabricante : (node.mac || "");
            return {
                id: node.id,
                ip: node.ip,
                title: node.nome,
                subtitle: node.ip + " · " + node.tipo,
                meta: vendor,
                badge: node.is_gateway ? "GW" : (node.latencia && node.latencia !== "Não disponível" ? node.latencia : ""),
                depth: depth,
                parentId: parentId || "",
                group: false,
                color: node.color,
                state: node.state,
                health: nodeHealth(node),
                icon: node.icon || "device",
                isGateway: !!node.is_gateway
            };
        }

        let mode = grouping.currentIndex;
        let byId = {}, anchors = {}, gatewayIds = [], infraIds = [];
        nodes.forEach(function(node) {
            byId[node.id] = node;
            if (node.is_gateway) gatewayIds.push(node.id);
        });
        let primaryRoot = gatewayIds.length ? gatewayIds[0] : "";

        if (mode === 3) {
            nodes.filter(function(n) { return matchesFilter(n, query, l2Connected); }).forEach(function(node) {
                let d = node.is_gateway ? 0 : (node.category === "infrastructure" ? 1 : 2);
                let p = node.is_gateway ? "" : (primaryRoot && node.id !== primaryRoot ? primaryRoot : "");
                cards.push(makeCard(node, d, p));
                if (p) links.push({from: p, to: node.id, kind: "hierarchy"});
            });
        } else {
            nodes.forEach(function(node) {
                if (node.is_gateway || node.category === "infrastructure" || node.neighbor_observer) {
                    if (!matchesFilter(node, query, l2Connected) && healthFilter !== "all" && !node.is_gateway) return;
                    anchors[node.id] = true;
                    let d = node.is_gateway ? 0 : 1;
                    let p = (!node.is_gateway && primaryRoot) ? primaryRoot : "";
                    cards.push(makeCard(node, d, p));
                    if (!node.is_gateway) infraIds.push(node.id);
                    if (p) links.push({from: p, to: node.id, kind: "hierarchy"});
                }
            });
            let groupKind = mode === 1 ? "switch" : "category";
            let groups = graph.groupings[groupKind] || [];
            groups.forEach(function(group) {
                let ids = group.member_ids.filter(function(ip) {
                    return byId[ip] && !anchors[ip] && matchesFilter(byId[ip], query, l2Connected);
                });
                if (!ids.length) return;
                let open = !!expanded[group.id] || !!query || healthFilter !== "all";
                let observerParent = (group.observer_ip && anchors[group.observer_ip]) ? group.observer_ip : (primaryRoot || (infraIds.length ? infraIds[0] : ""));
                cards.push({
                    id: group.id,
                    title: group.title,
                    subtitle: ids.length + (ids.length === 1 ? " equipamento · " : " equipamentos · ") + (open ? "Recolher −" : "Expandir +"),
                    meta: group.subtitle || "Agrupamento lógico",
                    badge: String(ids.length),
                    depth: 2,
                    parentId: observerParent,
                    group: true,
                    color: group.color,
                    health: "healthy",
                    icon: group.icon || "network",
                    open: open
                });
                if (observerParent) {
                    links.push({from: observerParent, to: group.id, kind: "hierarchy"});
                }
                if (open) {
                    ids.forEach(function(ip) {
                        cards.push(makeCard(byId[ip], 3, group.id));
                        links.push({from: group.id, to: ip, kind: "hierarchy"});
                    });
                }
            });
        }

        let availW = Math.max(760, viewport.width - 24);
        let availH = Math.max(520, viewport.height - 24);
        let computed = mode === 2
            ? Geometry.layoutTopologyRadial(cards, availW, availH)
            : Geometry.layoutTopologyTree(cards, availW, {maxColumns: 6});

        computed.cards.forEach(function(c) {
            let custom = customPositions[c.id];
            if (custom) {
                c.x = custom.x;
                c.y = custom.y;
            }
        });

        geometry = computed;
        treeLinks = links;
        if (fit) fitAll();
        else viewport.requestPaint();
    }

    function fitAll() {
        if (viewport.width <= 0 || viewport.height <= 0) return;
        zoom = Math.max(0.05, Math.min(1.3, Math.min((viewport.width - 48) / Math.max(1, geometry.width), (viewport.height - 48) / Math.max(1, geometry.height))));
        panX = (viewport.width - geometry.width * zoom) / 2;
        panY = (viewport.height - geometry.height * zoom) / 2;
        viewport.requestPaint();
    }

    function focusCard(cardId) {
        if (viewport.width <= 0 || viewport.height <= 0) return;
        let card = geometry.cards.find(function(item) { return item.id === cardId; });
        if (!card) { viewport.requestPaint(); return; }
        zoom = Math.max(0.9, Math.min(1.45, zoom < 0.8 ? 1.12 : zoom));
        panX = viewport.width / 2 - (card.x + card.width / 2) * zoom;
        panY = viewport.height * (card.group ? 0.28 : 0.45) - (card.y + card.height / 2) * zoom;
        viewport.requestPaint();
    }

    function zoomAt(factor, x, y) {
        let next = Math.max(0.05, Math.min(3.2, zoom * factor)), ratio = next / zoom;
        panX = x - (x - panX) * ratio; panY = y - (y - panY) * ratio;
        zoom = next; viewport.requestPaint();
    }

    function cardAtScreen(x, y) {
        let wx = (x - panX) / zoom, wy = (y - panY) / zoom;
        for (let i = geometry.cards.length - 1; i >= 0; --i) {
            let card = geometry.cards[i];
            if (wx >= card.x && wx <= card.x + card.width && wy >= card.y && wy <= card.y + card.height) {
                return card;
            }
        }
        return null;
    }

    function pick(x, y) {
        let card = cardAtScreen(x, y);
        if (card) {
            if (card.group) {
                let willOpen = !card.open;
                expanded = willOpen ? ({[card.id]: true}) : ({});
                selected = ({});
                arrange(false);
                if (willOpen) focusCard(card.id);
                else fitAll();
            } else {
                selected = (graph.nodes || []).find(function(node) { return node.id === card.id; }) || ({});
                focusCard(card.id);
            }
            return;
        }
        selected = ({}); viewport.requestPaint();
    }

    function detailsText() {
        let labels = {nome:"Nome", ip:"IP", mac:"MAC", tipo:"Categoria", fabricante:"Fabricante",
                      latencia:"Latência", origem:"Origem do nome", confianca:"Confiança",
                      evidencia_categoria:"Evidência da categoria", status:"Estado", visto_em:"Observado em"};
        return String(selected.detail || "").split("\n").map(function(line) {
            let separator = line.indexOf(":");
            let key = separator > 0 ? line.slice(0, separator) : "";
            return labels[key] ? labels[key] + line.slice(separator) : line;
        }).join("\n");
    }

    Timer { id: refreshTimer; interval: 300; onTriggered: { if (page.visible && page.revision !== scanner.state.inventoryRevision) page.refresh(false); } }
    Connections { target: scanner; function onStateChanged() { if (page.visible && !refreshTimer.running && page.revision !== scanner.state.inventoryRevision) refreshTimer.start(); } }
    Connections { target: Theme; function onDarkChanged() { viewport.requestPaint(); } }

    ColumnLayout {
        anchors.fill: parent; spacing: 10

        RowLayout {
            Layout.fillWidth: true; spacing: 10
            Text { textFormat: Text.PlainText; text: "Topologia NOC"; color: Theme.ink; font.pixelSize: 22; font.weight: Font.DemiBold }

            RowLayout {
                spacing: 6
                Repeater {
                    model: [
                        {key: "all", label: "Todos (" + page.totalNodes + ")", dot: Theme.accent},
                        {key: "healthy", label: "Saudáveis (" + page.healthyCount + ")", dot: Theme.dark ? "#3fb950" : "#2da44e"},
                        {key: "warning", label: "Atenção (" + page.warningCount + ")", dot: Theme.warning},
                        {key: "infra", label: "Infraestrutura (" + page.infraCount + ")", dot: "#356a78"},
                        {key: "l2", label: "Links L2 (" + page.l2EdgeCount + ")", dot: "#4c8aab"}
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        height: 28
                        implicitWidth: kpiRow.implicitWidth + 18
                        radius: 14
                        color: page.healthFilter === modelData.key ? Theme.selection : Theme.surface
                        border.color: page.healthFilter === modelData.key ? Theme.accent : Theme.border
                        border.width: page.healthFilter === modelData.key ? 1.5 : 1
                        RowLayout {
                            id: kpiRow
                            anchors.centerIn: parent; spacing: 6
                            Rectangle { width: 8; height: 8; radius: 4; color: modelData.dot }
                            Text {
                                textFormat: Text.PlainText
                                text: modelData.label
                                color: Theme.ink
                                font.pixelSize: 11
                                font.weight: page.healthFilter === modelData.key ? Font.DemiBold : Font.Normal
                            }
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                page.healthFilter = (page.healthFilter === modelData.key && modelData.key !== "all") ? "all" : modelData.key;
                                page.arrange(true);
                            }
                        }
                    }
                }
            }

            Item { Layout.fillWidth: true }
            AppButton { objectName: "topologyExternal"; text: "Abrir mapa detalhado"; enabled: page.totalNodes > 0; onClicked: scanner.openMap() }
        }

        RowLayout {
            Layout.fillWidth: true; spacing: 8
            AppCombo {
                id: grouping
                objectName: "topologyGrouping"
                model: ["Por categoria", "Por switch", "Radial (NOC)", "Malha"]
                Layout.preferredWidth: 165
                onActivated: { page.customPositions = ({}); page.arrange(true); }
            }
            AppField {
                id: search
                objectName: "topologySearch"
                placeholderText: "Buscar IP, nome, fabricante, MAC ou categoria"
                Layout.fillWidth: true
                onTextEdited: page.arrange(true)
            }
            AppButton {
                objectName: "topologyToggleLines"
                text: page.showHierarchyLines ? "Linhas: ON" : "Linhas: L2"
                hint: "Alternar linhas hierárquicas"
                onClicked: { page.showHierarchyLines = !page.showHierarchyLines; viewport.requestPaint(); }
            }
            AppButton {
                objectName: "topologyResetLayout"
                text: "Reorganizar"
                hint: "Restaurar posições automáticas"
                onClicked: { page.customPositions = ({}); page.selected = ({}); page.arrange(true); }
            }
            AppButton { objectName: "topologyRefresh"; text: "Atualizar"; onClicked: page.refresh(false) }
            AppButton { objectName: "topologyZoomOut"; text: "−"; implicitWidth: 38; hint: "Reduzir"; onClicked: page.zoomAt(0.8, viewport.width / 2, viewport.height / 2) }
            AppButton { objectName: "topologyZoomIn"; text: "+"; implicitWidth: 38; hint: "Ampliar"; onClicked: page.zoomAt(1.25, viewport.width / 2, viewport.height / 2) }
            AppButton { objectName: "topologyFit"; text: "Enquadrar"; onClicked: page.fitAll() }
        }

        Text {
            textFormat: Text.PlainText
            text: "Clique em um grupo/switch para focar · Arraste qualquer cartão para reposicionar (estilo Zabbix) · Clique no fundo para limpar o foco"
            color: Theme.muted; font.pixelSize: 11
        }

        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 14
            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.minimumWidth: 320
                color: Theme.background; radius: 8; border.color: Theme.border; clip: true

                Canvas {
                    id: viewport; objectName: "topologyCanvas"
                    anchors.fill: parent; activeFocusOnTab: true
                    onWidthChanged: { if (page.visible) Qt.callLater(function() { page.arrange(true); }); }
                    onHeightChanged: { if (page.visible) Qt.callLater(page.fitAll); }
                    Accessible.role: Accessible.Graphic
                    Accessible.name: "Mapa de topologia NOC interativo. Use os controles para ampliar, arrastar nós ou enquadrar."

                    function rounded(ctx, x, y, w, h, r) {
                        let rad = r || 7;
                        ctx.beginPath(); ctx.moveTo(x + rad, y); ctx.lineTo(x + w - rad, y); ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
                        ctx.lineTo(x + w, y + h - rad); ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
                        ctx.lineTo(x + rad, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
                        ctx.lineTo(x, y + rad); ctx.quadraticCurveTo(x, y, x + rad, y); ctx.closePath();
                    }

                    function shorten(ctx, value, maxWidth) {
                        let text = String(value || "");
                        if (maxWidth <= 10) return "";
                        while (text.length > 1 && ctx.measureText(text).width > maxWidth) text = text.slice(0, -2) + "…";
                        return text;
                    }

                    function drawNodeIcon(ctx, kind, cx, cy, color) {
                        ctx.save();
                        ctx.strokeStyle = color;
                        ctx.fillStyle = color;
                        ctx.lineWidth = 1.6;
                        ctx.beginPath();
                        if (kind === "router") {
                            ctx.arc(cx, cy, 8, 0, Math.PI * 2);
                            ctx.moveTo(cx - 8, cy); ctx.lineTo(cx + 8, cy);
                            ctx.moveTo(cx, cy - 8); ctx.lineTo(cx, cy + 8);
                        } else if (kind === "network") {
                            ctx.rect(cx - 8, cy - 5, 16, 10);
                            ctx.moveTo(cx - 5, cy); ctx.lineTo(cx - 3, cy);
                            ctx.moveTo(cx - 1, cy); ctx.lineTo(cx + 1, cy);
                            ctx.moveTo(cx + 3, cy); ctx.lineTo(cx + 5, cy);
                        } else if (kind === "wifi") {
                            ctx.arc(cx, cy + 4, 3, Math.PI * 1.2, Math.PI * 1.8);
                            ctx.moveTo(cx - 6, cy - 1);
                            ctx.arc(cx, cy + 4, 7, Math.PI * 1.2, Math.PI * 1.8);
                            ctx.moveTo(cx, cy + 5); ctx.arc(cx, cy + 5, 1, 0, Math.PI * 2);
                        } else if (kind === "server") {
                            ctx.rect(cx - 7, cy - 7, 14, 6);
                            ctx.rect(cx - 7, cy + 1, 14, 6);
                        } else if (kind === "printer") {
                            ctx.rect(cx - 7, cy - 3, 14, 8);
                            ctx.rect(cx - 4, cy - 7, 8, 4);
                        } else if (kind === "camera") {
                            ctx.rect(cx - 8, cy - 5, 11, 10);
                            ctx.moveTo(cx + 3, cy - 2); ctx.lineTo(cx + 8, cy - 5);
                            ctx.lineTo(cx + 8, cy + 5); ctx.lineTo(cx + 3, cy + 2);
                        } else if (kind === "phone") {
                            ctx.rect(cx - 5, cy - 8, 10, 16);
                        } else {
                            ctx.rect(cx - 8, cy - 6, 16, 10);
                            ctx.moveTo(cx - 4, cy + 7); ctx.lineTo(cx + 4, cy + 7);
                            ctx.moveTo(cx, cy + 4); ctx.lineTo(cx, cy + 7);
                        }
                        ctx.stroke();
                        ctx.restore();
                    }

                    onPaint: {
                        let ctx = getContext("2d"); ctx.reset(); ctx.clearRect(0, 0, width, height);

                        // Subtle NOC dot grid background
                        ctx.save();
                        let gridStep = Math.max(22, 32 * page.zoom);
                        let startX = ((page.panX % gridStep) + gridStep) % gridStep;
                        let startY = ((page.panY % gridStep) + gridStep) % gridStep;
                        ctx.fillStyle = Theme.dark ? "#252d38" : "#dde3ea";
                        for (let gx = startX; gx < width; gx += gridStep) {
                            for (let gy = startY; gy < height; gy += gridStep) {
                                ctx.fillRect(gx, gy, 1.5, 1.5);
                            }
                        }
                        ctx.restore();

                        ctx.save();
                        ctx.translate(page.panX, page.panY);
                        ctx.scale(page.zoom, page.zoom);

                        let cards = page.geometry.cards, byId = {}, related = {};
                        let hasFocus = !!page.selected.id;
                        if (hasFocus) related[page.selected.id] = true;
                        cards.forEach(function(card) { byId[card.id] = card; });

                        // 1. Logical hierarchy connections (Gateway -> Infra/Groups -> Children)
                        if (page.showHierarchyLines) {
                            page.treeLinks.forEach(function(link) {
                                let a = byId[link.from], b = byId[link.to];
                                if (!a || !b) return;
                                let isRel = hasFocus && (link.from === page.selected.id || link.to === page.selected.id);
                                if (isRel) { related[link.from] = true; related[link.to] = true; }
                                ctx.globalAlpha = !hasFocus ? 0.55 : (isRel ? 0.9 : 0.12);
                                ctx.strokeStyle = isRel ? Theme.accent : (Theme.dark ? "#465465" : "#b8c4ce");
                                ctx.lineWidth = isRel ? 2.0 : 1.2;
                                if (typeof ctx.setLineDash === "function") ctx.setLineDash([]);
                                let ax = a.x + a.width / 2, ay = a.y + a.height;
                                let bx = b.x + b.width / 2, by = b.y;
                                if (grouping.currentIndex === 2) {
                                    ax = a.x + a.width / 2; ay = a.y + a.height / 2;
                                    bx = b.x + b.width / 2; by = b.y + b.height / 2;
                                    ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke();
                                } else {
                                    let midY = (ay + by) / 2;
                                    ctx.beginPath();
                                    ctx.moveTo(ax, ay);
                                    ctx.bezierCurveTo(ax, midY, bx, midY, bx, by);
                                    ctx.stroke();
                                }
                            });
                        }

                        // 2. Observed L2 edges (LLDP/CDP & FDB) with Port Badges
                        (page.graph.edges || []).forEach(function(edge) {
                            let isRel = hasFocus && (edge.from === page.selected.id || edge.to === page.selected.id);
                            if (isRel) {
                                related[edge.from] = true;
                                related[edge.to] = true;
                            }
                            let a = byId[edge.from], b = byId[edge.to];
                            if (!a || !b || a.group || b.group) return;
                            ctx.globalAlpha = !hasFocus || isRel ? 1.0 : 0.15;
                            let isNeighbor = edge.kind === "reported_neighbor";
                            ctx.strokeStyle = isNeighbor ? "#3b82f6" : Theme.accent;
                            ctx.lineWidth = isRel ? 2.5 : 1.8;
                            if (typeof ctx.setLineDash === "function") ctx.setLineDash(isNeighbor ? [] : [7, 4]);
                            let ax = a.x + a.width / 2, ay = a.y + a.height, bx = b.x + b.width / 2, by = b.y;
                            ctx.beginPath(); ctx.moveTo(ax, ay); ctx.bezierCurveTo(ax, ay + 36, bx, by - 36, bx, by); ctx.stroke();

                            // Port label pill on cable
                            if (page.zoom >= 0.55 && edge.port && edge.port !== "Porta não registrada") {
                                if (typeof ctx.setLineDash === "function") ctx.setLineDash([]);
                                let mx = (ax + bx) / 2, my = (ay + by) / 2;
                                ctx.font = "600 9px Segoe UI";
                                let portLabel = shorten(ctx, edge.port, 72);
                                let pw = ctx.measureText(portLabel).width + 10;
                                rounded(ctx, mx - pw / 2, my - 8, pw, 16, 4);
                                ctx.fillStyle = Theme.surface; ctx.fill();
                                ctx.strokeStyle = isNeighbor ? "#3b82f6" : Theme.accent;
                                ctx.lineWidth = 1; ctx.stroke();
                                ctx.fillStyle = Theme.ink;
                                ctx.fillText(portLabel, mx - pw / 2 + 5, my + 3);
                            }
                        });
                        if (typeof ctx.setLineDash === "function") ctx.setLineDash([]);

                        // 3. NOC Node & Group Cards
                        for (let i = 0; i < cards.length; ++i) {
                            let card = cards[i];
                            if ((card.x + card.width) * page.zoom + page.panX < 0 || card.x * page.zoom + page.panX > width ||
                                (card.y + card.height) * page.zoom + page.panY < 0 || card.y * page.zoom + page.panY > height) continue;

                            let isSelected = page.selected.id === card.id;
                            let isHovered = page.hoveredCard && page.hoveredCard.id === card.id;
                            ctx.globalAlpha = !hasFocus || related[card.id] ? 1.0 : 0.25;

                            // Card body
                            rounded(ctx, card.x, card.y, card.width, card.height, 8);
                            ctx.fillStyle = isSelected ? Theme.selection : (isHovered ? Theme.hover : Theme.surface);
                            ctx.fill();
                            ctx.strokeStyle = isSelected ? Theme.accent : (isHovered ? Theme.accentHover : Theme.border);
                            ctx.lineWidth = isSelected ? 2.2 : (isHovered ? 1.5 : 1);
                            ctx.stroke();

                            // Left Semaphore Status Bar
                            let statusCol = card.group ? card.color : page.healthColor(card.health);
                            ctx.fillStyle = statusCol;
                            ctx.fillRect(card.x + 8, card.y + 10, 4, card.height - 20);

                            if (page.zoom < 0.18) continue;

                            // Category Icon Box
                            rounded(ctx, card.x + 17, card.y + 12, 24, 24, 6);
                            ctx.fillStyle = Theme.subtle;
                            ctx.fill();
                            drawNodeIcon(ctx, card.icon, card.x + 29, card.y + 24, card.color || Theme.accent);

                            // Top-right Badge Pill (Latency or Group count)
                            let badgeReserve = 0;
                            if (card.badge) {
                                ctx.font = "600 10px Segoe UI";
                                let bw = ctx.measureText(card.badge).width + 10;
                                badgeReserve = bw + 6;
                                rounded(ctx, card.x + card.width - bw - 8, card.y + 10, bw, 17, 8);
                                ctx.fillStyle = card.isGateway ? Theme.selection : Theme.subtle;
                                ctx.fill();
                                ctx.strokeStyle = statusCol;
                                ctx.lineWidth = 1;
                                ctx.stroke();
                                ctx.fillStyle = statusCol;
                                ctx.fillText(card.badge, card.x + card.width - bw - 3, card.y + 22);
                            }

                            // Line 1: Title / Hostname
                            ctx.fillStyle = Theme.ink;
                            ctx.font = "600 12px Segoe UI";
                            let prefix = card.group ? (card.open ? "− " : "+ ") : "";
                            ctx.fillText(shorten(ctx, prefix + card.title, card.width - 54 - badgeReserve), card.x + 47, card.y + 23);

                            // Line 2: IP · Category
                            ctx.fillStyle = Theme.muted;
                            ctx.font = "11px Segoe UI";
                            ctx.fillText(shorten(ctx, card.subtitle, card.width - 54), card.x + 47, card.y + 39);

                            // Line 3: Vendor / Metadata
                            if (card.meta) {
                                ctx.fillStyle = Theme.dark ? "#7d8b99" : "#7a8996";
                                ctx.font = "10px Segoe UI";
                                ctx.fillText(shorten(ctx, card.meta, card.width - 54), card.x + 47, card.y + 55);
                            }
                        }
                        ctx.restore();

                        // 4. Minimap (Radar) in Bottom-Right Corner
                        if (page.showMinimap && cards.length > 0 && width > 420 && height > 260) {
                            let mw = 156, mh = 96;
                            let mx = width - mw - 12, my = height - mh - 12;
                            ctx.save();
                            ctx.globalAlpha = 0.92;
                            rounded(ctx, mx, my, mw, mh, 6);
                            ctx.fillStyle = Theme.surface; ctx.fill();
                            ctx.strokeStyle = Theme.border; ctx.lineWidth = 1; ctx.stroke();

                            let gw = Math.max(1, page.geometry.width), gh = Math.max(1, page.geometry.height);
                            let scaleM = Math.min((mw - 16) / gw, (mh - 16) / gh);
                            let ox = mx + (mw - gw * scaleM) / 2;
                            let oy = my + (mh - gh * scaleM) / 2;

                            for (let j = 0; j < cards.length; ++j) {
                                let mc = cards[j];
                                ctx.fillStyle = mc.group ? mc.color : page.healthColor(mc.health);
                                ctx.fillRect(ox + mc.x * scaleM, oy + mc.y * scaleM, Math.max(3, mc.width * scaleM), Math.max(2, mc.height * scaleM));
                            }

                            // Viewport indicator rectangle
                            let vx = ox + (-page.panX / page.zoom) * scaleM;
                            let vy = oy + (-page.panY / page.zoom) * scaleM;
                            let vw = (width / page.zoom) * scaleM;
                            let vh = (height / page.zoom) * scaleM;
                            ctx.strokeStyle = Theme.accent;
                            ctx.lineWidth = 1.5;
                            ctx.strokeRect(
                                Math.max(mx + 2, Math.min(mx + mw - 4, vx)),
                                Math.max(my + 2, Math.min(my + mh - 4, vy)),
                                Math.min(mw - 4, Math.max(8, vw)),
                                Math.min(mh - 4, Math.max(6, vh))
                            );
                            ctx.restore();
                        }
                    }

                    Keys.onPressed: function(event) {
                        if (event.key === Qt.Key_Plus || event.key === Qt.Key_Equal) { page.zoomAt(1.25, width / 2, height / 2); event.accepted = true; }
                        else if (event.key === Qt.Key_Minus) { page.zoomAt(0.8, width / 2, height / 2); event.accepted = true; }
                        else if (event.key === Qt.Key_0) { page.fitAll(); event.accepted = true; }
                        else if (event.key === Qt.Key_Escape) { page.selected = ({}); viewport.requestPaint(); event.accepted = true; }
                        else if (event.key === Qt.Key_Return && page.selected.id) { page.inspectRequested(page.selected.ip); event.accepted = true; }
                    }

                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        property real startX: 0
                        property real startY: 0
                        property real baseX: 0
                        property real baseY: 0
                        property var draggedCard: null
                        property real cardStartX: 0
                        property real cardStartY: 0

                        cursorShape: draggedCard ? Qt.SizeAllCursor : (pressed ? Qt.ClosedHandCursor : (page.hoveredCard && page.hoveredCard.id ? Qt.PointingHandCursor : Qt.OpenHandCursor))

                        onPressed: function(mouse) {
                            viewport.forceActiveFocus();
                            startX = mouse.x; startY = mouse.y;
                            baseX = page.panX; baseY = page.panY;
                            let hit = page.cardAtScreen(mouse.x, mouse.y);
                            if (hit) {
                                draggedCard = hit;
                                cardStartX = hit.x;
                                cardStartY = hit.y;
                            } else {
                                draggedCard = null;
                            }
                        }

                        onPositionChanged: function(mouse) {
                            page.hoverX = mouse.x;
                            page.hoverY = mouse.y;
                            if (pressed) {
                                let dx = mouse.x - startX, dy = mouse.y - startY;
                                if (draggedCard && (Math.abs(dx) + Math.abs(dy) >= 6)) {
                                    draggedCard.x = cardStartX + dx / page.zoom;
                                    draggedCard.y = cardStartY + dy / page.zoom;
                                    let nextCustom = Object.assign({}, page.customPositions);
                                    nextCustom[draggedCard.id] = {x: draggedCard.x, y: draggedCard.y};
                                    page.customPositions = nextCustom;
                                    viewport.requestPaint();
                                } else if (!draggedCard) {
                                    page.panX = baseX + dx;
                                    page.panY = baseY + dy;
                                    viewport.requestPaint();
                                }
                            } else {
                                let hit = page.cardAtScreen(mouse.x, mouse.y);
                                let prevId = page.hoveredCard ? page.hoveredCard.id : "";
                                let nextId = hit ? hit.id : "";
                                if (prevId !== nextId) {
                                    page.hoveredCard = hit || ({});
                                    viewport.requestPaint();
                                }
                            }
                        }

                        onReleased: function(mouse) {
                            let moved = Math.abs(mouse.x - startX) + Math.abs(mouse.y - startY);
                            draggedCard = null;
                            if (moved < 6) page.pick(mouse.x, mouse.y);
                        }

                        onExited: {
                            if (page.hoveredCard && page.hoveredCard.id) {
                                page.hoveredCard = ({});
                                viewport.requestPaint();
                            }
                        }

                        onWheel: function(wheel) { page.zoomAt(wheel.angleDelta.y > 0 ? 1.15 : 1 / 1.15, wheel.x, wheel.y); wheel.accepted = true; }
                    }
                }

                // Floating Hover Tooltip Card (Grafana style)
                Rectangle {
                    visible: !!page.hoveredCard.id && !page.hoveredCard.group && page.hoveredCard.id !== page.selected.id
                    x: Math.min(viewport.width - width - 14, Math.max(12, page.hoverX + 16))
                    y: Math.min(viewport.height - height - 14, Math.max(12, page.hoverY + 16))
                    width: 240
                    implicitHeight: hoverCol.implicitHeight + 16
                    radius: 7
                    color: Theme.surface
                    border.color: Theme.accent
                    border.width: 1
                    ColumnLayout {
                        id: hoverCol
                        anchors.fill: parent; anchors.margins: 8; spacing: 3
                        Text { textFormat: Text.PlainText; text: String(page.hoveredCard.title || ""); color: Theme.ink; font.pixelSize: 12; font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                        Text { textFormat: Text.PlainText; text: String(page.hoveredCard.subtitle || ""); color: Theme.muted; font.pixelSize: 11; elide: Text.ElideRight; Layout.fillWidth: true }
                        Text { visible: !!page.hoveredCard.meta; textFormat: Text.PlainText; text: "Fabricante/MAC: " + String(page.hoveredCard.meta || ""); color: Theme.muted; font.pixelSize: 10; elide: Text.ElideRight; Layout.fillWidth: true }
                        Text { visible: !!page.hoveredCard.badge; textFormat: Text.PlainText; text: "Telemetria: " + String(page.hoveredCard.badge || ""); color: Theme.accent; font.pixelSize: 10; font.weight: Font.DemiBold }
                    }
                }

                ColumnLayout {
                    anchors.centerIn: parent; width: Math.min(400, parent.width - 40); spacing: 10
                    visible: page.totalNodes === 0
                    Text { textFormat: Text.PlainText; text: "Nenhum equipamento nesta visualização"; font.pixelSize: 17; font.weight: Font.DemiBold; color: Theme.ink; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap }
                    Text { textFormat: Text.PlainText; text: "Faça uma coleta no Inventário ou abra uma sessão no Histórico."; color: Theme.muted; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
                }
            }

            // Grafana-style Inspector Drawer
            ColumnLayout {
                visible: !!page.selected.id
                Layout.preferredWidth: page.width < 1000 ? 270 : 320
                Layout.minimumWidth: page.width < 1000 ? 270 : 320
                Layout.maximumWidth: page.width < 1000 ? 270 : 320
                Layout.fillHeight: true; spacing: 10

                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    Rectangle { width: 10; height: 10; radius: 5; color: page.healthColor(page.nodeHealth(page.selected)) }
                    Text { textFormat: Text.PlainText; text: String(page.selected.nome || page.selected.ip || "Equipamento"); color: Theme.ink; font.pixelSize: 15; font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                    AppButton { objectName: "topologyCloseDetails"; text: "Fechar"; onClicked: { page.selected = ({}); viewport.requestPaint(); } }
                }

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: summaryGrid.implicitHeight + 16
                    color: Theme.surface; radius: 7; border.color: Theme.border
                    GridLayout {
                        id: summaryGrid
                        anchors.fill: parent; anchors.margins: 8
                        columns: 2; columnSpacing: 10; rowSpacing: 6
                        Text { textFormat: Text.PlainText; text: "Endereço IP"; color: Theme.muted; font.pixelSize: 10 }
                        Text { textFormat: Text.PlainText; text: String(page.selected.ip || "—"); color: Theme.ink; font.pixelSize: 11; font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight }
                        Text { textFormat: Text.PlainText; text: "Categoria"; color: Theme.muted; font.pixelSize: 10 }
                        Text { textFormat: Text.PlainText; text: String(page.selected.tipo || "—"); color: Theme.ink; font.pixelSize: 11; font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight }
                        Text { textFormat: Text.PlainText; text: "Latência"; color: Theme.muted; font.pixelSize: 10 }
                        Text { textFormat: Text.PlainText; text: String(page.selected.latencia || "—"); color: page.healthColor(page.nodeHealth(page.selected)); font.pixelSize: 11; font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight }
                        Text { textFormat: Text.PlainText; text: "MAC"; color: Theme.muted; font.pixelSize: 10 }
                        Text { textFormat: Text.PlainText; text: String(page.selected.mac || "—"); color: Theme.ink; font.pixelSize: 11; Layout.fillWidth: true; elide: Text.ElideRight }
                        Text { textFormat: Text.PlainText; text: "Fabricante"; color: Theme.muted; font.pixelSize: 10 }
                        Text { textFormat: Text.PlainText; text: String(page.selected.fabricante || "—"); color: Theme.ink; font.pixelSize: 11; Layout.fillWidth: true; elide: Text.ElideRight }
                        Text { textFormat: Text.PlainText; text: "Portas"; color: Theme.muted; font.pixelSize: 10 }
                        Text { textFormat: Text.PlainText; text: String(page.selected.portas || "—"); color: Theme.ink; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.Wrap }
                    }
                }

                ScrollView {
                    Layout.fillWidth: true; Layout.fillHeight: true; contentWidth: availableWidth
                    TextArea { text: page.detailsText(); textFormat: TextEdit.PlainText; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; color: Theme.ink; font.pixelSize: 12; background: null }
                }

                AppButton { objectName: "topologyInspect"; text: "Ver no inventário"; Layout.fillWidth: true; onClicked: page.inspectRequested(page.selected.ip) }
            }
        }

        Text { text: "Verde: caminho FDB · Azul: relato LLDP/CDP · Cinza: hierarquia lógica · Semáforo nos nós: Verde (< 20 ms), Amarelo (20–80 ms), Vermelho (> 80 ms)."; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.Wrap }
    }
}

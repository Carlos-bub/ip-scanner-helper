import QtQuick
import QtQuick.Shapes

// Theme-aware 24x24 stroke icons. Paths adapted from Lucide
// (ISC License; see docs/licenses/Lucide-ISC.txt).
Item {
    id: icon
    property string name: ""
    property color color: Theme.ink
    property real size: 18
    implicitWidth: size
    implicitHeight: size

    readonly property var paths: ({
        "search": "M21 21l-4.3-4.3 M19 11a8 8 0 1 1-16 0a8 8 0 1 1 16 0",
        "scan": "M3 7V3h4 M17 3h4v4 M21 17v4h-4 M7 21H3v-4 M7 12h10 M12 7v10",
        "stop": "M6 6h12v12H6z",
        "inventory": "M8 6h13 M8 12h13 M8 18h13 M3 6h.01 M3 12h.01 M3 18h.01",
        "addresses": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
        "chevronDown": "M6 9l6 6 6-6",
        "chevronRight": "M9 6l6 6-6 6",
        "check": "M20 6 9 17 4 12",
        "columns": "M3 3h18v18H3z M9 3v18 M15 3v18",
        "panel": "M3 3h18v18H3z M15 3v18",
        "more": "M5 12h.01 M12 12h.01 M19 12h.01",
        "filter": "M4 4h16l-6 7v7l-4 2v-9z",
        "close": "M6 6l12 12 M6 18 18 6",
        "star": "m12 3 2.78 5.63L21 9.54l-4.5 4.39L17.56 20 12 17.08 6.44 20l1.06-6.07L3 9.54l6.22-.91z",
        "topology": "M9 2h6v6H9z M2 16h6v6H2z M16 16h6v6h-6z M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3 M12 12V8",
        "history": "M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8 M3 3v5h5 M12 7v5l4 2",
        "settings": "M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z M15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0z",
        "export": "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4 M7 10l5 5 5-5 M12 15V3"
    })

    Shape {
        width: 24; height: 24
        scale: icon.size / 24
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: icon.color
            strokeWidth: 2
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: icon.paths[icon.name] || "M12 12h.01" }
        }
    }
}

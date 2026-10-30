import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic

Basic.Menu {
    id: control
    width: 280
    padding: 6
    margins: 12
    popupType: Popup.Item
    height: Math.min(implicitHeight, Overlay.overlay ? Overlay.overlay.height - 24 : implicitHeight)
    font.family: Theme.font
    font.pixelSize: 13
    palette.window: Theme.surface
    palette.text: Theme.ink
    palette.windowText: Theme.ink
    palette.highlight: Theme.menuHighlight
    palette.highlightedText: Theme.ink
    delegate: AppMenuItem {}
    background: Rectangle { color: Theme.surface; border.color: Theme.menuBorder; radius: 7 }
}

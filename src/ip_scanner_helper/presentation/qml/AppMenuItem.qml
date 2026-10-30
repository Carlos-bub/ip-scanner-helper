import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.MenuItem {
    id: control
    readonly property color foregroundColor: enabled ? Theme.ink : Theme.menuDisabledInk
    implicitWidth: Math.max(248, implicitContentWidth + leftPadding + rightPadding)
    implicitHeight: 36
    leftPadding: 32
    rightPadding: subMenu ? 30 : 14
    font.family: Theme.font
    font.pixelSize: 13
    hoverEnabled: true
    contentItem: Text {
        text: control.text
        textFormat: Text.PlainText
        font: control.font
        color: control.foregroundColor
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: NavIcon {
        name: "check"; size: 16; color: control.foregroundColor
        x: 9; y: (control.height - height) / 2
        visible: control.checkable && control.checked
    }
    arrow: NavIcon {
        name: "chevronRight"; size: 15; color: control.foregroundColor
        x: control.width - width - 10; y: (control.height - height) / 2
        visible: !!control.subMenu
    }
    background: Rectangle {
        radius: 4
        color: control.enabled && (control.highlighted || control.hovered || control.down) ? Theme.menuHighlight : "transparent"
    }
}

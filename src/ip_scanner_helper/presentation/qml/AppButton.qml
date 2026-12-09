import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.Button {
    id: control
    property string variant: "normal"
    property string hint: ""
    // Optional leading icon (see NavIcon.qml). With iconOnly, the text moves to
    // the tooltip and remains the accessible name of the button.
    property string iconName: ""
    property bool iconOnly: false
    readonly property bool showsIcon: iconName.length > 0
    readonly property bool showsText: !(iconOnly && showsIcon)
    readonly property string tipText: showsText ? hint : (hint.length > 0 ? text + " · " + hint : text)
    implicitHeight: 36
    implicitWidth: showsText ? Math.max(72, content.implicitWidth + 28) : 40
    hoverEnabled: true
    font.family: Theme.font
    font.pixelSize: 13
    font.weight: Font.Medium
    Accessible.name: text
    background: Rectangle {
        radius: Theme.controlRadius
        color: !control.enabled ? Theme.disabled : control.variant === "primary" ? (control.down ? Theme.accentDown : control.hovered ? Theme.accentHover : Theme.accent)
                    : control.variant === "danger" ? Theme.dangerFill : control.variant === "selected" ? (control.hovered ? Theme.menuHighlight : Theme.accentSoft)
                    : control.down ? Theme.hover : control.hovered ? Theme.hover : control.variant === "quiet" ? "transparent" : Theme.surface
        border.width: control.activeFocus ? 2 : control.variant === "quiet" || control.variant === "primary" || control.variant === "selected" ? 0 : 1
        border.color: control.activeFocus ? Theme.accent : Theme.border
        Behavior on color { ColorAnimation { duration: 100 } }
    }
    contentItem: Item {
        id: content
        readonly property string text: control.text
        readonly property color color: !control.enabled ? Theme.disabledInk : control.variant === "danger" ? "white" : control.variant === "primary" ? Theme.accentInk : Theme.ink
        implicitWidth: (control.showsIcon ? 18 : 0) + (control.showsIcon && control.showsText ? 8 : 0) + (control.showsText ? label.implicitWidth : 0)
        implicitHeight: Math.max(18, label.implicitHeight)
        Row {
            readonly property string text: control.text
            anchors.centerIn: parent
            spacing: 8
            NavIcon {
                visible: control.showsIcon
                name: control.iconName
                color: content.color
                size: 18
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                id: label
                textFormat: Text.PlainText
                visible: control.showsText
                text: control.text
                font: control.font
                color: content.color
                width: Math.min(label.implicitWidth, Math.max(0, content.width - (control.showsIcon ? 26 : 0)))
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }
    Basic.ToolTip.visible: hovered && tipText.length > 0
    Basic.ToolTip.text: tipText
    Basic.ToolTip.delay: showsText ? 600 : 300
}

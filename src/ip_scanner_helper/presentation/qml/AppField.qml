import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.TextField {
    id: control
    property string leadingIcon: ""
    implicitHeight: 38
    leftPadding: leadingIcon.length > 0 ? 38 : 12
    rightPadding: 12
    font.family: Theme.font
    font.pixelSize: 14
    color: Theme.ink
    placeholderTextColor: Theme.disabledInk
    selectionColor: Theme.selection
    selectedTextColor: Theme.ink
    selectByMouse: true
    background: Rectangle {
        radius: Theme.controlRadius
        color: control.enabled ? Theme.surface : Theme.disabled
        border.color: control.activeFocus ? Theme.accent : Theme.border
        border.width: control.activeFocus ? 2 : 1
    }
    NavIcon {
        visible: control.leadingIcon.length > 0
        name: control.leadingIcon; size: 16
        color: control.activeFocus ? Theme.accent : Theme.muted
        x: 13; anchors.verticalCenter: parent.verticalCenter
    }
}

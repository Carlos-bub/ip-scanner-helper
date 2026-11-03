import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.CheckBox {
    id: control
    implicitWidth: 28; implicitHeight: 32
    padding: 0
    indicator: Rectangle {
        x: (control.width - width) / 2; y: (control.height - height) / 2
        width: 18; height: 18; radius: 4
        color: control.checked ? Theme.accent : Theme.surface
        opacity: control.enabled ? 1 : 0.5
        border.width: control.activeFocus ? 2 : 1
        border.color: control.checked || control.activeFocus ? Theme.accent : Theme.muted
        NavIcon { anchors.centerIn: parent; name: "check"; size: 14; color: Theme.accentInk; visible: control.checked }
    }
    contentItem: Item { }
}

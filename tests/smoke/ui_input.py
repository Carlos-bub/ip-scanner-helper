"""Small pointer-test helpers for controls inside Qt Quick scroll views."""

from PySide6.QtCore import QObject, QPointF
from PySide6.QtTest import QTest


def find_item(window, name):
    found = window.findChild(QObject, name)
    if found is not None:
        return found
    pending = [window.contentItem()]
    while pending:
        candidate = pending.pop()
        if candidate.objectName() == name:
            return candidate
        pending.extend(candidate.childItems())
    raise AssertionError(name)


def reveal(control):
    """Scroll ancestors so the pointer can reach the control's visible bounds."""
    parent = control.parentItem()
    while parent is not None:
        offset = parent.property("contentY")
        extent = parent.property("contentHeight")
        if offset is not None and extent is not None:
            y = control.mapToItem(parent, QPointF(0, 0)).y()
            delta = y - 8 if y < 0 else max(0, y + control.height() - parent.height() + 8)
            if delta:
                parent.setProperty("contentY", max(0, min(extent - parent.height(), offset + delta)))
                QTest.qWait(100)
        parent = parent.parentItem()

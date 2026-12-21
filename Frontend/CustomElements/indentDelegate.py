from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

INDENT = 16 # px per level
LEVEL = Qt.UserRole + 1 # item data: how many patterns the cycle is in


def indent(index):
    return INDENT * (index.data(LEVEL) or 0)


class IndentDelegate(QStyledItemDelegate):
    """Rows of a cycle list, those in a pattern moved to the right with their checkbox and icon"""

    @staticmethod
    def indented(option, index):
        option = QStyleOptionViewItem(option)
        option.rect.setLeft(option.rect.left() + indent(index))
        return option

    def paint(self, painter, option, index):
        super().paint(painter, self.indented(option, index), index)

    def editorEvent(self, event, model, option, index):
        # a click on the checkbox
        return super().editorEvent(event, model, self.indented(option, index), index)

    def sizeHint(self, option, index):
        return super().sizeHint(option, index) + QSize(indent(index), 0)

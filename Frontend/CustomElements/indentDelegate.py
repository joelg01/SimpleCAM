from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPen
from PySide6.QtWidgets import QApplication, QStyle, QStyledItemDelegate, QStyleOptionViewItem

from Frontend.colors import Colors
from Frontend.CustomElements.simulationBar import time_text

INDENT = 16 # px per level
LEVEL = Qt.UserRole + 1 # item data: how many patterns the cycle is in
SUMMARY = Qt.UserRole + 2 # item data: the second line, its position
TIME = Qt.UserRole + 3 # item data: its run time, at the right end of the second line
MARGIN = 4 # px above, below and right of the two lines
CHECKBOX = 18 # px, with its border
GAP = 8 # px between the position and the time
SUMMARY_ALPHA = 190 # the second line is a little paler


def indent(index):
    return INDENT * (index.data(LEVEL) or 0)


def set_details(item, program, row):
    # the second line of a cycle in a list
    seconds = program.run_time(row)
    item.setData(SUMMARY, program.summary(row))
    item.setData(TIME, "" if seconds is None else time_text(seconds))


def small_font(font):
    # the font of the second line for that of the first one
    font = QFont(font)
    font.setBold(False)
    if font.pointSizeF() > 0:
        font.setPointSizeF(font.pointSizeF() * 0.88)
    else:
        font.setPixelSize(max(round(font.pixelSize() * 0.88), 1))
    return font


def details_width(font, item):
    # px of the second line of an item, with room for a time that isn't calculated yet
    metrics = QFontMetrics(small_font(font))
    summary, time = item.data(SUMMARY) or "", item.data(TIME) or ""
    if not summary and not time:
        return 0
    return metrics.horizontalAdvance(summary) + GAP + max(metrics.horizontalAdvance(time), metrics.horizontalAdvance("00:00"))


class IndentDelegate(QStyledItemDelegate):
    """
    Rows of a cycle list: those in a pattern moved to the right with their checkbox and icon, and below the name a smaller
    line with SUMMARY and TIME. A row without both has only its name
    """

    @staticmethod
    def indented(option, index):
        option = QStyleOptionViewItem(option)
        option.rect.setLeft(option.rect.left() + indent(index))
        return option

    def paint(self, painter, option, index):
        option = self.indented(option, index)
        summary, time = index.data(SUMMARY) or "", index.data(TIME) or ""
        self.initStyleOption(option, index)
        style = option.widget.style() if option.widget is not None else QApplication.style()
        # only the background of the row, then the parts where Qt would put them. Qt itself leaves a strip of the panel
        # color beside the checkbox of a colored row
        left = style.subElementRect(QStyle.SE_ItemViewItemText, option, option.widget).left()
        check = style.subElementRect(QStyle.SE_ItemViewItemCheckIndicator, option, option.widget)
        icon_rect = style.subElementRect(QStyle.SE_ItemViewItemDecoration, option, option.widget)
        row = QStyleOptionViewItem(option)
        row.text, row.icon = "", QIcon()
        row.features &= ~(QStyleOptionViewItem.HasCheckIndicator | QStyleOptionViewItem.HasDecoration)
        style.drawControl(QStyle.CE_ItemViewItem, row, painter, option.widget)
        if option.features & QStyleOptionViewItem.HasCheckIndicator:
            self.paint_checkbox(painter, check, option.checkState == Qt.Checked)
        option.icon.paint(painter, icon_rect, Qt.AlignCenter,
                          QIcon.Selected if option.state & QStyle.State_Selected else QIcon.Normal)
        text = option.text
        left += style.pixelMetric(QStyle.PM_FocusFrameHMargin, option, option.widget) + 1 # as Qt draws a text
        name, small = QFontMetrics(option.font), QFontMetrics(small_font(option.font))
        width = option.rect.right() - MARGIN - left
        height = name.height() + (small.height() if summary or time else 0)
        top = option.rect.top() + (option.rect.height() - height) // 2
        own = index.data(Qt.ForegroundRole) # of a turned off cycle
        if option.state & QStyle.State_Selected:
            color = QColor(Colors.text_selected)
        elif own is not None and own.style() != Qt.NoBrush:
            color = own.color()
        else:
            color = QColor(Colors.text)
        painter.save()
        painter.setPen(color)
        painter.setFont(option.font)
        painter.drawText(QRect(left, top, width, name.height()), Qt.AlignLeft | Qt.AlignVCenter,
                         name.elidedText(text, Qt.ElideRight, width))
        color.setAlpha(SUMMARY_ALPHA)
        painter.setPen(color)
        painter.setFont(small_font(option.font))
        line = QRect(left, top + name.height(), width, small.height())
        painter.drawText(line, Qt.AlignRight | Qt.AlignVCenter, time)
        room = width - (small.horizontalAdvance(time) + GAP if time else 0)
        painter.drawText(line, Qt.AlignLeft | Qt.AlignVCenter, small.elidedText(summary, Qt.ElideRight, room))
        painter.restore()

    @staticmethod
    def paint_checkbox(painter, rect, checked):
        # the same as the checkboxes of the parameters: QCheckBox::indicator in main.py and Frontend/icons/check.svg
        left, top = rect.right() + 1 - CHECKBOX, rect.top() + (rect.height() - CHECKBOX) // 2
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(Colors.accent), 2))
        painter.setBrush(QColor(Colors.accent if checked else Colors.background_light))
        painter.drawRoundedRect(QRectF(left + 1, top + 1, CHECKBOX - 2, CHECKBOX - 2), 4, 4) # the middle of the border
        if checked:
            painter.setPen(QPen(Qt.white, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.drawPolyline([QPointF(left + 2 + x, top + 2 + y) for x, y in ((2.5, 7.5), (5.5, 10.5), (11.5, 3.5))])
        painter.restore()

    def editorEvent(self, event, model, option, index):
        # a click on the checkbox
        return super().editorEvent(event, model, self.indented(option, index), index)

    def sizeHint(self, option, index):
        # as wide as the list, a text that is too long is cut off instead of making the list scroll
        size = super().sizeHint(option, index)
        height = size.height()
        if index.data(SUMMARY) or index.data(TIME):
            option = QStyleOptionViewItem(option)
            self.initStyleOption(option, index)
            height = max(height, QFontMetrics(option.font).height() + QFontMetrics(small_font(option.font)).height() + MARGIN)
        return QSize(1, height)

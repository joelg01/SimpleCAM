import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel

from Frontend.colors import Colors


class HintBar(QWidget):
    """
    Top bar of a page that explains the selected item or parameter.
    Fixed height for 3 lines, so a longer hint doesn't shift the rest of the page.
    """
    LINES = 3
    PADDING = 2 # top and bottom padding of the label in px

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_StyledBackground) # a QWidget subclass paints the stylesheet background only with this
        self.setStyleSheet(f"background-color: {Colors.background_medium};")
        layout = QHBoxLayout(self)
        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.label.setStyleSheet(f"background-color: {Colors.background_label}; font-weight: normal; "
                                 f"padding: {self.PADDING}px 8px;")
        layout.addWidget(self.label)

        label_height = self.label.fontMetrics().lineSpacing() * self.LINES + 2 * self.PADDING + 4
        self.label.setFixedHeight(label_height)
        margins = layout.contentsMargins()
        self.setFixedHeight(label_height + margins.top() + margins.bottom())

    def setText(self, text, error = ""):
        # error: shown in red above the text
        if not error:
            self.label.setTextFormat(Qt.PlainText)
            self.label.setText(text)
            return
        self.label.setTextFormat(Qt.RichText)
        self.label.setText(f'<span style="color: {Colors.error};">{html.escape(error)}</span><br>'
                           + html.escape(text).replace("\n", "<br>"))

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
        self.success_shown = False
        self.set_look(Colors.background_label, "normal")
        layout.addWidget(self.label)

        label_height = self.label.fontMetrics().lineSpacing() * self.LINES + 2 * self.PADDING + 4
        self.label.setFixedHeight(label_height)
        margins = layout.contentsMargins()
        self.setFixedHeight(label_height + margins.top() + margins.bottom())

    def set_look(self, background, weight):
        self.label.setStyleSheet(f"background-color: {background}; font-weight: {weight}; padding: {self.PADDING}px 8px;")

    def show_success(self, text):
        # green until the next setText
        self.success_shown = True
        self.set_look(Colors.success, "bold")
        self.label.setTextFormat(Qt.PlainText)
        self.label.setText(text)

    def setText(self, text, error = ""):
        # error: shown in red above the text
        if self.success_shown:
            self.success_shown = False
            self.set_look(Colors.background_label, "normal")
        if not error:
            self.label.setTextFormat(Qt.PlainText)
            self.label.setText(text)
            return
        self.label.setTextFormat(Qt.RichText)
        self.label.setText(f'<span style="color: {Colors.error};">{html.escape(error)}</span><br>'
                           + html.escape(text).replace("\n", "<br>"))

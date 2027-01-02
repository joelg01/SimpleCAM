import html
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel

from Frontend.colors import Colors
from Frontend.CustomElements.sketchView import SketchView


class HintBar(QWidget):
    """
    Top bar of a page that explains the selected item or parameter.
    Fixed height for LINES lines, so a longer hint doesn't shift the rest of the page.
    """
    LINES = 6
    PADDING = 2 # top and bottom padding of the label in px
    SKETCH_ASPECT = 1.6 # width / height of a cycle picture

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
        label_height = self.label.fontMetrics().lineSpacing() * self.LINES + 2 * self.PADDING + 4
        self.label.setFixedHeight(label_height)

        # pictures of the selected cycle left of the text (top and side view), hidden without one
        self.sketch_views = []
        for _ in range(2):
            view = SketchView()
            view.setFixedSize(round(label_height * self.SKETCH_ASPECT), label_height)
            view.hide()
            layout.addWidget(view)
            self.sketch_views.append(view)
        layout.addWidget(self.label, 1)

        margins = layout.contentsMargins()
        self.setFixedHeight(label_height + margins.top() + margins.bottom())

    def set_sketches(self, sketches, key = None, selected = None):
        # sketches: element lists of Backend/sketch.py (at most two), key: the parameter to highlight,
        # selected: index of the picture that shows the current value, the other one is faded
        for index, view in enumerate(self.sketch_views):
            elements = sketches[index] if index < len(sketches) else []
            view.set_sketch(elements, key, None if selected is None else index == selected)
            view.setVisible(bool(elements))

    def set_look(self, background, weight):
        self.label.setStyleSheet(f"background-color: {background}; font-weight: {weight}; padding: {self.PADDING}px 8px;")

    def show_success(self, text):
        # green until the next setText
        self.success_shown = True
        self.set_look(Colors.success, "bold")
        self.label.setTextFormat(Qt.PlainText)
        self.label.setText(text)

    @staticmethod
    def to_html(text):
        # **text** is shown bold, everything else as written
        return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text)).replace("\n", "<br>")

    def setText(self, text, error = "", warning = ""):
        # text: may mark the important parts as **bold**. error: shown in bold red above the text, warning: below
        # it on the warning color
        if self.success_shown:
            self.success_shown = False
            self.set_look(Colors.background_label, "normal")
        if error:
            text = f'<b style="color: {Colors.error};">{html.escape(error)}</b><br>' + self.to_html(text)
        else:
            text = self.to_html(text)
        if warning:
            warning = (f'<span style="background-color: {Colors.warning}; color: {Colors.text};"><b>&nbsp;{html.escape(warning)}'
                       f'&nbsp;</b></span><br>')
            head, line, rest = text.partition("</b><br>") if error else ("", "", text)
            text = head + line + warning + rest
        self.label.setTextFormat(Qt.RichText)
        self.label.setText(text)

import html
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout

from Backend.i18n import tr
from Frontend.colors import Colors
from Frontend.CustomElements.userLabels import UserBigLabel
from Frontend.CustomElements.userWidgets import UserNoInteractWidget

LINES = 300 # kept in the log, older ones are dropped
HISTORY = 50 # commands Up and Down bring back


class CommandLine(QLineEdit):
    """A line for one G-code command, Up and Down go through the commands sent before"""
    def __init__(self):
        super().__init__()
        self.history = []
        self.position = 0

    def remember(self, text):
        if text and (not self.history or self.history[-1] != text):
            self.history = (self.history + [text])[-HISTORY:]
        self.position = len(self.history)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Up, Qt.Key_Down) and self.history:
            step = -1 if event.key() == Qt.Key_Up else 1
            self.position = max(0, min(len(self.history), self.position + step))
            self.setText(self.history[self.position] if self.position < len(self.history) else "")
            return
        super().keyPressEvent(event)


class MessagesPanel(UserNoInteractWidget):
    """
    What the machine writes to its console and what the app sent, errors in red, and a line to send a command.
    The same messages as the console of Mainsail
    """
    def __init__(self, client):
        super().__init__()
        self.client = client
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(UserBigLabel(tr("Messages")))
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(LINES)
        self.log.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.log.setStyleSheet(f"background-color: {Colors.background_light}; font-weight: normal;")
        box.addWidget(self.log)
        row = QHBoxLayout()
        row.setContentsMargins(0, 2, 0, 0)
        row.setSpacing(2)
        self.command = CommandLine()
        self.command.setPlaceholderText(tr("G-code command, e.g. M114 (Enter sends it)"))
        self.send_button = QPushButton(tr("Send"))
        self.send_button.setStyleSheet(f"background-color: {Colors.background_button};")
        row.addWidget(self.command, 1)
        row.addWidget(self.send_button)
        box.addLayout(row)
        self.command.returnPressed.connect(self.send)
        self.send_button.clicked.connect(self.send)
        client.gcodeResponse.connect(self.add_response)
        client.message.connect(self.add_message)

    def add_line(self, text, color = None, bold = False):
        stamp = time.strftime("%H:%M:%S")
        text = html.escape(text).replace("\n", "<br>")
        if bold:
            text = f"<b>{text}</b>"
        if color:
            text = f"<span style='color: {color};'>{text}</span>"
        self.log.appendHtml(f"<span style='color: {Colors.text_disabled};'>{stamp}</span> {text}")

    def add_response(self, text):
        # Klipper marks errors with "!!", answers of commands with "//"
        self.add_line(text, Colors.error if text.startswith("!!") else None)

    def add_message(self, text, error):
        # what the app sent (bold) and errors of its requests (red)
        self.add_line(text, Colors.error if error else Colors.accent, bold=not error)

    def send(self):
        text = self.command.text().strip()
        if text:
            self.command.remember(text)
            self.command.clear()
            self.client.gcode(text)

    def set_enabled(self, enabled):
        self.command.setEnabled(enabled)
        self.send_button.setEnabled(enabled)

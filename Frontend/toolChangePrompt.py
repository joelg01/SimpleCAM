import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from Backend.i18n import tr
from Frontend.colors import Colors


class ToolChangePrompt(QDialog):
    """
    Shown over the window while a job waits in M6 for the tool to be changed, on every page. Mainsail shows a prompt
    for the same wait: the machine page closes this one as soon as the machine goes on, wherever it was answered.
    It doesn't take the keyboard, so a key typed while it appears can't start the machine.
    """
    resumeRequested = Signal()
    cancelRequested = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Tool Change"))
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.number = None # the tool it asks for
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        self.label = QLabel()
        self.label.setTextFormat(Qt.RichText)
        layout.addWidget(self.label)
        row = QHBoxLayout()
        self.resume_button = QPushButton(tr("Resume"))
        self.cancel_button = QPushButton(tr("Cancel Job"))
        for button, signal in ((self.resume_button, self.resumeRequested), (self.cancel_button, self.cancelRequested)):
            button.setAutoDefault(False)
            button.setFocusPolicy(Qt.NoFocus)
            button.setMinimumHeight(40)
            button.setStyleSheet(f"background-color: {Colors.background_button};")
            button.clicked.connect(signal)
            row.addWidget(button)
        layout.addLayout(row)

    def ask(self, number, name, diameter, length):
        # name: of the tool in the library, diameter and length: what the machine has stored, None if it is unknown
        self.number = number
        data = []
        if diameter is not None:
            data.append(tr("Diameter {value} mm").format(value=f"{diameter:g}"))
        if length is not None:
            data.append(tr("Length {value} mm").format(value=f"{length:g}"))
        self.label.setText(f"<p style='font-size: 14pt;'><b>{html.escape(tr('Put in {tool}').format(tool=name))}</b></p>"
                           + (f"<p>{', '.join(data)}</p>" if data else "")
                           + f"<p>{tr('The job goes on with Resume, here or in Mainsail.')}</p>")
        self.set_waiting(True)
        self.adjustSize()
        self.show()
        self.raise_()

    def set_waiting(self, waiting):
        # False while the machine carries out the answer
        self.resume_button.setEnabled(waiting)
        self.cancel_button.setEnabled(waiting)

    def finish(self):
        self.number = None
        self.hide()

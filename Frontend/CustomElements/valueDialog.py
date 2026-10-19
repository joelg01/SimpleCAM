from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QDialog, QVBoxLayout, QPushButton, QLineEdit

from Frontend.colors import Colors


class ValueDialog(QDialog):
    """
    Small popup at the mouse position with input rows and an OK button.
    Enter confirms (OK is the default button), Escape or a click outside cancels.
    """
    def __init__(self, rows):
        super().__init__(None, Qt.Popup) # closes on a click outside, like a menu
        self.setStyleSheet(f"background-color: {Colors.background_button};")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        for row in rows:
            layout.addWidget(row)
        ok_button = QPushButton("OK")
        ok_button.setDefault(True)
        ok_button.clicked.connect(self.accept)
        layout.addWidget(ok_button)

        # start in the first input with its text selected, so typing replaces it
        inputs = self.findChildren(QLineEdit)
        if inputs:
            inputs[0].setFocus()
            inputs[0].selectAll()

    def exec_at_cursor(self):
        self.adjustSize()
        self.move(QCursor.pos())
        return self.exec() == QDialog.Accepted

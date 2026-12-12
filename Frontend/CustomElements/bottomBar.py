from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QStackedWidget, QWidget

from Frontend.colors import Colors
from Frontend.CustomElements.pushButton import PushButton


class ActionBar(QWidget):
    """The buttons of a page in the bottom bar, left of the page buttons"""
    def __init__(self, buttons = ()):
        super().__init__()
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 0, 0, 0)
        for button in buttons:
            self.row.addWidget(button)
        if not buttons:
            self.row.addStretch()


class BottomBar(QWidget):
    """
    The bar at the bottom of the window, the same on every page: the actions of the shown page on the left, a button
    per page on the right, the one of the shown page marked (like a tab, not a button that names another state)
    """
    PAGES = ("Program", "Machine", "Prepare", "Help")
    HEIGHT = 46 # px, room for one row of buttons
    pageRequested = Signal(str) # name of the page button clicked

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_StyledBackground) # a QWidget subclass paints the stylesheet background only with this
        self.setStyleSheet(f"background-color: {Colors.background_medium};")
        self.setFixedHeight(self.HEIGHT)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 4, 9, 6)
        self.actions = QStackedWidget()
        layout.addWidget(self.actions, 1)
        layout.addSpacing(24) # the page buttons apart from the actions
        self.page_buttons = {}
        group = QButtonGroup(self)
        for name in self.PAGES:
            button = PushButton(name)
            button.setCheckable(True)
            button.setMinimumWidth(90)
            button.setStyleSheet(f"QPushButton {{ background-color: {Colors.background_button}; }}"
                                 f"QPushButton:checked {{ background-color: {Colors.background_page}; color: white; }}")
            button.clicked.connect(lambda checked, n=name: self.pageRequested.emit(n))
            group.addButton(button)
            layout.addWidget(button)
            self.page_buttons[name] = button

    def show_page(self, name, actions):
        # marks the page button and shows the actions of the page (an ActionBar or a stack of them)
        self.page_buttons[name].setChecked(True)
        if self.actions.indexOf(actions) < 0:
            self.actions.addWidget(actions)
        self.actions.setCurrentWidget(actions)

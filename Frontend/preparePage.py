from functools import partial

from PySide6.QtWidgets import QHBoxLayout, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from Frontend.colors import Colors
from Frontend.databasePages import CuttersPage, MaterialsPage
from Frontend.dxfPage import DxfPage
from Frontend.toolsPage import ToolsPage


class PreparePage(QWidget):
    """What is prepared before writing a program: a button per subpage, the chosen subpage below."""
    def __init__(self, library):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        self.stack = QStackedWidget()
        self.buttons = []
        bar = QHBoxLayout()
        bar.setContentsMargins(9, 9, 9, 0) # in line with the boxes of the subpages
        # the actions of the shown subpage in the bottom bar of the window
        self.actions = QStackedWidget()
        tools_page = ToolsPage(library)
        self.cutters_page = CuttersPage(library)
        tools_page.open_cutter = self.open_cutter # a double-click on a tool shows its cutter
        for name, page in (("Tools", tools_page), ("Cutters", self.cutters_page),
                           ("Materials", MaterialsPage(library)), ("DXF Import", DxfPage())):
            button = QPushButton(name)
            button.setFixedSize(140, 30)
            button.clicked.connect(partial(self.show_subpage, len(self.buttons)))
            bar.addWidget(button)
            self.buttons.append(button)
            self.stack.addWidget(page)
            self.actions.addWidget(page.actions)
        bar.addStretch()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(bar)
        layout.addWidget(self.stack)
        self.show_subpage(0)

    def open_cutter(self, cutter):
        # the cutters page with this cutter selected (its showEvent loads the active entry)
        self.cutters_page.active = cutter
        self.show_subpage(self.stack.indexOf(self.cutters_page))

    def show_subpage(self, index, checked = False):
        self.stack.setCurrentIndex(index)
        self.actions.setCurrentIndex(index)
        for i, button in enumerate(self.buttons):
            color = Colors.background_light if i == index else Colors.background_label
            button.setStyleSheet(f"background-color: {color};")

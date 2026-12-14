from PySide6.QtCore import Qt
from PySide6.QtWidgets import QButtonGroup, QCheckBox, QHBoxLayout, QPushButton, QSplitter, QStackedWidget, QVBoxLayout

from Backend.i18n import tr
from Frontend import appSettings
from Frontend.colors import Colors, tab_style
from Frontend.CustomElements.XYVisualizationScene import XYVisualizationScene
from Frontend.CustomElements.XZVisualizationScene import XZVisualizationScene
from Frontend.CustomElements.userLabels import UserBigLabel
from Frontend.CustomElements.userWidgets import UserNoInteractWidget
from Frontend.CustomElements.view3D import View3D
from Frontend.CustomElements.visualizationView import VisualizationView


class VisualizationPanel(UserNoInteractWidget):
    """
    The box with the views of a program: the top view (XY) above the side view (XZ), or the 3D view, switched by the
    2D / 3D tabs of its header. The program page and the machine page each have one, both show the program of the
    handler. editable: the selected cycle has handles to drag in the 2D views
    """
    def __init__(self, handler, library, title = None, editable = True):
        super().__init__()
        self.handler = handler
        self.library = library
        self.xy = VisualizationView(scene_class=XYVisualizationScene)
        self.xz = VisualizationView(scene_class=XZVisualizationScene)
        for view in (self.xy, self.xz):
            view.editable = editable
        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(self.xy)
        splitter.addWidget(self.xz)
        # XY 2/3, XZ 1/3 of the height, also after resizing the window
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([2000, 1000])

        # the 2D views or the 3D view, the tabs in the header switch
        self.view_3d = View3D()
        self.stack = QStackedWidget()
        self.stack.addWidget(splitter)
        self.stack.addWidget(self.view_3d)
        # 2D or 3D as two tabs, the active one highlighted (a single button would have to name the other one)
        self.tab_2d = QPushButton("2D")
        self.tab_3d = QPushButton("3D")
        tabs = QButtonGroup(self)
        for tab in (self.tab_2d, self.tab_3d):
            tab.setCheckable(True)
            tab.setFixedWidth(50)
            tab.setStyleSheet(tab_style())
            tabs.addButton(tab)
        self.grid_box = QCheckBox(tr("Grid"))
        self.grid_box.setToolTip(tr("Ticked: the 3D view shows the grid and the axes"))
        # the views show the cycles up to the selected one (stepping through the program) or all of them
        # a checkbox, its tick shows the state (a button would have to name the other one)
        self.show_all_box = QCheckBox(tr("Show all cycles"))
        self.show_all_box.setToolTip(tr("Ticked: the views show the whole program. "
                                        "Not ticked: only the cycles up to the selected one, to step through the program"))
        for box in (self.show_all_box, self.grid_box):
            box.setStyleSheet(f"QCheckBox {{ background-color: {Colors.background_button}; color: {Colors.text}; "
                              f"font-weight: bold; padding: 0px 8px; }}")
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(0)
        header.addWidget(UserBigLabel(title or tr("Visualization")))
        header.addWidget(self.grid_box)
        header.addWidget(self.show_all_box)
        header.addWidget(self.tab_2d)
        header.addWidget(self.tab_3d)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addLayout(header)
        box.addWidget(self.stack)

        # zoom and horizontal position are the same in both 2D views, X stays aligned
        self.xy.scaleChanged.connect(self.xz.scaleView)
        self.xz.scaleChanged.connect(self.xy.scaleView)
        self.xy.hScrollChanged.connect(self.xz.setHScroll)
        self.xz.hScrollChanged.connect(self.xy.setHScroll)
        # the defaults of the settings page, set before the signals are connected (the program isn't drawn yet)
        show_3d = appSettings.saved_view() == "3d"
        (self.tab_3d if show_3d else self.tab_2d).setChecked(True)
        self.stack.setCurrentIndex(1 if show_3d else 0)
        self.grid_box.setVisible(show_3d) # only for the 3D view
        self.grid_box.setChecked(appSettings.saved_grid())
        self.view_3d.set_grid_visible(self.grid_box.isChecked())
        self.tab_3d.toggled.connect(self.set_3d_view)
        self.grid_box.toggled.connect(self.view_3d.set_grid_visible)
        self.show_all_box.toggled.connect(self.set_show_all)

    def views_2d(self):
        return self.xy, self.xz

    def showEvent(self, event):
        # "Show all cycles" is shared by both pages, the other one may have changed it
        super().showEvent(event)
        self.show_all_box.blockSignals(True)
        self.show_all_box.setChecked(self.handler.show_all_cycles)
        self.show_all_box.blockSignals(False)

    def refresh(self):
        # draws the program again, the 3D view only while it is shown (carving takes time)
        self.handler.active_program.sync_stock(self.library)
        self.xy.update_visu(self.handler, self.library)
        self.xz.update_visu(self.handler, self.library)
        if self.stack.currentWidget() is self.view_3d:
            self.view_3d.update_visu(self.handler, self.library)

    def set_3d_view(self, show_3d):
        self.stack.setCurrentWidget(self.view_3d if show_3d else self.stack.widget(0))
        self.grid_box.setVisible(show_3d)
        self.refresh()

    def set_show_all(self, show_all):
        self.handler.show_all_cycles = show_all
        self.refresh()

    def set_tool(self, tool):
        # the machine's tool in all views, (tip on the part, axis, radius) or None
        for view in (self.xy, self.xz, self.view_3d):
            view.set_tool(tool)

    def set_preview(self, preview):
        # a cycle that isn't in the program, (cycle, tool radius) or None, in the 2D views
        for view in (self.xy, self.xz):
            view.set_preview(preview)

    def set_highlighted(self, index):
        for view in (self.xy, self.xz, self.view_3d):
            view.set_highlighted(index)

import os
from itertools import cycle
from operator import index
from pprint import pprint

from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QHBoxLayout, QWidget, QVBoxLayout, QComboBox, QListWidget, QPushButton, QLabel, \
    QListWidgetItem, QFileDialog, QMenu

from Backend.cycle import Cycle
from Backend.Cycles.cycleMillLine import CycleMillLine
from Backend.Cycles.cycleMillOpenRectPocket import CycleMillOpenRectPocket
from Backend.Cycles.cycleMillCircularPocket import CycleMillCircularPocket
from Backend.program import Program
from Frontend.CustomElements.cyclesListWidget import CyclesListWidget

from Frontend.CustomElements.userWidgets import UserInteractWidget, UserNoInteractWidget, ParameterItemWidget
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.XYVisualizationScene import XYVisualizationScene
from Frontend.CustomElements.visualizationView import VisualizationView
from Frontend.colors import Colors
from Frontend.CustomElements.layout_colorwidget import Color
from Frontend.mainPageHandler import MainPageHandler
from Frontend.CustomElements.userLabels import UserBigLabel


class StockMaterialPage(QWidget):
    def __init__(self, switch_page):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")

        ################################################################################################################
        ############################### Top Bar
        ################################################################################################################
        top_bar_widget = QWidget()
        top_bar_widget.setStyleSheet(f"background-color: {Colors.background_light};")

        top_bar_widget.setFixedHeight(70)

        top_bar = QHBoxLayout(top_bar_widget)
        top_bar.addWidget(Color(Colors.background_top_bar))

        ################################################################################################################
        ############################### Middle (main part)
        ################################################################################################################
        # Parameters Box
        param_widget = UserNoInteractWidget()
        param_widget.setFixedWidth(200)
        param_box = QVBoxLayout(param_widget)
        param_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.param_label = UserBigLabel("Stock Definition")
        param_box.addWidget(self.param_label)
        self.param_list = QListWidget()
        param_box.addWidget(self.param_list)

        # Visualization Box
        visu_widget = UserNoInteractWidget()
        visu_box = QVBoxLayout(visu_widget)
        visu_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        visu_box.addWidget(UserBigLabel("Visualization"))
        self.visualization = VisualizationView(scene_class=XYVisualizationScene)
        visu_box.addWidget(self.visualization)

        # Main middle Box
        middle_widget = QWidget()
        middle_widget.setStyleSheet(f"background-color: {Colors.background_medium};")
        middle = QHBoxLayout(middle_widget)
        middle.addWidget(param_widget)
        middle.addWidget(visu_widget)

        ################################################################################################################
        ############################### Bottom bar
        ################################################################################################################
        bottom_bar_widget = QWidget()
        bottom_bar_widget.setStyleSheet(f"background-color: {Colors.background_dark};")
        bottom_bar_widget.setFixedHeight(110)

        bottom_bar = QHBoxLayout(bottom_bar_widget)

        bottom_bar.addWidget(QPushButton("Placeholder"))
        bottom_bar.addWidget(QPushButton("Placeholder"))
        bottom_bar.addWidget(QPushButton("Placeholder"))
        bottom_bar.addWidget(QPushButton("Placeholder"))
        file_manager_button = PushButton("Return")
        file_manager_button.clicked.connect(lambda: switch_page(0))
        bottom_bar.addWidget(file_manager_button)
        help_button = PushButton("Help")
        help_button.clicked.connect(lambda: switch_page(10))
        bottom_bar.addWidget(help_button)

        ################################################################################################################
        ############################### Combine into a main vertical layout
        ################################################################################################################
        main_layout = QVBoxLayout()
        main_layout.addWidget(top_bar_widget)
        main_layout.addWidget(middle_widget)
        main_layout.addWidget(bottom_bar_widget)

        # Apply layout to the widget
        self.setLayout(main_layout)

        # Connect Buttons


        # Connect Signals

        # Load Page

    ################################################################################################################
    ############################### Actions
    ################################################################################################################

    ################################################################################################################
    ############################### Add functionality to Buttons etc.
    ################################################################################################################



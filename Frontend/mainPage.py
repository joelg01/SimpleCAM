from PySide6.QtWidgets import QHBoxLayout, QWidget, QVBoxLayout, QComboBox, QListWidget, QPushButton

from Backend.cycle import Cycle
from Backend.Cycles.cycleMillLine import CycleMillLine
from Backend.Cycles.cycleMillOpenRectPocket import CycleMillOpenRectPocket
from Backend.Cycles.cycleMillCircularHole import CycleMillCircularHole

from Frontend.CustomElements.buttonLabel import ButtonLabel
from Frontend.CustomElements.buttonWidget import ButtonWidget
from Frontend.CustomElements.pushButton import PushButton
from Frontend.colors import Colors
from Frontend.CustomElements.layout_colorwidget import Color


class MainPage(QWidget):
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
        middle_widget = QWidget()
        middle_widget.setStyleSheet(f"background-color: {Colors.background_medium};")
        cycles_widget = ButtonWidget()
        cycles_widget.setFixedWidth(200)

        cycles_list = QListWidget()
        cycles_list.addItems(["One", "Two", "Three"])
        cycles_list.takeItem(0)
        cycles_box = QVBoxLayout(cycles_widget)
        cycles_box.addWidget(cycles_list)
        cycles_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom

        middle = QHBoxLayout(middle_widget)

        middle.addWidget(cycles_widget)
        middle.addWidget(Color(Colors.background_medium))
        middle.addWidget(Color(Colors.background_dark))

        ################################################################################################################
        ############################### Bottom bar
        ################################################################################################################
        bottom_bar_widget = QWidget()
        bottom_bar_widget.setStyleSheet(f"background-color: {Colors.background_dark};")
        bottom_bar_widget.setFixedHeight(100)
        add_cycle_widget = ButtonWidget()
        add_cycle_box = QVBoxLayout(add_cycle_widget)
        add_cycle_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        add_cycle_box.addWidget(ButtonLabel("Add Cycle"))
        add_cycles_combobox = QComboBox()
        for subclass in Cycle.__subclasses__():
            add_cycles_combobox.addItem(subclass.name)
        add_cycle_box.addWidget(add_cycles_combobox)

        bottom_bar = QHBoxLayout(bottom_bar_widget)
        bottom_bar.addWidget(add_cycle_widget)
        about_button = PushButton("About Page")
        about_button.clicked.connect(lambda: switch_page(10))
        file_manager_button = PushButton("File Manager")
        file_manager_button.clicked.connect(lambda: switch_page(1))
        bottom_bar.addWidget(about_button)
        bottom_bar.addWidget(QPushButton("Placeholder"))
        bottom_bar.addWidget(QPushButton("Placeholder"))
        bottom_bar.addWidget(QPushButton("Placeholder"))
        bottom_bar.addWidget(QPushButton("Placeholder"))

        ################################################################################################################
        ############################### Combine into a main vertical layout
        ################################################################################################################
        main_layout = QVBoxLayout()
        main_layout.addWidget(top_bar_widget)
        main_layout.addWidget(middle_widget)
        main_layout.addWidget(bottom_bar_widget)

        # Apply layout to the widget
        self.setLayout(main_layout)


from itertools import cycle
from operator import index
from pprint import pprint

from PySide6.QtWidgets import QHBoxLayout, QWidget, QVBoxLayout, QComboBox, QListWidget, QPushButton, QLabel, \
    QListWidgetItem

from Backend.cycle import Cycle
from Backend.Cycles.cycleMillLine import CycleMillLine
from Backend.Cycles.cycleMillOpenRectPocket import CycleMillOpenRectPocket
from Backend.Cycles.cycleMillCircularPocket import CycleMillCircularPocket
from Frontend.CustomElements.cyclesListWidget import CyclesListWidget

from Frontend.CustomElements.userWidgets import UserInteractWidget, UserNoInteractWidget, ParameterItemWidget
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.visualizationScene import VisualizationScene
from Frontend.CustomElements.visualizationView import VisualizationView
from Frontend.colors import Colors
from Frontend.CustomElements.layout_colorwidget import Color
from Frontend.mainPageHandler import MainPageHandler
from Frontend.CustomElements.userLabels import UserBigLabel


class MainPage(QWidget):
    def __init__(self, switch_page):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        self.handler = MainPageHandler()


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
        # Cycles Box
        cycles_widget = UserInteractWidget()
        cycles_widget.setFixedWidth(150)
        self.cycles_list = CyclesListWidget(handler=self.handler)
        cycles_box = QVBoxLayout(cycles_widget)
        cycles_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        cycles_box.addWidget(UserBigLabel("Program"))
        cycles_box.addWidget(self.cycles_list)

        # Parameters Box
        param_widget = UserNoInteractWidget()
        param_widget.setFixedWidth(200)
        param_box = QVBoxLayout(param_widget)
        param_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.param_label = UserBigLabel("Parameters")
        param_box.addWidget(self.param_label)
        self.param_list = QListWidget()
        param_box.addWidget(self.param_list)

        # Visualization Box
        visu_widget = UserNoInteractWidget()
        visu_box = QVBoxLayout(visu_widget)
        visu_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        visu_box.addWidget(UserBigLabel("Visualization"))
        self.visualization = VisualizationView(scene_class=VisualizationScene)
        visu_box.addWidget(self.visualization)

        # Main middle Box
        middle_widget = QWidget()
        middle_widget.setStyleSheet(f"background-color: {Colors.background_medium};")
        middle = QHBoxLayout(middle_widget)
        middle.addWidget(cycles_widget)
        middle.addWidget(param_widget)
        middle.addWidget(visu_widget)

        ################################################################################################################
        ############################### Bottom bar
        ################################################################################################################
        bottom_bar_widget = QWidget()
        bottom_bar_widget.setStyleSheet(f"background-color: {Colors.background_dark};")
        bottom_bar_widget.setFixedHeight(100)
        add_cycle_widget = UserInteractWidget()
        add_cycle_box = QVBoxLayout(add_cycle_widget)
        add_cycle_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.add_cycle_button = QPushButton("Add Cycle")
        add_cycle_box.addWidget(self.add_cycle_button)
        self.add_cycles_combobox = QComboBox()
        for subclass in Cycle.__subclasses__():
            self.add_cycles_combobox.addItem(subclass.name)
        add_cycle_box.addWidget(self.add_cycles_combobox)
        self.save_button = PushButton("Save")

        bottom_bar = QHBoxLayout(bottom_bar_widget)
        bottom_bar.addWidget(add_cycle_widget)
        bottom_bar.addWidget(self.save_button)
        bottom_bar.addWidget(QPushButton("Placeholder"))
        bottom_bar.addWidget(QPushButton("Placeholder"))
        bottom_bar.addWidget(QPushButton("Placeholder"))
        file_manager_button = PushButton("File Manager")
        file_manager_button.clicked.connect(lambda: switch_page(1))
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
        self.add_cycle_button.clicked.connect(self.add_button_clicked)
        self.cycles_list.itemClicked.connect(self.cycle_selected_clicked)
        self.save_button.clicked.connect(self.save_clicked)

        # Connect Signals
        self.cycles_list.cycle_deleted.connect(self.cycle_deleted)
        self.cycles_list.cycle_moved.connect(self.cycle_moved)

        self.load_all()

    ################################################################################################################
    ############################### Actions
    ################################################################################################################

    def load_all(self):
        self.cycles_list.update()
        self.cycle_selected(0)

    def add_button_clicked(self):
        index = self.add_cycles_combobox.currentIndex()
        self.handler.add_cycle(index)
        self.cycles_list.update()

    def cycle_selected_clicked(self):
        row = self.cycles_list.currentRow()
        pprint("clicked on cycle " + str(row))
        self.cycle_selected(row)

    def cycle_selected(self, index):
        self.handler.set_active_cycle(index)
        active_cycle = self.handler.active_cycle
        self.update_params_list(active_cycle)
        self.visualization.update_visu(self.handler)

    def save_clicked(self):
        self.handler.active_program.save()

    def update_params_list(self, cycle):
        self.param_list.clear()
        number = self.handler.active_cycle_index + 1
        self.param_label.setText(str(number) + ": " + cycle.name)
        para = cycle.params
        for key in para.keys():
            item = QListWidgetItem(self.param_list)
            widget = ParameterItemWidget(para[key][0], para[key][1])
            item.setSizeHint(widget.sizeHint())  # make sure the row fits
            self.param_list.addItem(item)
            self.param_list.setItemWidget(item, widget)
            widget.input.textChanged.connect(
                lambda value, k=key: self.parameter_changed(k, value)
            )
        pprint("updated Parameters List")

    def parameter_changed(self, key, value):
        self.handler.update_parameter(key, value)
        self.visualization.update_visu(self.handler)

    def cycle_deleted(self):
        self.visualization.update_visu(self.handler)
        if len(self.handler.active_program.cycle_array) == 0:
            self.param_list.clear()
            self.param_label.setText("Parameters")
            return
        self.handler.set_active_cycle(0)
        self.update_params_list(self.handler.active_cycle)

    def cycle_moved(self):
        self.handler.update_active_cycle_index()
        number = self.handler.active_cycle_index + 1
        self.param_label.setText(str(number) + ": " + self.handler.active_cycle.name)

    ################################################################################################################
    ############################### Add functionality to Buttons etc.
    ################################################################################################################



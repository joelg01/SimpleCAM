from operator import index

from PySide6.QtWidgets import QHBoxLayout, QWidget, QVBoxLayout, QComboBox, QListWidget, QPushButton, QLabel, \
    QListWidgetItem

from Backend.cycle import Cycle
from Backend.Cycles.cycleMillLine import CycleMillLine
from Backend.Cycles.cycleMillOpenRectPocket import CycleMillOpenRectPocket
from Backend.Cycles.cycleMillCircularPocket import CycleMillCircularPocket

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
        cycles_list = QListWidget()
        cycles_box = QVBoxLayout(cycles_widget)
        cycles_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        cycles_box.addWidget(UserBigLabel("Program"))
        cycles_box.addWidget(cycles_list)
        # Parameters Box
        param_widget = UserNoInteractWidget()
        param_widget.setFixedWidth(200)
        param_box = QVBoxLayout(param_widget)
        param_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        param_box.addWidget(UserBigLabel("Parameters"))
        param_list = QListWidget()
        param_box.addWidget(param_list)

        # Visualization Box
        visu_widget = UserNoInteractWidget()
        visu_box = QVBoxLayout(visu_widget)
        visu_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        visu_box.addWidget(UserBigLabel("Visualization"))
        visualization = VisualizationView(scene_class=VisualizationScene)
        visu_box.addWidget(visualization)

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
        add_cycle_button = QPushButton("Add Cycle")
        add_cycle_box.addWidget(add_cycle_button)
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

        ################################################################################################################
        ############################### Actions
        ################################################################################################################
        handler = MainPageHandler()

        def add_button_clicked():
            index = add_cycles_combobox.currentIndex()
            handler.add_cycle(index)
            update_cycle_list()

        def cycle_selected_clicked():
            row = cycles_list.currentRow()
            print(row)
            handler.set_active_cycle(row)
            active_cycle = handler.active_cycle
            update_params_list(active_cycle)
            visualization.update_visu(handler)


        def update_cycle_list():
            cycles_list.clear()
            active_program = handler.get_active_program()
            for cycle in active_program.cycle_array:
                cycles_list.addItem(cycle.name)

        def update_params_list(cycle):
            param_list.clear()
            para = cycle.params
            for key in para.keys():
                item = QListWidgetItem(param_list)
                widget = ParameterItemWidget(para[key][0], para[key][1])
                item.setSizeHint(widget.sizeHint())  # make sure the row fits
                param_list.addItem(item)
                param_list.setItemWidget(item, widget)
                widget.input.textChanged.connect(
                    lambda value, k=key: parameter_changed(k, value)
                )

        def parameter_changed(key, value):
            handler.update_parameter(key, value)
            visualization.update_visu(handler)

        ################################################################################################################
        ############################### Add functionality to Buttons etc.
        ################################################################################################################

        add_cycle_button.clicked.connect(add_button_clicked)
        cycles_list.itemClicked.connect(cycle_selected_clicked)

from PySide6.QtWidgets import QPushButton, QHBoxLayout, QWidget, QVBoxLayout

from layout_colorwidget import Color


class MainPage(QWidget):
    def __init__(self, switch_page):
        super().__init__()
        about_button = QPushButton("About Page")
        about_button.clicked.connect(lambda: switch_page(10))
        file_manager_button = QPushButton("File Manager")
        file_manager_button.clicked.connect(lambda: switch_page(1))
        # Top Bar
        top_bar_widget = QWidget()
        top_bar_widget.setFixedHeight(70)

        top_bar = QHBoxLayout(top_bar_widget)
        top_bar.addWidget(Color('blue'))

        #Middle (main part
        middle_widget = QWidget()

        middle = QHBoxLayout(middle_widget)
        middle.addWidget(Color('red'))
        middle.addWidget(Color('green'))
        middle.addWidget(Color('blue'))

        #bottom bar
        bottom_bar_widget = QWidget()
        bottom_bar_widget.setFixedHeight(100)

        bottom_bar = QHBoxLayout(bottom_bar_widget)
        bottom_bar.addWidget(about_button)
        bottom_bar.addWidget(file_manager_button)

    # Combine into a main vertical layout
        main_layout = QVBoxLayout()

        main_layout.addWidget(top_bar_widget)
        main_layout.addWidget(middle_widget)
        main_layout.addWidget(bottom_bar_widget)

        # Apply layout to the widget
        self.setLayout(main_layout)


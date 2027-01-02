import os

from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout

from Backend.i18n import tr
from Backend.postProcessor import FORMATS, ExportOptions, file_paths, write_files
from Frontend.colors import Colors
from Frontend.CustomElements.hintBar import HintBar
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.userWidgets import ParameterCheckboxWidget, ParameterChoiceWidget, ParameterItemWidget
from Frontend.recentPrograms import settings

# the choices of the last export, per format because each one stands for a machine
FORMAT_KEY = "export/format"
FOLDER_KEY = "export/folder"


class ExportDialog(QDialog):
    """
    Writes the program as G-code for a controller (Backend/postProcessor.py): the format, its options, what is wrong
    with the program for it, then the file. paths has the written files after exec() was accepted.
    """
    WIDTH = 460 # px

    def __init__(self, program, library, row = 0, parent = None):
        # row: the selected cycle, its operation is exported unless another one is chosen
        super().__init__(parent)
        self.program = program
        self.library = library
        self.paths = []
        self.setWindowTitle(tr("Export G-Code"))
        self.setStyleSheet(f"background-color: {Colors.background_panel};")
        self.setFixedWidth(self.WIDTH)

        # each operation is a file of its own, they need the part clamped again in between
        operations = program.operations()
        self.operation_row = ParameterChoiceWidget(tr("Operation"), [(program.label(rows.start), rows.start) for rows in operations],
                                                   program.operation(row).start)
        self.operation_row.input.setMinimumContentsLength(28)
        self.operation_row.setVisible(len(operations) > 1)
        saved = settings().value(FORMAT_KEY, FORMATS[0].key)
        self.format = next((cls for cls in FORMATS if cls.key == saved), FORMATS[0])
        self.format_row = ParameterChoiceWidget(tr("Format"), [(tr(cls.name), cls.key) for cls in FORMATS],
                                                self.format.key)
        self.format_row.input.setMinimumContentsLength(28)
        self.clearance_row = ParameterItemWidget(tr("Clearance Height"), 25.0)
        self.clearance_row.setToolTip(tr("Z in program coordinates above the stock and all clamps. The tool goes there "
                                         "at the start, before and after a tool change and at the end."))
        self.rpm_row = ParameterItemWidget(tr("Max. Spindle Speed"), 0)
        self.rpm_row.setToolTip(tr("RPM of the spindle of this machine. A cycle that needs more runs at this speed, with "
                                   "its feeds reduced by the same factor."))
        self.separate_row = ParameterCheckboxWidget(tr("One File per Tool"))
        self.separate_row.setToolTip(tr("A new file at every tool change, numbered in the order to run them."))
        self.description = self.text_label()
        self.messages = self.text_label()
        self.export_button = PushButton(tr("Export"))
        self.export_button.setDefault(True)
        cancel_button = PushButton(tr("Cancel"))
        for button in (self.export_button, cancel_button):
            button.setMinimumHeight(28)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        for widget in (self.operation_row, self.format_row, self.description, self.clearance_row, self.rpm_row, self.separate_row,
                       self.messages):
            layout.addWidget(widget)
        buttons = QHBoxLayout()
        buttons.addWidget(self.export_button)
        buttons.addWidget(cancel_button)
        layout.addLayout(buttons)

        self.operation_row.input.currentIndexChanged.connect(self.show_format)
        self.format_row.input.currentIndexChanged.connect(self.format_changed)
        self.clearance_row.input.textChanged.connect(self.update_messages)
        self.rpm_row.input.textChanged.connect(self.update_messages)
        self.export_button.clicked.connect(self.export)
        cancel_button.clicked.connect(self.reject)
        self.show_format()

    @staticmethod
    def text_label():
        label = QLabel()
        label.setWordWrap(True)
        label.setStyleSheet("font-weight: normal;")
        return label

    def format_changed(self, index):
        self.format = FORMATS[index]
        self.show_format()

    def row(self):
        # the stock of the operation to export
        return self.operation_row.input.currentData()

    def show_format(self):
        # the options as they were for the last export in this format
        cls = self.format
        self.problems = cls.problems(self.program, self.library, self.row())
        self.warnings = [] if self.problems else cls.warnings(self.program, self.library, self.row())
        self.description.setText(HintBar.to_html(cls.description))
        prefix = f"export/{cls.key}/"
        defaults = ExportOptions(max_rpm=round(self.library.limits().spindle[1]), separate=cls.default_separate)
        self.clearance_row.input.setText(f"{settings().value(prefix + 'clearance', defaults.clearance, type=float):g}")
        self.rpm_row.input.setText(str(settings().value(prefix + "max_rpm", defaults.max_rpm, type=int)))
        self.separate_row.input.setChecked(cls.separate_only
                                           or settings().value(prefix + "separate", defaults.separate, type=bool))
        self.separate_row.input.setEnabled(not cls.separate_only)
        for row in (self.clearance_row, self.rpm_row, self.separate_row):
            row.setVisible(cls.has_options)
        self.update_messages()

    def options(self):
        return ExportOptions(self.clearance_row.input.value(), int(self.rpm_row.input.value()),
                             self.separate_row.input.isChecked())

    def update_messages(self):
        problems = list(self.problems)
        if self.format.has_options:
            clearance_wrong = self.clearance_row.input.value() <= 0
            rpm_wrong = self.rpm_row.input.value() < 1
            self.clearance_row.set_error(clearance_wrong)
            self.rpm_row.set_error(rpm_wrong)
            if clearance_wrong:
                problems.append(tr("The Clearance Height must be above 0."))
            if rpm_wrong:
                problems.append(tr("The Max. Spindle Speed must be at least 1."))
        if problems:
            shown = problems[:4] + (["..."] if len(problems) > 4 else [])
            text = f'<span style="color: {Colors.error};">{HintBar.to_html(chr(10).join(shown))}</span>'
        else:
            datum = None if self.format.has_options else self.program.stock_at(self.row()).saved_datum()
            zero = (tr("The program uses the work zero the machine has when it starts.") if datum is None else
                    tr("The program loads the work zero saved on the machine as Datum {number}.").format(number=datum))
            text = HintBar.to_html("\n".join([zero + " " + tr("**Check the file before running it on a machine for the first time.**")]
                                             + self.warnings))
        self.messages.setText(text)
        self.export_button.setEnabled(not problems)
        # as high as its texts need, they have other lengths in every format
        self.setFixedHeight(self.layout().totalHeightForWidth(self.WIDTH))

    def export(self):
        cls, options = self.format, self.options()
        folder = settings().value(FOLDER_KEY, "")
        if not os.path.isdir(folder):
            folder = os.path.dirname(os.path.abspath(self.program.file_path))
        path, _ = QFileDialog.getSaveFileName(self, tr("Export G-Code"),
                                              os.path.join(folder, self.program.operation_name(self.row()) + cls.extension),
                                              f"{tr(cls.name)} (*{cls.extension});;" + tr("All Files (*)"))
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += cls.extension
        files = cls(self.program, self.library, options, self.row()).write()
        paths = file_paths(path, files)
        # the file dialog only asked about the name without number and tool
        existing = [os.path.basename(p) for p in paths if p != path and os.path.exists(p)]
        if existing and QMessageBox.question(self, tr("Export G-Code"), tr("Replace these files?") + "\n\n"
                                             + "\n".join(existing)) != QMessageBox.Yes:
            return
        try:
            write_files(paths, files, cls.newline)
        except OSError as error:
            QMessageBox.critical(self, tr("Export G-Code"),
                                 tr("Could not save {file}:\n{error}").format(file=path, error=error))
            return
        settings().setValue(FORMAT_KEY, cls.key)
        settings().setValue(FOLDER_KEY, os.path.dirname(path))
        if cls.has_options:
            prefix = f"export/{cls.key}/"
            settings().setValue(prefix + "clearance", options.clearance)
            settings().setValue(prefix + "max_rpm", options.max_rpm)
            settings().setValue(prefix + "separate", options.separate)
        self.paths = paths
        self.accept()

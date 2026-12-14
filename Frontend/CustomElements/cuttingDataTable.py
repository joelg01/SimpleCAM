from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

from Backend.expression import evaluate
from Backend.toolLibrary import CuttingData
from Backend.i18n import tr
from Frontend.colors import Colors, selected_item_style

# columns after the first one (the material or the cutter of a row): the values, what the machine calculates from
# them, the comment. key, header, editable
VALUE_COLUMNS = [(key, field[1].replace(tr("Feed per Tooth"), "fz").replace(tr("Cutting Speed"), "Vc"), True)
                 for key, field in CuttingData.fields.items()]
CALCULATED_COLUMNS = [("rpm", tr("RPM"), False), ("feed", tr("Feed"), False), ("feed_finish", tr("Finish Feed"), False),
                      ("feed_plunge", tr("Plunge Feed"), False)]
COLUMNS = VALUE_COLUMNS + CALCULATED_COLUMNS + [("comment", tr("Comment"), True)]


class CuttingDataTable(QTableWidget):
    """
    The cutting data of one cutter (a row per material) or of one material (a row per cutter). Values are edited in
    their cell and saved right away, simple calculations like 0.1/4 work. RPM and feeds are calculated like the Tool
    macro does on the machine.
    """
    keyFocused = Signal(str) # the column key of the selected cell, "" for the first column, to show its hint
    changed = Signal() # a value was edited (already in the library)
    rowSelected = Signal(int) # the row with the current cell, -1 for none

    def __init__(self, library):
        super().__init__(0, len(COLUMNS) + 1)
        self.library = library
        self.entries = [] # CuttingData per row
        self.by_material = True # rows are materials (of one cutter), else cutters (of one material)
        self._filling = False
        self.setHorizontalHeaderLabels([tr("Material")] + [header for _, header, _ in COLUMNS])
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setStretchLastSection(True) # the comment takes the rest of the width
        self.verticalHeader().setVisible(False)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
                             | QAbstractItemView.AnyKeyPressed)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.setStyleSheet(f"""
            QTableWidget {{ background-color: {Colors.background_panel}; gridline-color: {Colors.background_medium};
                            outline: 0; }}
            QTableWidget::item:selected {{ {selected_item_style()} }}
            QHeaderView::section {{ background-color: {Colors.background_button}; border: none; padding: 3px; }}
        """)
        self.itemChanged.connect(self.item_changed)
        self.currentCellChanged.connect(self.cell_changed)

    def show_entries(self, entries, by_material):
        # rows for the entries, labeled with their material (by_material) or their cutter
        self._filling = True
        self.entries = list(entries)
        self.by_material = by_material
        self.setHorizontalHeaderItem(0, QTableWidgetItem(tr("Material") if by_material else tr("Cutter")))
        self.setRowCount(len(self.entries))
        for row, entry in enumerate(self.entries):
            if by_material:
                label = entry.material
            else:
                cutter = self.library.cutter(entry.cutter)
                label = cutter.label() if cutter is not None else tr("cutter {id}").format(id=entry.cutter)
            first = QTableWidgetItem(label)
            first.setFlags(first.flags() & ~Qt.ItemIsEditable)
            self.setItem(row, 0, first)
            for column, (key, _, editable) in enumerate(COLUMNS, start=1):
                item = QTableWidgetItem()
                if not editable:
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    item.setForeground(QColor(Colors.text_disabled))
                self.setItem(row, column, item)
            self.fill_row(row)
        self._filling = False

    def fill_row(self, row):
        # the texts of a row from its entry, also the calculated values
        entry = self.entries[row]
        cutter = self.library.cutter(entry.cutter)
        calculated = dict(zip(("rpm", "feed", "feed_finish", "feed_plunge"),
                              self.library.calculated(cutter, entry) if cutter is not None else ("", "", "", "")))
        filling, self._filling = self._filling, True
        for column, (key, _, _) in enumerate(COLUMNS, start=1):
            if key == "comment":
                text = entry.comment
            elif key in calculated:
                text = str(calculated[key])
            else:
                text = f"{entry.values[key]:g}"
            self.item(row, column).setText(text)
        self._filling = filling

    def column_key(self, column):
        return COLUMNS[column - 1][0] if column > 0 else ""

    def item_changed(self, item):
        if self._filling:
            return
        row, key = item.row(), self.column_key(item.column())
        entry = self.entries[row]
        if key == "comment":
            entry.comment = item.text()
        else:
            value = evaluate(item.text()) # also a calculation like 0.1/4
            if value is not None and value >= 0:
                entry.values[key] = CuttingData.fields[key][2](value)
        self.fill_row(row) # the value as stored (or the old one for an invalid input) and the new RPM and feeds
        self.library.save()
        self.changed.emit()

    def cell_changed(self, row, column, previous_row, previous_column):
        self.keyFocused.emit(self.column_key(column) if row >= 0 else "")
        self.rowSelected.emit(row)

    def current_entry(self):
        row = self.currentRow()
        return self.entries[row] if 0 <= row < len(self.entries) else None

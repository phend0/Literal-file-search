import sys
import os
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLineEdit, QCheckBox, QListWidget,
    QListWidgetItem, QMessageBox, QFileDialog
)
from PyQt6.QtGui import QPixmap, QIcon
from PyQt6.QtCore import Qt, QThread, pyqtSignal


class SearchWorker(QThread):
    """Worker thread for performing file search."""
    file_found = pyqtSignal(str)
    finished = pyqtSignal()

    def __init__(self, root_dir, search_text, include_subfolders):
        super().__init__()
        self.root_dir = root_dir
        self.search_text = search_text
        self.include_subfolders = include_subfolders
        self._is_running = True

    def run(self):
        """Perform the search."""
        try:
            if self.include_subfolders:
                for dirpath, dirnames, filenames in os.walk(self.root_dir):
                    if not self._is_running:
                        break
                    for filename in filenames:
                        if not self._is_running:
                            break
                        # Literal substring match
                        if self.search_text in filename:
                            full_path = os.path.join(dirpath, filename)
                            self.file_found.emit(full_path)
            else:
                # Only top-level directory
                for entry in os.scandir(self.root_dir):
                    if not self._is_running:
                        break
                    if entry.is_file():
                        # Literal substring match
                        if self.search_text in entry.name:
                            self.file_found.emit(entry.path)
        except Exception as e:
            print(f"Search error: {e}")
        finally:
            self.finished.emit()

    def stop(self):
        """Stop the search."""
        self._is_running = False


class LiteralFileSearchApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Literal File Search Utility")
        self.setGeometry(100, 100, 800, 600)
        self.root_dir = ""
        self.search_worker = None
        self.init_ui()

    def init_ui(self):
        """Initialize the user interface."""
        main_layout = QVBoxLayout()

        # Search controls layout
        controls_layout = QHBoxLayout()

        self.browse_btn = QPushButton("Browse")
        self.browse_btn.clicked.connect(self.browse_folder)
        controls_layout.addWidget(self.browse_btn)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Enter literal search string")
        controls_layout.addWidget(self.search_input, stretch=2)

        self.subfolders_cb = QCheckBox("Include Subfolders")
        controls_layout.addWidget(self.subfolders_cb)

        self.search_btn = QPushButton("Search")
        self.search_btn.clicked.connect(self.start_search)
        controls_layout.addWidget(self.search_btn)

        main_layout.addLayout(controls_layout)

        # Results list
        self.results_list = QListWidget()
        self.results_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self.results_list.setIconSize(Qt.QSize(64, 64))  # Set thumbnail size
        main_layout.addWidget(self.results_list, stretch=1)

        # Delete button
        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.clicked.connect(self.delete_selected)
        main_layout.addWidget(self.delete_btn)

        self.setLayout(main_layout)

    def browse_folder(self):
        """Open folder selection dialog."""
        folder = QFileDialog.getExistingDirectory(self, "Select Root Directory")
        if folder:
            self.root_dir = folder
            # Truncate long paths for button display
            display_path = folder if len(folder) <= 50 else "..." + folder[-47:]
            self.browse_btn.setText(display_path)
            self.browse_btn.setToolTip(folder)  # Show full path on hover

    def start_search(self):
        """Start the search process."""
        if not self.root_dir:
            QMessageBox.warning(self, "Error", "Please select a root directory.")
            return

        search_text = self.search_input.text().strip()
        if not search_text:
            QMessageBox.warning(self, "Error", "Please enter a search string.")
            return

        include_subfolders = self.subfolders_cb.isChecked()

        # Clear previous results
        self.results_list.clear()

        # Disable UI during search
        self.set_ui_enabled(False)

        # Start worker thread
        self.search_worker = SearchWorker(self.root_dir, search_text, include_subfolders)
        self.search_worker.file_found.connect(self.add_result)
        self.search_worker.finished.connect(self.search_finished)
        self.search_worker.start()

    def set_ui_enabled(self, enabled):
        """Enable or disable UI controls during search."""
        self.browse_btn.setEnabled(enabled)
        self.search_input.setEnabled(enabled)
        self.subfolders_cb.setEnabled(enabled)
        self.search_btn.setEnabled(enabled)
        self.delete_btn.setEnabled(enabled)

    def add_result(self, file_path):
        """Add a file to the results list."""
        item = QListWidgetItem(file_path)
        item.setToolTip(file_path)  # Show full path on hover

        # Check if it's an image file
        ext = Path(file_path).suffix.lower()
        if ext in ['.jpg', '.jpeg', '.png', '.bmp', '.gif']:
            pixmap = QPixmap(file_path)
            if not pixmap.isNull():
                # Scale to thumbnail size while maintaining aspect ratio
                pixmap = pixmap.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                item.setIcon(QIcon(pixmap))

        self.results_list.addItem(item)

    def search_finished(self):
        """Called when search completes."""
        self.set_ui_enabled(True)
        self.search_worker = None
        QMessageBox.information(self, "Search Complete", "File search has finished.")

    def delete_selected(self):
        """Delete selected files after confirmation."""
        selected_items = self.results_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "No Selection", "Please select files to delete.")
            return

        # Confirm deletion
        reply = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to delete {len(selected_items)} selected file(s)?\nThis action cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            deleted_count = 0
            failed_count = 0
            for item in selected_items:
                file_path = item.text()
                try:
                    os.remove(file_path)
                    deleted_count += 1
                    # Remove from list
                    row = self.results_list.row(item)
                    self.results_list.takeItem(row)
                except Exception as e:
                    print(f"Failed to delete {file_path}: {e}")
                    failed_count += 1

            # Show result
            msg = f"Deleted {deleted_count} file(s)."
            if failed_count > 0:
                msg += f" Failed to delete {failed_count} file(s)."
            QMessageBox.information(self, "Deletion Complete", msg)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = LiteralFileSearchApp()
    window.show()
    sys.exit(app.exec())
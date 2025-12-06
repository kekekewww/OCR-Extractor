from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QApplication, QTextEdit, QMenu, QHBoxLayout
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QCursor, QAction
import opencc

class NotificationWindow(QWidget):
    closed = pyqtSignal()
    regenerate_signal = pyqtSignal(str)
    quit_app_signal = pyqtSignal()

    def __init__(self, text="Analysis Result", models=None):
        super().__init__()
        self.models = models or []
        self.original_text = text
        self.converter = opencc.OpenCC('s2t') # Simplified to Traditional
        
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose) # Optimize memory: Delete widget when closed
        
        self.layout = QVBoxLayout()
        self.setLayout(self.layout)
        
        # Styling
        self.setStyleSheet("""
            QWidget {
                background-color: #202020;
                color: #FFFFFF;
                border: 1px solid #404040;
                border-radius: 10px;
                font-family: 'Segoe UI', sans-serif;
            }
            QTextEdit {
                border: none;
                background-color: transparent;
                font-size: 14px;
                padding: 5px;
                selection-background-color: #0078D4;
                selection-color: white;
            }
            QPushButton {
                background-color: #0078D4;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 5px 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #0063B1;
            }
            QPushButton#secondary {
                background-color: #404040;
            }
            QPushButton#secondary:hover {
                background-color: #505050;
            }
            QPushButton#danger {
                background-color: #C42B1C;
            }
            QPushButton#danger:hover {
                background-color: #B00020;
            }
            QPushButton:checked {
                background-color: #0078D4;
                border: 2px solid #FFFFFF;
            }
        """)

        # Content (QTextEdit allows selection)
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setFrameStyle(0) # No frame
        self.layout.addWidget(self.text_edit)

        # Buttons Layout
        btn_layout = QHBoxLayout()
        self.layout.addLayout(btn_layout)

        # TC Toggle Button
        self.tc_toggle_btn = QPushButton("繁")
        self.tc_toggle_btn.setCheckable(True)
        self.tc_toggle_btn.setChecked(True) # Default to True
        self.tc_toggle_btn.setFixedWidth(40)
        self.tc_toggle_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.tc_toggle_btn.setToolTip("轉換為繁體中文")
        self.tc_toggle_btn.clicked.connect(self.update_display_text)
        btn_layout.addWidget(self.tc_toggle_btn)

        # Regenerate Button
        self.regen_btn = QPushButton("重新生成...")
        self.regen_btn.setObjectName("secondary")
        self.regen_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.regen_btn.clicked.connect(self.show_regen_menu)
        btn_layout.addWidget(self.regen_btn)

        # Copy Button
        self.copy_btn = QPushButton("複製並關閉")
        self.copy_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.copy_btn.clicked.connect(self.copy_and_close)
        btn_layout.addWidget(self.copy_btn)
        
        # Quit App Button
        self.quit_btn = QPushButton("關閉程式")
        self.quit_btn.setObjectName("danger")
        self.quit_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.quit_btn.clicked.connect(self.quit_app)
        btn_layout.addWidget(self.quit_btn)

        # Resize and Position
        self.resize(400, 200) # Wider for more buttons
        self.position_window()
        
        # Initial text update
        self.update_text(text)

    def update_text(self, text):
        self.original_text = text
        self.update_display_text()
        self.position_window()

    def update_display_text(self):
        if self.tc_toggle_btn.isChecked():
            converted_text = self.converter.convert(self.original_text)
            self.text_edit.setText(converted_text)
        else:
            self.text_edit.setText(self.original_text)

    def quit_app(self):
        self.close()
        self.quit_app_signal.emit()

    def show_regen_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #2D2D2D;
                border: 1px solid #404040;
                color: white;
            }
            QMenu::item {
                padding: 5px 20px;
            }
            QMenu::item:selected {
                background-color: #0078D4;
            }
        """)
        
        if not self.models:
            no_model = QAction("無可用模型", self)
            no_model.setEnabled(False)
            menu.addAction(no_model)
        else:
            for model in self.models:
                action = QAction(model, self)
                action.triggered.connect(lambda checked, m=model: self.regenerate_signal.emit(m))
                menu.addAction(action)
        
        menu.exec(QCursor.pos())

    def position_window(self):
        screen = QApplication.primaryScreen().availableGeometry()
        
        # Ensure window isn't too large for the screen
        max_height = screen.height() - 100
        if self.height() > max_height:
            self.resize(self.width(), max_height)
            
        x = screen.width() - self.width() - 20
        y = screen.height() - self.height() - 20
        
        # Ensure y is not negative (top of screen)
        if y < 0:
            y = 20
            
        self.move(x, y)

    def update_text(self, text):
        self.text_edit.setText(text)
        # self.adjustSize() # QTextEdit handles scroll, no need to auto-expand indefinitely, but we can resize if small
        # For better UX, let's keep the window size logic but maybe not auto-shrink too much
        self.position_window()

    def copy_and_close(self):
        clipboard = QApplication.clipboard()
        clipboard.setText(self.text_edit.toPlainText())
        self.close()
        self.closed.emit()

    # Draggable Window Logic
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_pos)
            event.accept()

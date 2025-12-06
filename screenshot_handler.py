from PyQt6.QtCore import QObject, pyqtSignal, QBuffer, QIODevice
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QImage
import io

class ClipboardMonitor(QObject):
    image_captured = pyqtSignal(bytes)

    def __init__(self):
        super().__init__()
        self.clipboard = QApplication.clipboard()
        self.clipboard.dataChanged.connect(self.on_clipboard_change)
        self.last_image_data = None

    def on_clipboard_change(self):
        mime_data = self.clipboard.mimeData()
        if mime_data.hasImage():
            image = self.clipboard.image()
            if not image.isNull():
                self.process_image(image)

    def process_image(self, image):
        # Convert QImage to bytes (PNG format)
        byte_array = QBuffer()
        byte_array.open(QIODevice.OpenModeFlag.ReadWrite)
        image.save(byte_array, "PNG")
        data = byte_array.data().data()
        
        # Simple check to avoid duplicate processing of the same image
        if data != self.last_image_data:
            self.last_image_data = data
            self.image_captured.emit(data)

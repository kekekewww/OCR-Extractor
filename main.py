import sys
import threading
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QInputDialog, QMessageBox
from PyQt6.QtGui import QIcon, QAction
from PyQt6.QtCore import QObject, pyqtSignal

from screenshot_handler import ClipboardMonitor
from ollama_client import OllamaClient
from ui_notification import NotificationWindow

class SystemTrayApp(QObject):
    analysis_finished = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)
        
        # Initialize Core Components
        self.ollama_client = OllamaClient()
        self.clipboard_monitor = ClipboardMonitor()
        self.current_model = "ministral-3:3b"
        self.notification_window = None
        
        # Check if Ollama is running
        self.check_ollama_connection()
        
        # Startup Model Selection
        self.prompt_for_model()
        
        # Setup System Tray
        self.tray_icon = QSystemTrayIcon(self.app)
        # Use a standard system icon for now, or a placeholder
        self.tray_icon.setIcon(self.app.style().standardIcon(self.app.style().StandardPixmap.SP_ComputerIcon))
        
        self.setup_menu()
        self.tray_icon.show()
        
        # Connect Signals
        self.clipboard_monitor.image_captured.connect(self.on_image_captured)
        self.analysis_finished.connect(self.on_analysis_finished)
        
        self.current_image_data = None # Store for regeneration
        
        print("Application started. Monitoring clipboard for images...")

    def check_ollama_connection(self):
        while not self.ollama_client.is_running():
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Icon.Critical)
            msg.setWindowTitle("Ollama 未啟動")
            msg.setText("無法連接到 Ollama 服務。")
            msg.setInformativeText("請確保 Ollama 已安裝並正在運行 (ollama serve)。\n\n點擊「重試」重新連接，或點擊「取消」退出程式。")
            msg.setStandardButtons(QMessageBox.StandardButton.Retry | QMessageBox.StandardButton.Cancel)
            ret = msg.exec()
            
            if ret == QMessageBox.StandardButton.Cancel:
                sys.exit()
            # If Retry, loop continues and checks again

    def prompt_for_model(self):
        # Get available models
        available_models = self.ollama_client.get_models()
        
        if not available_models:
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Icon.Warning)
            msg.setWindowTitle("未偵測到模型")
            msg.setText("未在 Ollama 中找到任何模型。")
            msg.setInformativeText(f"將使用預設模型: {self.current_model}")
            msg.exec()
            return

        # Find current model index for default selection
        current_index = 0
        if self.current_model in available_models:
            current_index = available_models.index(self.current_model)
            
        # Show dropdown list
        model, ok = QInputDialog.getItem(None, "選擇模型", "請選擇要使用的 Ollama 模型:", available_models, current_index, False)
        
        if ok and model:
            self.current_model = model
        # If cancel, keep default self.current_model

    def setup_menu(self):
        menu = QMenu()
        
        # Model Selection Submenu
        model_menu = menu.addMenu("選擇 Ollama 模型")
        self.populate_model_menu(model_menu)
        
        # Exit Action
        exit_action = QAction("離開", self)
        exit_action.triggered.connect(self.app.quit)
        menu.addAction(exit_action)
        
        self.tray_icon.setContextMenu(menu)

    def populate_model_menu(self, model_menu):
        models = self.ollama_client.get_models()
        if not models:
            no_model_action = QAction("未偵測到模型", self)
            no_model_action.setEnabled(False)
            model_menu.addAction(no_model_action)
            return

        for model in models:
            action = QAction(model, self)
            action.setCheckable(True)
            if model == self.current_model:
                action.setChecked(True)
            
            # Capture the model name in the lambda
            action.triggered.connect(lambda checked, m=model: self.change_model(m))
            model_menu.addAction(action)

    def change_model(self, model_name):
        self.current_model = model_name
        print(f"Model changed to: {self.current_model}")
        # Re-setup menu to update checkmarks
        self.setup_menu()

    def on_image_captured(self, image_data):
        print("Image captured! Analyzing...")
        
        # Explicitly clear previous memory before processing new image
        self.clear_memory()
        
        self.current_image_data = image_data # Store for regeneration
        
        # Show a temporary notification
        if self.notification_window:
            try:
                self.notification_window.close()
            except RuntimeError:
                pass
            self.notification_window = None
            import gc
            gc.collect() 
            
        # Pass available models to the window
        models = self.ollama_client.get_models()
        self.notification_window = NotificationWindow("正在分析圖片中...", models=models)
        self.notification_window.regenerate_signal.connect(self.on_regenerate)
        self.notification_window.quit_app_signal.connect(self.quit_app_handler) # Custom quit handler
        self.notification_window.closed.connect(self.clear_memory) # Clear on copy & close
        
        # Handle manual closing/destruction to clear reference
        self.notification_window.destroyed.connect(self.cleanup_window)
        
        self.notification_window.show()
        
        # Run analysis in a separate thread
        self.worker_thread = threading.Thread(target=self.run_analysis, args=(image_data, self.current_model))
        self.worker_thread.start()

    def clear_memory(self):
        """Clears the stored image data to free memory."""
        if self.current_image_data:
            self.current_image_data = None
            import gc
            gc.collect()
            print("Memory cleared: Image data released.")

    def quit_app_handler(self):
        """Clears memory and quits the application."""
        self.clear_memory()
        self.app.quit()

    def cleanup_window(self):
        """Called when the notification window is destroyed (closed)."""
        self.notification_window = None

    def on_regenerate(self, model_name):
        if self.current_image_data:
            print(f"Regenerating with model: {model_name}")
            self.current_model = model_name # Update current model preference too
            self.setup_menu() # Update tray menu checkmark
            
            if self.notification_window:
                try:
                    self.notification_window.update_text(f"正在使用 {model_name} 重新分析...")
                except RuntimeError:
                    pass
            
            self.worker_thread = threading.Thread(target=self.run_analysis, args=(self.current_image_data, model_name))
            self.worker_thread.start()

    def run_analysis(self, image_data, model):
        result = self.ollama_client.analyze_image(image_data, model=model)
        self.analysis_finished.emit(result)

    def on_analysis_finished(self, text):
        if self.notification_window:
            try:
                self.notification_window.update_text(text)
                self.notification_window.show()
                self.notification_window.activateWindow()
            except RuntimeError:
                # Window was closed/deleted during analysis
                print("Analysis finished but window was closed.")
                self.notification_window = None
            
            # Optional: Clear image data from memory if not needed for regeneration immediately?
            # But user might want to regenerate. 
            # We can keep it, it's just one image.
            pass


    def run(self):
        sys.exit(self.app.exec())

if __name__ == "__main__":
    app = SystemTrayApp()
    app.run()

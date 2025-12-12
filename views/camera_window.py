"""
Camera Window - Displays multiple camera feeds and camera settings
"""

from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QTabWidget, QLabel, QPushButton, QGroupBox, QFormLayout,
                             QCheckBox, QSpinBox, QComboBox, QMessageBox, QGridLayout, QScrollArea)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QImage, QPixmap, QPainter, QPen, QFont
import logging

# Try to import OpenCV, but don't fail if not available
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False


class CameraThread(QThread):
    """Thread for camera operations to prevent GUI freezing"""
    frame_ready = pyqtSignal(int, QImage)  # device_id, image
    error_occurred = pyqtSignal(int, str)  # device_id, error message
    
    def __init__(self, device_id, simulation_mode=True):
        super().__init__()
        self.device_id = device_id
        self.simulation_mode = simulation_mode
        self.running = False
        self.cap = None
        self.logger = logging.getLogger(__name__)
    
    def run(self):
        """Run camera capture loop"""
        self.running = True
        
        if self.simulation_mode:
            # Simulate camera frames
            try:
                import numpy as np
                from PIL import Image, ImageDraw, ImageFont
                use_pil = True
            except ImportError:
                use_pil = False
                self.logger.warning("PIL/numpy not available, using simple simulation")
            
            frame_count = 0
            while self.running:
                if use_pil:
                    width, height = 640, 480
                    img_array = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
                    pil_img = Image.fromarray(img_array)
                    draw = ImageDraw.Draw(pil_img)
                    try:
                        font = ImageFont.truetype("arial.ttf", 24)
                    except:
                        font = ImageFont.load_default()
                    draw.text((10, 10), f"Camera {self.device_id} - Frame {frame_count}", fill=(255, 255, 255), font=font)
                    qimage = QImage(pil_img.tobytes(), width, height, QImage.Format_RGB888)
                else:
                    width, height = 640, 480
                    qimage = QImage(width, height, QImage.Format_RGB32)
                    qimage.fill(Qt.darkGray)
                    painter = QPainter(qimage)
                    painter.setPen(QPen(Qt.white))
                    painter.setFont(QFont("Arial", 16))
                    painter.drawText(10, 30, f"Camera {self.device_id} - Frame {frame_count}")
                    painter.end()
                
                self.frame_ready.emit(self.device_id, qimage)
                frame_count += 1
                self.msleep(33)  # ~30 FPS
        else:
            # Real camera implementation
            if not CV2_AVAILABLE:
                self.error_occurred.emit(self.device_id, "OpenCV (cv2) not installed. Please install opencv-python for real camera support.")
                return
            
            try:
                self.cap = cv2.VideoCapture(self.device_id)
                if not self.cap.isOpened():
                    self.error_occurred.emit(self.device_id, f"Failed to open camera {self.device_id}")
                    return
                
                while self.running:
                    ret, frame = self.cap.read()
                    if not ret:
                        self.error_occurred.emit(self.device_id, f"Failed to read from camera {self.device_id}")
                        break
                    
                    # Convert BGR to RGB
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb_frame.shape
                    bytes_per_line = ch * w
                    qimage = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
                    
                    self.frame_ready.emit(self.device_id, qimage)
                    self.msleep(33)  # ~30 FPS
            except Exception as e:
                self.error_occurred.emit(self.device_id, f"Camera {self.device_id} error: {str(e)}")
            finally:
                if self.cap:
                    self.cap.release()
    
    def stop(self):
        """Stop camera capture"""
        self.running = False
        if self.cap:
            self.cap.release()
        self.wait()


class CameraViewTab(QWidget):
    """Tab showing multiple camera feeds"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.camera_threads = {}  # device_id -> CameraThread
        self.camera_labels = {}  # device_id -> QLabel
        self.init_ui()
        self.load_and_start_cameras()
    
    def init_ui(self):
        """Initialize UI"""
        layout = QVBoxLayout()
        
        # Scroll area for camera grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        self.grid_layout = QGridLayout()
        scroll_widget.setLayout(self.grid_layout)
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll)
        
        # Control buttons
        button_layout = QHBoxLayout()
        
        self.start_btn = QPushButton("Start All Cameras")
        self.start_btn.clicked.connect(self.start_all_cameras)
        button_layout.addWidget(self.start_btn)
        
        self.stop_btn = QPushButton("Stop All Cameras")
        self.stop_btn.clicked.connect(self.stop_all_cameras)
        button_layout.addWidget(self.stop_btn)
        
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.refresh_cameras)
        button_layout.addWidget(self.refresh_btn)
        
        button_layout.addStretch()
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def load_and_start_cameras(self):
        """Load camera settings and start cameras"""
        from models.settings import SettingsManager
        settings_manager = SettingsManager()
        settings = settings_manager.get_settings()
        
        # Parse device IDs from settings
        device_ids = []
        if settings.camera_device_ids:
            try:
                device_ids = [int(x.strip()) for x in settings.camera_device_ids.split(',') if x.strip().isdigit()]
            except:
                device_ids = [0, 1, 2]  # Default to 3 cameras
        
        # Create camera displays
        self.create_camera_displays(device_ids, settings.camera_simulation)
    
    def create_camera_displays(self, device_ids, simulation_mode):
        """Create camera display labels in grid"""
        # Clear existing
        self.stop_all_cameras()
        for label in self.camera_labels.values():
            self.grid_layout.removeWidget(label)
            label.deleteLater()
        self.camera_labels.clear()
        
        # Create grid (2 columns)
        cols = 2
        for idx, device_id in enumerate(device_ids):
            row = idx // cols
            col = idx % cols
            
            # Create label for camera feed
            label = QLabel("NO feed")
            label.setAlignment(Qt.AlignCenter)
            label.setMinimumSize(320, 240)
            label.setStyleSheet("background-color: black; color: white; border: 2px solid gray;")
            label.setScaledContents(False)
            
            # Add camera ID label above
            id_label = QLabel(f"Camera {device_id}")
            id_label.setAlignment(Qt.AlignCenter)
            id_label.setStyleSheet("font-weight: bold; font-size: 12px;")
            
            # Add to grid
            self.grid_layout.addWidget(id_label, row * 2, col)
            self.grid_layout.addWidget(label, row * 2 + 1, col)
            
            self.camera_labels[device_id] = label
        
        # Start cameras
        self.start_all_cameras()
    
    def start_all_cameras(self):
        """Start all camera threads"""
        from models.settings import SettingsManager
        settings_manager = SettingsManager()
        settings = settings_manager.get_settings()
        
        for device_id in self.camera_labels.keys():
            if device_id in self.camera_threads and self.camera_threads[device_id].isRunning():
                continue
            
            thread = CameraThread(device_id, settings.camera_simulation)
            # Use a closure to properly capture device_id
            def make_frame_handler(did):
                return lambda did_arg, img: self.update_frame(did, img)
            def make_error_handler(did):
                return lambda did_arg, msg: self.on_error(did, msg)
            thread.frame_ready.connect(make_frame_handler(device_id))
            thread.error_occurred.connect(make_error_handler(device_id))
            thread.start()
            self.camera_threads[device_id] = thread
        
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
    
    def stop_all_cameras(self):
        """Stop all camera threads"""
        for device_id, thread in list(self.camera_threads.items()):
            thread.stop()
            if device_id in self.camera_labels:
                self.camera_labels[device_id].setText("NO feed")
                self.camera_labels[device_id].setPixmap(QPixmap())
        self.camera_threads.clear()
        
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
    
    def refresh_cameras(self):
        """Refresh camera list"""
        self.load_and_start_cameras()
    
    def update_frame(self, device_id: int, image: QImage):
        """Update camera frame display"""
        if device_id not in self.camera_labels:
            return
        
        label = self.camera_labels[device_id]
        pixmap = QPixmap.fromImage(image)
        scaled_pixmap = pixmap.scaled(
            label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        label.setPixmap(scaled_pixmap)
    
    def on_error(self, device_id: int, error_msg: str):
        """Handle camera error"""
        if device_id in self.camera_labels:
            self.camera_labels[device_id].setText(f"NO feed\n{error_msg}")
            self.camera_labels[device_id].setPixmap(QPixmap())
        logger = logging.getLogger(__name__)
        logger.error(f"Camera {device_id} error: {error_msg}")


class CameraSettingsTab(QWidget):
    """Tab for camera settings"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.camera_checkboxes = {}
        self.init_ui()
        self.load_settings()
    
    def init_ui(self):
        """Initialize UI"""
        layout = QVBoxLayout()
        
        settings_group = QGroupBox("Camera Settings")
        form_layout = QFormLayout()
        
        # Camera enabled
        self.enabled_checkbox = QCheckBox()
        form_layout.addRow("Camera Enabled:", self.enabled_checkbox)
        
        # Simulation mode
        self.simulation_checkbox = QCheckBox()
        form_layout.addRow("Simulation Mode:", self.simulation_checkbox)
        
        # Camera selection (checkboxes for each camera)
        camera_select_group = QGroupBox("Select Cameras to Display")
        camera_select_layout = QVBoxLayout()
        
        # Create checkboxes for cameras 0-9
        for i in range(10):
            checkbox = QCheckBox(f"Camera {i}")
            self.camera_checkboxes[i] = checkbox
            camera_select_layout.addWidget(checkbox)
        
        camera_select_group.setLayout(camera_select_layout)
        form_layout.addRow("", camera_select_group)
        
        settings_group.setLayout(form_layout)
        layout.addWidget(settings_group)
        
        # Save button
        save_btn = QPushButton("Save Settings")
        save_btn.clicked.connect(self.save_settings)
        layout.addWidget(save_btn)
        
        layout.addStretch()
        self.setLayout(layout)
    
    def load_settings(self):
        """Load settings from config"""
        from models.settings import SettingsManager
        settings_manager = SettingsManager()
        settings = settings_manager.get_settings()
        
        self.enabled_checkbox.setChecked(settings.camera_enabled)
        self.simulation_checkbox.setChecked(settings.camera_simulation)
        
        # Parse device IDs and check corresponding checkboxes
        device_ids = []
        if settings.camera_device_ids:
            try:
                device_ids = [int(x.strip()) for x in settings.camera_device_ids.split(',') if x.strip().isdigit()]
            except:
                device_ids = [0, 1, 2]
        
        for device_id, checkbox in self.camera_checkboxes.items():
            checkbox.setChecked(device_id in device_ids)
    
    def save_settings(self):
        """Save settings to config"""
        from models.settings import SettingsManager
        settings_manager = SettingsManager()
        settings = settings_manager.get_settings()
        
        settings.camera_enabled = self.enabled_checkbox.isChecked()
        settings.camera_simulation = self.simulation_checkbox.isChecked()
        
        # Get selected camera IDs
        selected_ids = [did for did, cb in self.camera_checkboxes.items() if cb.isChecked()]
        settings.camera_device_ids = ','.join(map(str, selected_ids)) if selected_ids else ''
        
        settings_manager.save()
        QMessageBox.information(self, "Settings Saved", 
                               f"Camera settings saved. Selected cameras: {settings.camera_device_ids}\n"
                               "Please refresh the camera view to see changes.")


class CameraWindow(QMainWindow):
    """Main camera window with camera view and settings tabs"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Camera Window")
        self.setMinimumSize(1000, 700)
        
        self.init_ui()
    
    def init_ui(self):
        """Initialize UI"""
        # Create tab widget
        tab_widget = QTabWidget()
        
        # Camera View Tab
        self.camera_view_tab = CameraViewTab()
        tab_widget.addTab(self.camera_view_tab, "Camera View")
        
        # Camera Settings Tab
        self.camera_settings_tab = CameraSettingsTab()
        tab_widget.addTab(self.camera_settings_tab, "Camera Settings")
        
        self.setCentralWidget(tab_widget)
    
    def closeEvent(self, event):
        """Handle window close - stop all cameras"""
        if hasattr(self, 'camera_view_tab'):
            self.camera_view_tab.stop_all_cameras()
        event.accept()

"""
Camera Window - Three-camera viewer with rotation, exposure, and pan/tilt controls
Converted from tkinter to PyQt5
"""

import os
import sys
import time
import threading
import io
import warnings
import configparser
import numpy as np
from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QTabWidget, QLabel, QPushButton, QGroupBox, QFormLayout,
                             QCheckBox, QSpinBox, QComboBox, QMessageBox, QGridLayout, 
                             QScrollArea, QSlider, QLineEdit, QFrame)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QMutex, QMutexLocker
from PyQt5.QtGui import QImage, QPixmap, QPainter, QPen, QFont
import logging

# Try to import OpenCV
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

# Configuration
CAPTURE_WIDTH = 1920
CAPTURE_HEIGHT = 1080
CAPTURE_FPS = 30
CONFIG_FILE = "config.ini"

# Suppress OpenCV warnings
if CV2_AVAILABLE:
    os.environ['OPENCV_LOG_LEVEL'] = 'SILENT'
    cv2.setLogLevel(0)

logger = logging.getLogger(__name__)


# ===============================
# Camera Detection
# ===============================

def detect_available_cameras(max_cameras=10):
    """Detect all available cameras."""
    if not CV2_AVAILABLE:
        logger.warning("OpenCV not available - cameras cannot be detected")
        return []
    
    original_stderr = sys.stderr
    sys.stderr = io.StringIO()
    
    available = []
    consecutive_failures = 0
    
    try:
        for i in range(max_cameras):
            cap = None
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
                    if not cap.isOpened():
                        if cap:
                            cap.release()
                        cap = cv2.VideoCapture(i)
                
                if cap and cap.isOpened():
                    ret, _ = cap.read()
                    if ret:
                        name = f"Laptop Camera (Index {i})" if i == 0 else f"USB Camera {i} (Index {i})"
                        available.append((i, name))
                        consecutive_failures = 0
                    else:
                        consecutive_failures += 1
                else:
                    consecutive_failures += 1
                    
                if consecutive_failures >= 3 and len(available) > 0:
                    break
            except Exception:
                consecutive_failures += 1
            finally:
                if cap:
                    try:
                        cap.release()
                    except:
                        pass
    finally:
        sys.stderr = original_stderr
    
    logger.info(f"Camera detection complete: Found {len(available)} cameras: {[f'Index {idx} ({name})' for idx, name in available]}")
    return available


# ===============================
# Camera Stream Thread
# ===============================

class CameraStream(QThread):
    """Background thread to grab frames from camera."""
    frame_ready = pyqtSignal(np.ndarray)  # Emit frame as numpy array
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.mutex = QMutex()
        self.cap = None
        self.frame = None
        self.running = False
        self.camera_index = -1
        self.exposure_value = -6.0
        logger.debug(f"CameraStream initialized")
    
    def open(self, index):
        """Open camera by index."""
        self.close()
        
        if not CV2_AVAILABLE:
            logger.error("OpenCV not available")
            return False
        
        if index < 0:
            logger.warning(f"Invalid camera index: {index}")
            return False
        
        original_stderr = sys.stderr
        sys.stderr = io.StringIO()
        
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    cap = cv2.VideoCapture(index)
                
                if not cap.isOpened():
                    raise RuntimeError(f"Cannot open camera index {index}")
                
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAPTURE_WIDTH)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAPTURE_HEIGHT)
                cap.set(cv2.CAP_PROP_FPS, CAPTURE_FPS)
                cap.set(cv2.CAP_PROP_EXPOSURE, self.exposure_value)
                
                with QMutexLocker(self.mutex):
                    self.cap = cap
                    self.frame = None
                    self.camera_index = index
                
                self.running = True
                self.start()
                return True
        except Exception as e:
            logger.error(f"Failed to open camera {index}: {e}")
            return False
        finally:
            sys.stderr = original_stderr
    
    def run(self):
        """Capture loop."""
        logger.info(f"Camera stream thread started for camera {self.camera_index}")
        frame_count = 0
        while self.running:
            with QMutexLocker(self.mutex):
                cap = self.cap
            
            if cap is None:
                self.msleep(50)
                continue
            
            try:
                ok, frame = cap.read()
                if ok and frame is not None:
                    with QMutexLocker(self.mutex):
                        self.frame = frame.copy()
                    # Emit frame signal for real-time updates via signal/slot
                    self.frame_ready.emit(frame.copy())
                    frame_count += 1
                    if frame_count % 100 == 0:  # Log every 100 frames
                        logger.debug(f"Camera {self.camera_index}: {frame_count} frames captured")
                else:
                    # Camera might have disconnected or frame read failed
                    logger.warning(f"Camera {self.camera_index}: Failed to read frame (ok={ok})")
                    self.msleep(10)
            except Exception as e:
                logger.error(f"Error reading frame from camera {self.camera_index}: {e}")
                self.msleep(50)
    
    def get_frame(self):
        """Get latest frame."""
        with QMutexLocker(self.mutex):
            if self.frame is None:
                return None
            try:
                return self.frame.copy()
            except Exception as e:
                logger.error(f"Error copying frame from camera {self.camera_index}: {e}")
                return None
    
    def set_exposure(self, value):
        """Set exposure."""
        with QMutexLocker(self.mutex):
            self.exposure_value = float(value)
            if self.cap is not None:
                self.cap.set(cv2.CAP_PROP_EXPOSURE, self.exposure_value)
    
    def close(self):
        """Close camera."""
        self.running = False
        self.wait(500)  # Wait up to 500ms for thread to finish
        
        with QMutexLocker(self.mutex):
            if self.cap is not None:
                try:
                    self.cap.release()
                except:
                    pass
            self.cap = None
            self.frame = None
            self.camera_index = -1


# ===============================
# Utility functions
# ===============================

def rotate_frame(frame, angle_deg):
    """Rotate frame by angle (degrees)."""
    if abs(angle_deg) < 0.01:
        return frame
    h, w = frame.shape[:2]
    center = (w // 2, h // 2)
    rot_mat = cv2.getRotationMatrix2D(center, angle_deg, 1.0)
    return cv2.warpAffine(frame, rot_mat, (w, h), flags=cv2.INTER_LINEAR)

def create_placeholder_frame(width, height):
    """Create placeholder frame for disconnected cameras."""
    black_frame = np.zeros((height, width, 3), dtype=np.uint8)
    cv2.putText(black_frame, "Camera Not Connected", 
                (width // 2 - 150, height // 2), 
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
    return black_frame


# ===============================
# Camera Tile Widget
# ===============================

class CameraTile(QFrame):
    """One camera view tile with controls."""
    
    def __init__(self, parent, slot_name: str, stream: CameraStream):
        super().__init__(parent)
        self.setFrameStyle(QFrame.Box)
        self.setLineWidth(2)
        self.stream = stream
        self.slot_name = slot_name
        self.angle_deg = 0.0
        self.placeholder_frame = None
        
        # Set size policy to ensure equal sizing
        from PyQt5.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        # Connect stream signal
        self.stream.frame_ready.connect(self.on_frame_received)
        
        self.init_ui()
        
        # Show placeholder initially
        self.update_frame(None)
        
        logger.debug(f"CameraTile initialized for {slot_name}")
    
    def init_ui(self):
        """Initialize UI"""
        layout = QVBoxLayout()
        layout.setSpacing(8)
        
        # Title
        title_label = QLabel(self.slot_name)
        title_label.setFont(QFont("Helvetica", 12, QFont.Bold))
        layout.addWidget(title_label)
        
        # Video label - fills the available space with equal sizing
        self.video_label = QLabel()
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setMinimumSize(400, 300)
        self.video_label.setStyleSheet("background-color: black; border: 2px solid gray;")
        self.video_label.setScaledContents(False)  # We'll handle scaling manually
        # Use size policy to ensure equal sizing
        from PyQt5.QtWidgets import QSizePolicy
        self.video_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout.addWidget(self.video_label, 1)  # Stretch factor 1 to fill space
        
        # Exposure slider
        exposure_frame = QFrame()
        exposure_layout = QHBoxLayout()
        exposure_layout.setContentsMargins(0, 0, 0, 0)
        
        exposure_label = QLabel("Exposure:")
        exposure_layout.addWidget(exposure_label)
        
        self.exposure_slider = QSlider(Qt.Horizontal)
        self.exposure_slider.setMinimum(-130)  # -13.0
        self.exposure_slider.setMaximum(-10)    # -1.0
        self.exposure_slider.setValue(int(self.stream.exposure_value * 10))
        self.exposure_slider.valueChanged.connect(self._on_exposure_slider)
        exposure_layout.addWidget(self.exposure_slider, 1)
        
        self.exposure_value_label = QLabel(f"{self.stream.exposure_value:.2f}")
        self.exposure_value_label.setMinimumWidth(60)
        exposure_layout.addWidget(self.exposure_value_label)
        
        exposure_frame.setLayout(exposure_layout)
        layout.addWidget(exposure_frame)
        
        self.setLayout(layout)
    
    def _on_exposure_slider(self, value):
        """Handle exposure slider."""
        exposure_val = value / 10.0
        self.stream.set_exposure(exposure_val)
        self.exposure_value_label.setText(f"{exposure_val:.2f}")
    
    def on_frame_received(self, frame):
        """Handle frame from stream."""
        # Update frame immediately when received via signal
        if frame is not None:
            self.update_frame(frame)
    
    def set_angle(self, angle_deg: float):
        """Set rotation angle."""
        self.angle_deg = angle_deg
    
    def get_angle(self) -> float:
        return self.angle_deg
    
    def update_frame(self, frame=None):
        """Update video frame."""
        if frame is None:
            frame = self.stream.get_frame()
        
        # Check if camera is connected (has valid frame or stream is running)
        if frame is None:
            # Show placeholder if camera not connected or no frame available
            if self.placeholder_frame is None:
                self.placeholder_frame = create_placeholder_frame(640, 480)
            frame = self.placeholder_frame
        else:
            # Apply rotation if needed
            if abs(self.angle_deg) > 0.01:
                frame = rotate_frame(frame, self.angle_deg)
        
        # Convert to QPixmap
        try:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_frame.shape
            bytes_per_line = ch * w
            qimage = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
            
            # Scale to fit label while maintaining aspect ratio
            pixmap = QPixmap.fromImage(qimage)
            label_size = self.video_label.size()
            
            # Calculate scaled size maintaining aspect ratio
            pixmap_size = pixmap.size()
            if not pixmap_size.isEmpty() and not label_size.isEmpty():
                scaled_pixmap = pixmap.scaled(
                    label_size,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                self.video_label.setPixmap(scaled_pixmap)
            else:
                # If label size is not available yet, just set the pixmap
                self.video_label.setPixmap(pixmap)
        except Exception as e:
            logger.error(f"Error updating frame for {self.slot_name}: {e}")
            # Show placeholder on error
            if self.placeholder_frame is None:
                self.placeholder_frame = create_placeholder_frame(640, 480)
            try:
                rgb_frame = cv2.cvtColor(self.placeholder_frame, cv2.COLOR_BGR2RGB)
                h, w, ch = rgb_frame.shape
                bytes_per_line = ch * w
                qimage = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
                self.video_label.setPixmap(QPixmap.fromImage(qimage))
            except:
                pass


# ===============================
# Camera View Tab
# ===============================

class CameraViewTab(QWidget):
    """Tab showing three camera feeds."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.streams = {
            "Cam 1": CameraStream(self),
            "Cam 2": CameraStream(self),
            "Cam 3": CameraStream(self)
        }
        self.tiles = {}
        self.camera_indices = {"Cam 1": -1, "Cam 2": -1, "Cam 3": -1}
        self.available_cameras = []
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_all_frames)
        
        self.init_ui()
        # Start timer first to ensure frames are updated regularly
        self.update_timer.start(33)  # ~30 FPS (33ms = ~30fps)
        # Automatically detect and open cameras when window opens (same as refresh button)
        # Use QTimer to ensure UI is fully initialized before connecting
        QTimer.singleShot(300, self.detect_and_open_cameras)
    
    def _load_camera_indices(self):
        """Load camera indices from config file."""
        indices = {}
        
        if not os.path.exists(CONFIG_FILE):
            return indices
        
        try:
            config = configparser.ConfigParser()
            config.read(CONFIG_FILE)
            
            if config.has_section('cameras'):
                for slot in ["Cam 1", "Cam 2", "Cam 3"]:
                    key = slot.lower().replace(" ", "_")
                    if config.has_option('cameras', key):
                        try:
                            idx = config.getint('cameras', key)
                            indices[slot] = idx
                        except ValueError:
                            pass
        except Exception as e:
            logger.error(f"Error loading camera indices: {e}")
        
        return indices
    
    def _save_camera_indices(self):
        """Save camera indices to config file."""
        config = configparser.ConfigParser()
        
        if os.path.exists(CONFIG_FILE):
            config.read(CONFIG_FILE)
        
        if not config.has_section('cameras'):
            config.add_section('cameras')
        
        for slot in ["Cam 1", "Cam 2", "Cam 3"]:
            idx = self.camera_indices.get(slot, -1)
            key = slot.lower().replace(" ", "_")
            config.set('cameras', key, str(idx))
        
        try:
            with open(CONFIG_FILE, 'w') as f:
                config.write(f)
        except Exception as e:
            logger.error(f"Error saving camera indices: {e}")
    
    def init_ui(self):
        """Initialize UI"""
        layout = QVBoxLayout()
        layout.setSpacing(8)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Grid for cameras - first row: Cam 1 & Cam 2, second row: Cam 3 centered
        grid = QWidget()
        grid_layout = QGridLayout()
        grid_layout.setSpacing(8)
        grid_layout.setContentsMargins(5, 5, 5, 5)
        
        # Create all three camera tiles with equal size policies
        self.tile1 = CameraTile(self, "Cam 1", self.streams["Cam 1"])
        self.tile2 = CameraTile(self, "Cam 2", self.streams["Cam 2"])
        self.tile3 = CameraTile(self, "Cam 3", self.streams["Cam 3"])
        
        # First row: Cam 1 and Cam 2 side by side with equal sizing
        grid_layout.addWidget(self.tile1, 0, 0, 1, 1)
        grid_layout.addWidget(self.tile2, 0, 1, 1, 1)
        
        # Second row: Cam 3 centered, same size as Cam 1 and Cam 2
        # Create a container to center Cam 3 while constraining its width to match Cam 1/Cam 2
        cam3_wrapper = QWidget()
        cam3_wrapper_layout = QHBoxLayout()
        cam3_wrapper_layout.setContentsMargins(0, 0, 0, 0)
        cam3_wrapper_layout.setSpacing(0)
        cam3_wrapper_layout.addStretch()
        cam3_wrapper_layout.addWidget(self.tile3, 0)  # No stretch - size to content
        cam3_wrapper_layout.addStretch()
        cam3_wrapper.setLayout(cam3_wrapper_layout)
        grid_layout.addWidget(cam3_wrapper, 1, 0, 1, 2)
        
        # Set equal column stretch for both columns
        grid_layout.setColumnStretch(0, 1)
        grid_layout.setColumnStretch(1, 1)
        
        # Set equal row stretch for both rows
        grid_layout.setRowStretch(0, 1)
        grid_layout.setRowStretch(1, 1)
        
        # Set equal size policies and constraints for all tiles
        from PyQt5.QtWidgets import QSizePolicy
        # Create consistent size policy for all cameras
        size_policy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        size_policy.setHorizontalStretch(1)
        size_policy.setVerticalStretch(1)
        
        for tile in [self.tile1, self.tile2, self.tile3]:
            tile.setSizePolicy(size_policy)
            tile.setMinimumSize(400, 300)
        
        # Store reference to tiles
        self.tiles = {"Cam 1": self.tile1, "Cam 2": self.tile2, "Cam 3": self.tile3}
        
        # Store grid reference for resize handling
        self.camera_grid = grid
        
        grid.setLayout(grid_layout)
        layout.addWidget(grid, 1)
        self.setLayout(layout)
        
        # Install event filter on grid to maintain equal sizing
        self.camera_grid.installEventFilter(self)
    
    def eventFilter(self, obj, event):
        """Event filter to maintain equal camera sizes"""
        from PyQt5.QtCore import QEvent
        if obj == self.camera_grid and event.type() == QEvent.Resize:
            # Ensure all cameras maintain equal sizes
            if hasattr(self, 'tile1') and hasattr(self, 'tile2') and hasattr(self, 'tile3'):
                # Get the width of Cam 1 (or Cam 2 if Cam 1 is not visible)
                reference_width = self.tile1.width()
                if reference_width <= 0:
                    reference_width = self.tile2.width()
                
                if reference_width > 0:
                    # Constrain Cam 3 to match the reference width
                    # This ensures all three cameras stay the same size
                    self.tile3.setMaximumWidth(reference_width)
        return super().eventFilter(obj, event)
    
    def detect_and_open_cameras(self):
        """Detect and open cameras - same logic as refresh button."""
        logger.info("=" * 60)
        logger.info("AUTOMATIC CAMERA DETECTION AND CONNECTION")
        logger.info("=" * 60)
        
        # Check if camera is enabled in config
        camera_enabled = True
        try:
            config = configparser.ConfigParser()
            if os.path.exists(CONFIG_FILE):
                config.read(CONFIG_FILE)
                if config.has_section('Camera'):
                    camera_enabled = config.getboolean('Camera', 'enabled', fallback=True)
                    if not camera_enabled:
                        logger.warning("Camera is disabled in config.ini. Enable it in Settings tab.")
                        return
        except Exception as e:
            logger.warning(f"Could not check camera enabled setting: {e}. Proceeding anyway.")
        
        # Detect available cameras
        logger.info("Detecting available cameras...")
        self.available_cameras = detect_available_cameras()
        
        if not self.available_cameras:
            logger.warning("No cameras detected. All slots will show 'Camera Not Connected'")
            self.camera_indices = {"Cam 1": -1, "Cam 2": -1, "Cam 3": -1}
            self._save_camera_indices()
            return
        
        logger.info(f"Found {len(self.available_cameras)} camera(s): {[f'Index {idx} ({name})' for idx, name in self.available_cameras]}")
        
        # Load saved camera indices from config (if any)
        saved_indices = self._load_camera_indices()
        logger.info(f"Loaded saved camera indices from config: {saved_indices}")
        
        # Assign cameras to slots based on availability (matching Tkinter logic)
        # First try to use saved indices if they're still valid
        used_indices = set()
        self.camera_indices = {"Cam 1": -1, "Cam 2": -1, "Cam 3": -1}
        available_indices = [idx for idx, _ in self.available_cameras]
        
        # Try to restore saved assignments if cameras are still available
        for slot in ["Cam 1", "Cam 2", "Cam 3"]:
            saved_idx = saved_indices.get(slot, -1)
            if saved_idx >= 0 and saved_idx in available_indices and saved_idx not in used_indices:
                self.camera_indices[slot] = saved_idx
                used_indices.add(saved_idx)
                logger.info(f"Restored saved camera {saved_idx} to {slot}")
        
        # Then assign remaining available cameras to empty slots
        if len(self.available_cameras) >= 3:
            # Three or more cameras: assign one to each slot
            for slot in ["Cam 1", "Cam 2", "Cam 3"]:
                if self.camera_indices[slot] == -1:  # Slot not yet assigned
                    for idx, _ in self.available_cameras:
                        if idx not in used_indices:
                            self.camera_indices[slot] = idx
                            used_indices.add(idx)
                            logger.info(f"Assigned camera {idx} to {slot}")
                            break
            logger.info(f"Found 3+ cameras: Assigned to all slots")
        elif len(self.available_cameras) == 2:
            # Two cameras: assign to Cam 1 and Cam 2, leave Cam 3 unassigned
            for slot in ["Cam 1", "Cam 2"]:
                if self.camera_indices[slot] == -1:  # Slot not yet assigned
                    for idx, _ in self.available_cameras:
                        if idx not in used_indices:
                            self.camera_indices[slot] = idx
                            used_indices.add(idx)
                            logger.info(f"Assigned camera {idx} to {slot}")
                            break
            if self.camera_indices["Cam 3"] == -1:
                self.camera_indices["Cam 3"] = -1  # Ensure Cam 3 is -1
            logger.info(f"Found 2 cameras: Assigned to Cam 1 and Cam 2")
        elif len(self.available_cameras) == 1:
            # One camera: assign only to Cam 1, leave Cam 2 and Cam 3 unassigned
            if self.camera_indices["Cam 1"] == -1:  # Not already assigned from saved config
                idx = self.available_cameras[0][0]
                if idx not in used_indices:
                    self.camera_indices["Cam 1"] = idx
                    used_indices.add(idx)
                    logger.info(f"Assigned camera {idx} to Cam 1")
            if self.camera_indices["Cam 2"] == -1:
                self.camera_indices["Cam 2"] = -1  # Ensure Cam 2 is -1
            if self.camera_indices["Cam 3"] == -1:
                self.camera_indices["Cam 3"] = -1  # Ensure Cam 3 is -1
            logger.info(f"Found 1 camera: Assigned to Cam 1 only")
        
        # Save camera indices to config
        self._save_camera_indices()
        logger.info(f"Final camera assignments: {self.camera_indices}")
        
        # Open cameras (will show "Camera Not Connected" for indices == -1)
        self.open_cameras()
    
    def open_cameras(self):
        """Open cameras."""
        logger.info("=" * 60)
        logger.info("OPENING CAMERAS")
        logger.info("=" * 60)
        for slot in ["Cam 1", "Cam 2", "Cam 3"]:
            idx = self.camera_indices[slot]
            if idx < 0:
                logger.info(f"{slot}: No camera assigned (index = -1) - will show placeholder")
                continue
            try:
                logger.info(f"Attempting to open camera index {idx} for {slot}...")
                # Close any existing connection first
                self.streams[slot].close()
                # Small delay to ensure camera is released
                import time
                time.sleep(0.1)
                
                success = self.streams[slot].open(idx)
                if success:
                    logger.info(f"✓ SUCCESS: Camera {idx} opened for {slot}")
                    # Verify stream is actually running
                    if self.streams[slot].running:
                        logger.info(f"✓ Stream is running for {slot}")
                    else:
                        logger.warning(f"✗ Stream is NOT running for {slot} despite open() returning True")
                else:
                    logger.error(f"✗ FAILED: open() returned False for camera {idx} in {slot}")
            except Exception as e:
                logger.error(f"✗ EXCEPTION opening camera {idx} for {slot}: {e}")
                import traceback
                logger.error(traceback.format_exc())
        
        # Final verification
        logger.info("=" * 60)
        logger.info("CAMERA CONNECTION VERIFICATION")
        logger.info("=" * 60)
        for slot in ["Cam 1", "Cam 2", "Cam 3"]:
            idx = self.camera_indices[slot]
            if idx >= 0:
                stream = self.streams[slot]
                with QMutexLocker(stream.mutex):
                    cap_status = "None" if stream.cap is None else "Open"
                logger.info(f"{slot} (index {idx}): running={stream.running}, cap={cap_status}")
            else:
                logger.info(f"{slot}: No camera assigned")
        logger.info("=" * 60)
    
    def update_all_frames(self):
        """Update all camera frames."""
        # Update frames for all tiles
        for slot, tile in self.tiles.items():
            # Get frame from the corresponding stream
            frame = self.streams[slot].get_frame()
            tile.update_frame(frame)
    
    def stop_all_cameras(self):
        """Stop all cameras."""
        self.update_timer.stop()
        for stream in self.streams.values():
            stream.close()


# ===============================
# Camera Settings Tab
# ===============================

class CameraSettingsTab(QWidget):
    """Tab for camera settings."""
    
    def __init__(self, parent=None, camera_view_tab=None):
        super().__init__(parent)
        self.camera_view_tab = camera_view_tab
        self.camera_dropdowns = {}
        self.rotation_entries = {}
        self.init_ui()
        # Rotation settings are loaded in init_ui() via _load_rotation_settings()
    
    def init_ui(self):
        """Initialize UI"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        # Camera Selection
        cam_header = QHBoxLayout()
        title_label = QLabel("Camera Selection")
        title_label.setFont(QFont("Helvetica", 14, QFont.Bold))
        cam_header.addWidget(title_label)
        cam_header.addStretch()
        
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._refresh_cameras)
        cam_header.addWidget(refresh_btn)
        
        layout.addLayout(cam_header)
        
        info_label = QLabel("Select camera for each slot:")
        layout.addWidget(info_label)
        
        # Camera dropdowns
        for slot in ["Cam 1", "Cam 2", "Cam 3"]:
            frame = QFrame()
            frame.setFrameStyle(QFrame.Box)
            frame_layout = QHBoxLayout()
            
            slot_label = QLabel(f"{slot}:")
            slot_label.setFont(QFont("Helvetica", 11, QFont.Bold))
            frame_layout.addWidget(slot_label)
            
            camera_combo = QComboBox()
            camera_combo.setMinimumWidth(300)
            camera_combo.currentIndexChanged.connect(lambda idx, s=slot: self._on_camera_selection(s))
            self.camera_dropdowns[slot] = camera_combo
            frame_layout.addWidget(camera_combo)
            
            frame.setLayout(frame_layout)
            layout.addWidget(frame)
        
        # Separator
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setFrameShadow(QFrame.Sunken)
        layout.addWidget(separator)
        
        # Rotation Settings
        rotation_header = QHBoxLayout()
        rot_title = QLabel("Camera Rotation")
        rot_title.setFont(QFont("Helvetica", 14, QFont.Bold))
        rotation_header.addWidget(rot_title)
        rotation_header.addStretch()
        
        save_btn = QPushButton("Save Rotation Settings")
        save_btn.clicked.connect(self._save_rotation_settings)
        rotation_header.addWidget(save_btn)
        
        layout.addLayout(rotation_header)
        
        info_label2 = QLabel("Adjust rotation angle if camera image is rotated:")
        layout.addWidget(info_label2)
        
        # Rotation entries
        saved_rotations = self._load_rotation_settings()
        
        for slot in ["Cam 1", "Cam 2", "Cam 3"]:
            frame = QFrame()
            frame.setFrameStyle(QFrame.Box)
            frame_layout = QVBoxLayout()
            
            slot_label = QLabel(slot)
            slot_label.setFont(QFont("Helvetica", 12, QFont.Bold))
            frame_layout.addWidget(slot_label)
            
            row = QHBoxLayout()
            row.addWidget(QLabel("Rotation (degrees):"))
            
            btn_up = QPushButton("▲")
            btn_up.setMaximumSize(30, 30)
            btn_up.clicked.connect(lambda checked, s=slot: self._adjust_rotation(s, 1.0))
            row.addWidget(btn_up)
            
            entry = QLineEdit()
            entry.setMaximumWidth(100)
            saved_angle = saved_rotations.get(slot, "0.0")
            entry.setText(saved_angle)
            entry.returnPressed.connect(lambda s=slot: self._on_rotation_entry(s))
            entry.editingFinished.connect(lambda s=slot: self._on_rotation_entry(s))
            self.rotation_entries[slot] = entry
            row.addWidget(entry)
            
            btn_down = QPushButton("▼")
            btn_down.setMaximumSize(30, 30)
            btn_down.clicked.connect(lambda checked, s=slot: self._adjust_rotation(s, -1.0))
            row.addWidget(btn_down)
            
            row.addWidget(QLabel("°"))
            row.addStretch()
            
            frame_layout.addLayout(row)
            frame.setLayout(frame_layout)
            layout.addWidget(frame)
            
            # Apply saved rotation
            try:
                angle = float(saved_angle)
                if self.camera_view_tab and slot in self.camera_view_tab.tiles:
                    self.camera_view_tab.tiles[slot].set_angle(angle)
            except ValueError:
                pass
        
        layout.addStretch()
        self.setLayout(layout)
        self._update_camera_dropdowns()
    
    def _update_camera_dropdowns(self):
        """Update camera dropdowns with available cameras."""
        if not self.camera_view_tab:
            return
        
        available = self.camera_view_tab.available_cameras
        camera_options = [name for _, name in available] if available else []
        # Add "No Camera" option to allow disconnecting a camera
        camera_options.insert(0, "No Camera")
        
        for slot in ["Cam 1", "Cam 2", "Cam 3"]:
            combo = self.camera_dropdowns[slot]
            combo.clear()
            combo.addItems(camera_options)
            
            current_idx = self.camera_view_tab.camera_indices.get(slot, -1)
            if current_idx >= 0:
                # Find camera name for current index
                current_name = None
                for idx, name in available:
                    if idx == current_idx:
                        current_name = name
                        break
                
                if current_name and current_name in camera_options:
                    combo.setCurrentText(current_name)
                else:
                    combo.setCurrentIndex(0)  # Select "No Camera"
            else:
                combo.setCurrentIndex(0)  # Select "No Camera" if no camera assigned
    
    def _refresh_cameras(self):
        """Refresh camera list."""
        if not self.camera_view_tab:
            return
        
        self.camera_view_tab.detect_and_open_cameras()
        self._update_camera_dropdowns()
        QMessageBox.information(self, "Cameras Refreshed", 
                               f"Found {len(self.camera_view_tab.available_cameras)} available camera(s).")
    
    def _on_camera_selection(self, slot):
        """Handle camera selection."""
        if not self.camera_view_tab:
            return
        
        combo = self.camera_dropdowns[slot]
        selected = combo.currentText()
        
        # Check if "No Camera" is selected
        if selected == "No Camera":
            self.camera_view_tab.streams[slot].close()
            self.camera_view_tab.camera_indices[slot] = -1
            self.camera_view_tab._save_camera_indices()
            return
        
        idx = None
        for cam_idx, name in self.camera_view_tab.available_cameras:
            if selected == name:
                idx = cam_idx
                break
        
        if idx is not None:
            self.camera_view_tab.streams[slot].close()
            self.camera_view_tab.camera_indices[slot] = idx
            try:
                self.camera_view_tab.streams[slot].open(idx)
                # Save camera indices to config
                self.camera_view_tab._save_camera_indices()
            except Exception as e:
                QMessageBox.critical(self, "Camera Error", f"Failed to open {slot} (index {idx}):\n{e}")
                # Restore previous selection
                self._update_camera_dropdowns()
    
    def _adjust_rotation(self, slot, delta):
        """Adjust rotation by delta."""
        entry = self.rotation_entries.get(slot)
        if entry is None:
            return
        
        try:
            current_angle = float(entry.text())
            new_angle = max(-180.0, min(180.0, current_angle + delta))
            entry.setText(f"{new_angle:.1f}")
            
            if self.camera_view_tab and slot in self.camera_view_tab.tiles:
                self.camera_view_tab.tiles[slot].set_angle(new_angle)
        except ValueError:
            if self.camera_view_tab and slot in self.camera_view_tab.tiles:
                current_angle = self.camera_view_tab.tiles[slot].get_angle()
                entry.setText(f"{current_angle:.1f}")
    
    def _on_rotation_entry(self, slot):
        """Handle rotation entry."""
        entry = self.rotation_entries.get(slot)
        if entry is None:
            return
        
        try:
            angle = float(entry.text())
            angle = max(-180.0, min(180.0, angle))
            entry.setText(f"{angle:.1f}")
            
            if self.camera_view_tab and slot in self.camera_view_tab.tiles:
                self.camera_view_tab.tiles[slot].set_angle(angle)
        except ValueError:
            if self.camera_view_tab and slot in self.camera_view_tab.tiles:
                current_angle = self.camera_view_tab.tiles[slot].get_angle()
                entry.setText(f"{current_angle:.1f}")
            QMessageBox.warning(self, "Invalid Input", "Please enter a valid number.")
    
    def _save_rotation_settings(self):
        """Save rotation settings to config file."""
        config = configparser.ConfigParser()
        
        if os.path.exists(CONFIG_FILE):
            config.read(CONFIG_FILE)
        
        if not config.has_section('rotations'):
            config.add_section('rotations')
        
        for slot in ["Cam 1", "Cam 2", "Cam 3"]:
            entry = self.rotation_entries.get(slot)
            if entry:
                try:
                    angle = float(entry.text())
                    config.set('rotations', slot.lower().replace(" ", "_"), str(angle))
                except ValueError:
                    pass
        
        try:
            with open(CONFIG_FILE, 'w') as f:
                config.write(f)
            QMessageBox.information(self, "Settings Saved", "Rotation settings have been saved successfully!")
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Failed to save rotation settings:\n{e}")
    
    def _load_rotation_settings(self):
        """Load rotation settings from config file."""
        rotations = {}
        
        if not os.path.exists(CONFIG_FILE):
            return rotations
        
        try:
            config = configparser.ConfigParser()
            config.read(CONFIG_FILE)
            
            if config.has_section('rotations'):
                for slot in ["Cam 1", "Cam 2", "Cam 3"]:
                    key = slot.lower().replace(" ", "_")
                    if config.has_option('rotations', key):
                        rotations[slot] = config.get('rotations', key)
        except Exception:
            pass
        
        return rotations


# ===============================
# Main Camera Window
# ===============================

class CameraWindow(QMainWindow):
    """Main camera window with camera view and settings tabs"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Camera Window")
        self.setMinimumSize(1280, 760)
        # Set window flags to ensure it's a separate window that doesn't affect parent
        self.setWindowFlags(Qt.Window)
        
        # Set window size and position
        self.resize(1400, 900)
        
        self.init_ui()
        
        # Ensure window is visible and on top
        self.show()
        self.raise_()
        self.activateWindow()
    
    def init_ui(self):
        """Initialize UI"""
        # Create tab widget
        tab_widget = QTabWidget()
        
        # Camera View Tab
        self.camera_view_tab = CameraViewTab()
        tab_widget.addTab(self.camera_view_tab, "Cameras")
        
        # Camera Settings Tab
        self.camera_settings_tab = CameraSettingsTab(camera_view_tab=self.camera_view_tab)
        tab_widget.addTab(self.camera_settings_tab, "Settings")
        
        self.setCentralWidget(tab_widget)
    
    def closeEvent(self, event):
        """Handle window close - stop all cameras and close only this window"""
        try:
            if hasattr(self, 'camera_view_tab') and self.camera_view_tab:
                self.camera_view_tab.stop_all_cameras()
        except Exception as e:
            logger.error(f"Error stopping cameras: {e}")
        
        # Notify parent to clear reference if it exists
        try:
            parent = self.parent()
            if parent and hasattr(parent, 'camera_window'):
                parent.camera_window = None
        except Exception as e:
            logger.error(f"Error clearing parent reference: {e}")
        
        event.accept()  # Accept close event - only closes this window, not parent
    
    def showEvent(self, event):
        """Handle window show event - ensure window is properly displayed"""
        super().showEvent(event)
        self.raise_()
        self.activateWindow()
    
    def showEvent(self, event):
        """Handle window show event - ensure window is properly displayed"""
        super().showEvent(event)
        self.raise_()
        self.activateWindow()

"""
Omnicure Tab - Full control interface for Omnicure LX500 UV curing system
Based on the original tkinter OmnicureGUI, converted to PyQt5
"""

import os
import time
import threading
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QGroupBox, QFormLayout, QLineEdit,
                             QMessageBox, QInputDialog, QDialog, QDialogButtonBox)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QFont, QPalette, QColor
import logging

from controllers.omnicure_controller import OmnicureController
from typing import Optional


class SettingsDialog(QDialog):
    """Dialog for editing cure settings"""
    
    PASSWORD = "1234@"
    
    def __init__(self, parent, cure_type, vars_list, labels):
        super().__init__(parent)
        self.cure_type = cure_type
        self.vars_list = vars_list
        self.labels = labels
        self.entries = []
        self.setWindowTitle(f"{'First' if cure_type==1 else 'Second'} Cure Settings")
        self.setMinimumWidth(400)
        self.setMinimumHeight(300)
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        
        form_layout = QFormLayout()
        for i, lbl in enumerate(self.labels):
            entry = QLineEdit()
            entry.setText(self.vars_list[i])
            form_layout.addRow(lbl + ":", entry)
            self.entries.append(entry)
        
        layout.addLayout(form_layout)
        
        button_layout = QHBoxLayout()
        
        save_btn = QPushButton("💾 Save Settings")
        save_btn.setStyleSheet("background-color: #16a34a; color: white; font-weight: bold; padding: 5px;")
        save_btn.clicked.connect(self.save_settings)
        button_layout.addWidget(save_btn)
        
        revert_btn = QPushButton("🔄 Revert to Default")
        revert_btn.setStyleSheet("background-color: #3b82f6; color: white; font-weight: bold; padding: 5px;")
        revert_btn.clicked.connect(self.revert_defaults)
        button_layout.addWidget(revert_btn)
        
        make_default_btn = QPushButton("💾 Make it Default")
        make_default_btn.setStyleSheet("background-color: #3b82f6; color: white; font-weight: bold; padding: 5px;")
        make_default_btn.clicked.connect(self.make_default)
        button_layout.addWidget(make_default_btn)
        
        cancel_btn = QPushButton("🔙 Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
    
    def check_password(self):
        password, ok = QInputDialog.getText(self, "🔐 Password", "Enter password:", QLineEdit.Password)
        if not ok or password != self.PASSWORD:
            QMessageBox.critical(self, "❌ Error", "Incorrect password.")
            return False
        return True
    
    def save_settings(self):
        if not self.check_password():
            return
        
        for i, entry in enumerate(self.entries):
            self.vars_list[i] = entry.text().strip()
        
        QMessageBox.information(self, "✅ Saved", "Settings saved!")
        self.accept()
    
    def revert_defaults(self):
        if not self.check_password():
            return
        
        defaults = (["120", "50", "2", "10"] if self.cure_type == 1 else ["60", "100", "Continuous"])
        for i, d in enumerate(defaults):
            if i < len(self.entries):
                self.entries[i].setText(d)
    
    def make_default(self):
        if not self.check_password():
            return
        
        # Save settings first
        for i, entry in enumerate(self.entries):
            self.vars_list[i] = entry.text().strip()
        
        # Save to defaults file
        fname = "first_cure_defaults.txt" if self.cure_type == 1 else "second_cure_defaults.txt"
        try:
            with open(fname, 'w') as f:
                for entry in self.entries:
                    f.write(entry.text().strip() + "\n")
            QMessageBox.information(self, "💾 Saved", "Settings are now defaults!")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "❌ Error", f"Could not save: {e}")


class OmnicureTab(QWidget):
    """Full Omnicure control tab with First and Second cure modes"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.omnicure_controller: Optional[OmnicureController] = None
        self.logger = logging.getLogger(__name__)
        
        # State variables
        self.running = False
        self.current_cure = None
        self.timing_running = False
        self.start_time = None
        
        # First cure settings
        self.first_vars = ["120", "50", "2", "10"]
        self.first_intensity = "0%"
        self.first_time = "0.000"
        
        # Second cure settings
        self.second_vars = ["60", "100", "Continuous"]
        self.second_time = "0.000"
        
        # Blink calculation
        self.blink_time = "0.00 sec"
        
        # Status
        self.status_message = ""
        
        self.init_ui()
        self.load_defaults()
        self.update_blink()
        
        # Timer for checking controller connection
        self.check_timer = QTimer()
        self.check_timer.timeout.connect(self.check_controller_connection)
        self.check_timer.start(1000)  # Check every second
        
        # Timer for updating elapsed time
        self.time_timer = QTimer()
        self.time_timer.timeout.connect(self.update_elapsed_time)
    
    def init_ui(self):
        """Initialize UI"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Title
        title = QLabel("⚡ OMNICURE LX500")
        title.setFont(QFont('Arial', 20, QFont.Bold))
        title.setStyleSheet("color: #3b82f6;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # Main content - two panels side by side
        content_layout = QHBoxLayout()
        content_layout.setSpacing(10)
        
        # First Cure Panel
        self.first_frame = QGroupBox("🔴 First Cure - Pulsed and Continuous Mode")
        self.first_frame.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 2px solid #2d2d2d;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        first_layout = QVBoxLayout()
        
        # Buttons
        btn_frame1 = QHBoxLayout()
        first_cure_btn = QPushButton("🚀 First Cure")
        first_cure_btn.setStyleSheet("background-color: #16a34a; color: white; font-weight: bold; padding: 8px;")
        first_cure_btn.clicked.connect(self.start_first)
        btn_frame1.addWidget(first_cure_btn)
        
        update_btn1 = QPushButton("⚙️ Update Settings")
        update_btn1.clicked.connect(lambda: self.show_settings(1))
        btn_frame1.addWidget(update_btn1)
        
        revert_btn1 = QPushButton("🔄 Revert to Default")
        revert_btn1.clicked.connect(self.revert_first)
        btn_frame1.addWidget(revert_btn1)
        
        first_layout.addLayout(btn_frame1)
        
        # Display settings
        disp1 = QFormLayout()
        disp1.setSpacing(8)
        
        labels1 = ["Total Cure Time (sec):", "Pulse Time Percentage (%):", 
                  "Pulsing Frequency (Hz):", "Intensity Ramp Step (%):"]
        
        self.first_labels = {}
        for i, lbl in enumerate(labels1):
            value_label = QLabel(self.first_vars[i])
            value_label.setStyleSheet("color: #b0b0b0;")
            disp1.addRow(lbl, value_label)
            self.first_labels[i] = value_label
        
        # Blink time
        self.blink_label = QLabel(self.blink_time)
        self.blink_label.setStyleSheet("color: #b0b0b0;")
        disp1.addRow("ON/OFF Time per Blink (sec):", self.blink_label)
        
        # Current Intensity
        intensity_group = QGroupBox("⚡ Current Intensity")
        intensity_layout = QVBoxLayout()
        self.first_intensity_label = QLabel(self.first_intensity)
        self.first_intensity_label.setAlignment(Qt.AlignCenter)
        self.first_intensity_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        intensity_layout.addWidget(self.first_intensity_label)
        intensity_group.setLayout(intensity_layout)
        disp1.addRow("", intensity_group)
        
        # Elapsed Time
        time_group = QGroupBox("⏱️ Elapsed Time")
        time_layout = QVBoxLayout()
        self.first_time_label = QLabel(self.first_time)
        self.first_time_label.setAlignment(Qt.AlignCenter)
        self.first_time_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        time_layout.addWidget(self.first_time_label)
        time_group.setLayout(time_layout)
        disp1.addRow("", time_group)
        
        first_layout.addLayout(disp1)
        first_layout.addStretch()
        self.first_frame.setLayout(first_layout)
        content_layout.addWidget(self.first_frame)
        
        # Second Cure Panel
        self.second_frame = QGroupBox("🟢 Second Cure - Continuous Mode")
        self.second_frame.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 2px solid #2d2d2d;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        second_layout = QVBoxLayout()
        
        # Buttons
        btn_frame2 = QHBoxLayout()
        second_cure_btn = QPushButton("🚀 Second Cure")
        second_cure_btn.setStyleSheet("background-color: #16a34a; color: white; font-weight: bold; padding: 8px;")
        second_cure_btn.clicked.connect(self.start_second)
        btn_frame2.addWidget(second_cure_btn)
        
        update_btn2 = QPushButton("⚙️ Update Settings")
        update_btn2.clicked.connect(lambda: self.show_settings(2))
        btn_frame2.addWidget(update_btn2)
        
        revert_btn2 = QPushButton("🔄 Revert to Default")
        revert_btn2.clicked.connect(self.revert_second)
        btn_frame2.addWidget(revert_btn2)
        
        second_layout.addLayout(btn_frame2)
        
        # Display settings
        disp2 = QFormLayout()
        disp2.setSpacing(8)
        
        labels2 = ["Cure Time (sec):", "Intensity (%):", "Mode:"]
        
        self.second_labels = {}
        for i, lbl in enumerate(labels2):
            value_label = QLabel(self.second_vars[i])
            value_label.setStyleSheet("color: #b0b0b0;")
            disp2.addRow(lbl, value_label)
            self.second_labels[i] = value_label
        
        # Elapsed Time
        second_time_group = QGroupBox("⏱️ Elapsed Time")
        second_time_layout = QVBoxLayout()
        self.second_time_label = QLabel(self.second_time)
        self.second_time_label.setAlignment(Qt.AlignCenter)
        self.second_time_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        second_time_layout.addWidget(self.second_time_label)
        second_time_group.setLayout(second_time_layout)
        disp2.addRow("", second_time_group)
        
        second_layout.addLayout(disp2)
        second_layout.addStretch()
        self.second_frame.setLayout(second_layout)
        content_layout.addWidget(self.second_frame)
        
        layout.addLayout(content_layout)
        
        # Stop Button
        stop_btn = QPushButton("🛑 STOP CURE")
        stop_btn.setStyleSheet("background-color: #dc2626; color: white; font-weight: bold; padding: 12px; font-size: 14px;")
        stop_btn.clicked.connect(self.stop_cure)
        layout.addWidget(stop_btn)
        
        # Status message
        self.message_label = QLabel("")
        self.message_label.setStyleSheet("background-color: #3b82f6; color: white; padding: 10px; font-weight: bold;")
        self.message_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.message_label)
        
        layout.addStretch()
        self.setLayout(layout)
    
    def set_omnicure_controller(self, controller: OmnicureController):
        """Set the Omnicure controller (called from main window)"""
        self.omnicure_controller = controller
        self.logger.info("Omnicure controller set")
        self.update_status()
    
    def check_controller_connection(self):
        """Check if controller is available from Test Execution tab"""
        if self.omnicure_controller is None:
            # Try to get controller from test execution tab if available
            try:
                from PyQt5.QtWidgets import QApplication
                app = QApplication.instance()
                if app:
                    for widget in app.allWidgets():
                        widget_name = widget.__class__.__name__
                        if widget_name == 'TestExecutionTab':
                            if hasattr(widget, 'omnicure_ctrl') and widget.omnicure_ctrl:
                                self.omnicure_controller = widget.omnicure_ctrl
                                self.logger.info("Using Omnicure controller from Test Execution tab")
                                self.update_status()
                                break
            except Exception as e:
                pass  # Silently fail if widget search doesn't work
        
        self.update_status()
    
    def update_status(self):
        """Update status message based on controller state"""
        if self.omnicure_controller:
            if self.omnicure_controller.connected:
                port = self.omnicure_controller.port or "N/A"
                self.message_label.setText(f"✅ Connected to OMNICURE LX500 on {port}")
                self.message_label.setStyleSheet("background-color: #16a34a; color: white; padding: 10px; font-weight: bold;")
            else:
                self.message_label.setText("❌ Not connected to OMNICURE device. Please configure in Settings tab.")
                self.message_label.setStyleSheet("background-color: #dc2626; color: white; padding: 10px; font-weight: bold;")
        else:
            self.message_label.setText("⚠️ Omnicure controller not available. Please configure in Settings tab.")
            self.message_label.setStyleSheet("background-color: #f59e0b; color: white; padding: 10px; font-weight: bold;")
    
    def update_blink(self):
        """Update blink time calculation"""
        try:
            freq = float(self.first_vars[2])
            self.blink_time = f"{1/(2*freq):.2f} sec"
            if hasattr(self, 'blink_label'):
                self.blink_label.setText(self.blink_time)
        except:
            self.blink_time = "-"
            if hasattr(self, 'blink_label'):
                self.blink_label.setText(self.blink_time)
    
    def load_defaults(self):
        """Load default settings from files"""
        for fname, vars_list in [("first_cure_defaults.txt", self.first_vars), 
                                ("second_cure_defaults.txt", self.second_vars)]:
            if os.path.exists(fname):
                try:
                    with open(fname) as f:
                        lines = f.readlines()[:len(vars_list)]
                        for i, line in enumerate(lines):
                            vars_list[i] = line.strip()
                except:
                    pass
        self.update_blink()
        self.update_display()
    
    def update_display(self):
        """Update display labels with current values"""
        for i, label in self.first_labels.items():
            if i < len(self.first_vars):
                label.setText(self.first_vars[i])
        
        for i, label in self.second_labels.items():
            if i < len(self.second_vars):
                label.setText(self.second_vars[i])
        
        if hasattr(self, 'first_intensity_label'):
            self.first_intensity_label.setText(self.first_intensity)
        if hasattr(self, 'first_time_label'):
            self.first_time_label.setText(self.first_time)
        if hasattr(self, 'second_time_label'):
            self.second_time_label.setText(self.second_time)
    
    def show_settings(self, cure_type):
        """Show settings dialog"""
        vars_list = self.first_vars if cure_type == 1 else self.second_vars
        labels = (["Total Cure Time (sec)", "Pulse Time Percentage (%)", 
                  "Pulsing Frequency (Hz)", "Intensity Ramp Step (%)"] 
                 if cure_type == 1 else ["Cure Time (sec)", "Intensity (%)", "Mode"])
        
        dialog = SettingsDialog(self, cure_type, vars_list.copy(), labels)
        if dialog.exec_() == QDialog.Accepted:
            if cure_type == 1:
                self.update_blink()
            self.update_display()
    
    def revert_first(self):
        """Revert first cure to defaults"""
        password, ok = QInputDialog.getText(self, "🔐 Password", "Enter password:", QLineEdit.Password)
        if not ok or password != "1234@":
            QMessageBox.critical(self, "❌ Error", "Incorrect password.")
            return
        
        self.first_vars = ["120", "50", "2", "10"]
        self.update_blink()
        self.update_display()
        QMessageBox.information(self, "✅ Reverted", "First cure reverted to default!")
    
    def revert_second(self):
        """Revert second cure to defaults"""
        password, ok = QInputDialog.getText(self, "🔐 Password", "Enter password:", QLineEdit.Password)
        if not ok or password != "1234@":
            QMessageBox.critical(self, "❌ Error", "Incorrect password.")
            return
        
        self.second_vars = ["60", "100", "Continuous"]
        self.update_display()
        QMessageBox.information(self, "✅ Reverted", "Second cure reverted to default!")
    
    def start_first(self):
        """Start first cure"""
        if self.running:
            QMessageBox.information(self, "ℹ️ Info", "Cure already running.")
            return
        
        if not self.omnicure_controller or not self.omnicure_controller.connected:
            QMessageBox.critical(self, "❌ Error", "Not connected to device.")
            return
        
        self.current_cure = 1
        self.set_running(1, True)
        self.running = True
        self.first_intensity = "0%"
        self.first_time = "0.000"
        self.update_display()
        
        # Start cure in thread
        threading.Thread(target=self.run_first, daemon=True).start()
        self.time_timer.start(10)  # Update every 10ms
    
    def start_second(self):
        """Start second cure"""
        if self.running:
            QMessageBox.information(self, "ℹ️ Info", "Cure already running.")
            return
        
        if not self.omnicure_controller or not self.omnicure_controller.connected:
            QMessageBox.critical(self, "❌ Error", "Not connected to device.")
            return
        
        self.current_cure = 2
        self.set_running(2, True)
        self.running = True
        self.second_time = "0.000"
        self.update_display()
        
        # Start cure in thread
        threading.Thread(target=self.run_second, daemon=True).start()
        self.time_timer.start(10)  # Update every 10ms
    
    def update_elapsed_time(self):
        """Update elapsed time display"""
        if self.running and self.start_time:
            elapsed = time.perf_counter() - self.start_time
            time_str = f"{elapsed:.3f}"
            if self.current_cure == 1:
                self.first_time = time_str
                self.first_time_label.setText(time_str)
            else:
                self.second_time = time_str
                self.second_time_label.setText(time_str)
    
    def run_first(self):
        """Run first cure sequence with pulsing and ramping"""
        try:
            if not self.omnicure_controller or not self.omnicure_controller.connected:
                self.finish(1)
                return
            
            total = float(self.first_vars[0])
            pulse_pct = float(self.first_vars[1])
            freq = float(self.first_vars[2])
            ramp = float(self.first_vars[3])
            
            pulse_time = total * (pulse_pct / 100)  # Pulsed phase time
            cw_time = total - pulse_time  # Continuous phase time
            blink_time = 1 / (2 * freq)  # Time per blink on/off
            time_per_step = pulse_time / 10  # Time per intensity step
            
            self.start_time = time.perf_counter()
            self.timing_running = True
            
            pulsed_start = time.perf_counter()
            
            # Step 0: 5% to 10% over 6 seconds (increase 1% every 1.2 seconds)
            if self.running:
                for inc in range(6):  # 5→6→7→8→9→10
                    if not self.running:
                        break
                    intensity = 5 + inc
                    inc_start = time.perf_counter()
                    inc_duration = time_per_step / 5  # 1.2 seconds per increment
                    
                    while (time.perf_counter() - inc_start) < inc_duration and self.running:
                        elapsed = time.perf_counter() - pulsed_start
                        if elapsed >= pulse_time:
                            break
                        
                        # Blink ON - use proper SDK format ru=1,0,0,0 for head 1
                        self.omnicure_controller.send_command(f"ip={intensity:03d},000,000,000\r")
                        time.sleep(0.05)
                        self.omnicure_controller.send_command("ru=1,0,0,0\r")
                        current_int = intensity
                        self.first_intensity = f"{current_int}%"
                        self.first_intensity_label.setText(self.first_intensity)
                        
                        blink_start = time.perf_counter()
                        while (time.perf_counter() - blink_start) < blink_time and self.running:
                            elapsed = time.perf_counter() - pulsed_start
                            if elapsed >= pulse_time:
                                break
                            time.sleep(0.01)
                        
                        if elapsed >= pulse_time:
                            break
                        
                        # Blink OFF
                        self.omnicure_controller.send_command("ru=0,0,0,0\r")
                        blink_start = time.perf_counter()
                        while (time.perf_counter() - blink_start) < blink_time and self.running:
                            elapsed = time.perf_counter() - pulsed_start
                            if elapsed >= pulse_time:
                                break
                            time.sleep(0.01)
                        
                        if elapsed >= pulse_time:
                            break
                    
                    if elapsed >= pulse_time:
                        break
            
            # Step 1: Stay at 10% for 6 seconds
            if self.running:
                step_start = time.perf_counter()
                while (time.perf_counter() - step_start) < time_per_step and self.running:
                    elapsed = time.perf_counter() - pulsed_start
                    if elapsed >= pulse_time:
                        break
                    
                    # Blink ON
                    self.omnicure_controller.send_command("ip=010,000,000,000\r")
                    time.sleep(0.05)
                    self.omnicure_controller.send_command("ru=1,0,0,0\r")
                    self.first_intensity = "10%"
                    self.first_intensity_label.setText(self.first_intensity)
                    
                    blink_start = time.perf_counter()
                    while (time.perf_counter() - blink_start) < blink_time and self.running:
                        elapsed = time.perf_counter() - pulsed_start
                        if elapsed >= pulse_time:
                            break
                        time.sleep(0.01)
                    
                    if elapsed >= pulse_time:
                        break
                    
                    # Blink OFF
                    self.omnicure_controller.send_command("ru=0,0,0,0\r")
                    blink_start = time.perf_counter()
                    while (time.perf_counter() - blink_start) < blink_time and self.running:
                        elapsed = time.perf_counter() - pulsed_start
                        if elapsed >= pulse_time:
                            break
                        time.sleep(0.01)
                    
                    if elapsed >= pulse_time:
                        break
            
            # Steps 2-9: 20%, 30%, 40%, ..., 100% (each for 6 seconds)
            if self.running:
                for step in range(2, 10):
                    if not self.running:
                        break
                    
                    intensity = min(20 + ((step - 2) * ramp), 100)
                    step_start = time.perf_counter()
                    
                    while (time.perf_counter() - step_start) < time_per_step and self.running:
                        elapsed = time.perf_counter() - pulsed_start
                        if elapsed >= pulse_time:
                            break
                        
                        # Blink ON
                        self.omnicure_controller.send_command(f"ip={int(intensity):03d},000,000,000\r")
                        time.sleep(0.05)
                        self.omnicure_controller.send_command("ru=1,0,0,0\r")
                        current_int = intensity
                        self.first_intensity = f"{int(current_int)}%"
                        self.first_intensity_label.setText(self.first_intensity)
                        
                        blink_start = time.perf_counter()
                        while (time.perf_counter() - blink_start) < blink_time and self.running:
                            elapsed = time.perf_counter() - pulsed_start
                            if elapsed >= pulse_time:
                                break
                            time.sleep(0.01)
                        
                        if elapsed >= pulse_time:
                            break
                        
                        # Blink OFF
                        self.omnicure_controller.send_command("ru=0,0,0,0\r")
                        blink_start = time.perf_counter()
                        while (time.perf_counter() - blink_start) < blink_time and self.running:
                            elapsed = time.perf_counter() - pulsed_start
                            if elapsed >= pulse_time:
                                break
                            time.sleep(0.01)
                        
                        if elapsed >= pulse_time:
                            break
                    
                    if elapsed >= pulse_time:
                        break
            
            # Continuous phase: 100% intensity, no blinking, for remaining time
            if self.running and cw_time > 0:
                # Set countdown mode
                self.omnicure_controller.send_command("cm=0\r")
                time.sleep(0.1)
                
                # Set intensity for head 1 to 100%
                self.omnicure_controller.send_command("ip=100,000,000,000\r")
                time.sleep(0.1)
                
                # Set exposure time in 100ms units
                remaining_time_100ms = int(round(cw_time * 10.0))
                if remaining_time_100ms < 1:
                    remaining_time_100ms = 1
                if remaining_time_100ms > 9999:
                    remaining_time_100ms = 9999
                et_cmd = f"et={remaining_time_100ms:04d},0000,0000,0000\r"
                self.omnicure_controller.send_command(et_cmd)
                time.sleep(0.1)
                
                # Start exposure on head 1
                self.omnicure_controller.send_command("ru=1,0,0,0\r")
                self.first_intensity = "100%"
                self.first_intensity_label.setText(self.first_intensity)
                
                # Poll exposure counter until it reaches 0
                while self.running:
                    elapsed_total = time.perf_counter() - self.start_time
                    if elapsed_total >= total:
                        break
                    
                    # Check exposure counter
                    reply = self.omnicure_controller.send_command("ec?\r", expect_reply=True)
                    if reply.startswith("ec="):
                        try:
                            ticks = int(reply.split("=")[1].split(",")[0])
                            if ticks <= 0:
                                break  # Exposure complete
                        except:
                            pass
                    
                    time.sleep(0.2)  # Poll every 200ms
            
            self.finish(1)
        except Exception as e:
            self.logger.error(f"Error in first cure: {e}", exc_info=True)
            QMessageBox.critical(self, "❌ Error", str(e))
            self.finish(1)
    
    def run_second(self):
        """Run second cure sequence"""
        try:
            if not self.omnicure_controller or not self.omnicure_controller.connected:
                self.finish(2)
                return
            
            cure_time = float(self.second_vars[0])
            intensity = float(self.second_vars[1])
            
            self.start_time = time.perf_counter()
            self.timing_running = True
            
            # Use SDK exposure timer method - device handles timing internally
            # Set countdown mode
            self.omnicure_controller.send_command("cm=0\r")
            time.sleep(0.1)
            
            # Set intensity for head 1
            intensity_str = f"{int(intensity):03d}"
            self.omnicure_controller.send_command(f"ip={intensity_str},000,000,000\r")
            time.sleep(0.1)
            
            continuous = self.second_vars[2] == "Continuous"
            if not continuous:
                # Set exposure time in 100ms units
                exposure_ticks = int(round(cure_time * 10.0))
                if exposure_ticks < 1:
                    exposure_ticks = 1
                if exposure_ticks > 9999:
                    exposure_ticks = 9999
                et_cmd = f"et={exposure_ticks:04d},0000,0000,0000\r"
                self.omnicure_controller.send_command(et_cmd)
                time.sleep(0.1)
            
            # Start exposure on head 1
            self.omnicure_controller.send_command("ru=1,0,0,0\r")
            self.omnicure_controller.cure_active = True
            
            # Poll exposure counter until it reaches 0 (or continuous mode)
            if continuous:
                # Continuous mode - wait until stopped
                while self.running:
                    time.sleep(0.2)
            else:
                # Timed mode - poll exposure counter
                while self.running:
                    elapsed = time.perf_counter() - self.start_time
                    if elapsed >= cure_time:
                        break
                    
                    # Check exposure counter
                    reply = self.omnicure_controller.send_command("ec?\r", expect_reply=True)
                    if reply.startswith("ec="):
                        try:
                            ticks = int(reply.split("=")[1].split(",")[0])
                            if ticks <= 0:
                                break  # Exposure complete
                        except:
                            pass
                    
                    time.sleep(0.2)  # Poll every 200ms
            
            self.finish(2)
        except Exception as e:
            self.logger.error(f"Error in second cure: {e}", exc_info=True)
            QMessageBox.critical(self, "❌ Error", str(e))
            self.finish(2)
    
    def finish(self, cure_type):
        """Finish cure sequence"""
        # Send stop commands multiple times to ensure instrument stops
        if self.omnicure_controller and self.omnicure_controller.connected:
            for _ in range(3):
                self.omnicure_controller.send_command("ru=0,0,0,0\r")
                time.sleep(0.02)
                self.omnicure_controller.send_command("ip=000,000,000,000\r")
                time.sleep(0.02)
            self.omnicure_controller.cure_active = False
        
        self.running = False
        self.timing_running = False
        self.set_running(1, False)
        self.set_running(2, False)
        self.current_cure = None
        self.time_timer.stop()
        
        self.first_intensity = "0%"
        self.first_time = "0.000"
        self.second_time = "0.000"
        self.update_display()
        
        cure_name = "First" if cure_type == 1 else "Second"
        self.message_label.setText(f"✅ {cure_name} Cure completed!")
        self.message_label.setStyleSheet("background-color: #16a34a; color: white; padding: 10px; font-weight: bold;")
    
    def stop_cure(self):
        """Stop cure"""
        if not self.running:
            return
        
        # Send stop commands multiple times to ensure instrument stops
        if self.omnicure_controller and self.omnicure_controller.connected:
            for _ in range(3):
                self.omnicure_controller.send_command("ru=0,0,0,0\r")
                time.sleep(0.02)
                self.omnicure_controller.send_command("ip=000,000,000,000\r")
                time.sleep(0.02)
            self.omnicure_controller.cure_active = False
        
        self.running = False
        self.timing_running = False
        self.set_running(1, False)
        self.set_running(2, False)
        self.current_cure = None
        self.time_timer.stop()
        
        self.first_intensity = "0%"
        self.first_time = "0.000"
        self.second_time = "0.000"
        self.update_display()
        
        self.message_label.setText("🛑 Cure stopped by user")
        self.message_label.setStyleSheet("background-color: #dc2626; color: white; padding: 10px; font-weight: bold;")
    
    def set_running(self, cure_type, is_running):
        """Set running state visual indicator"""
        frame = self.first_frame if cure_type == 1 else self.second_frame
        if is_running:
            # Green border when running
            frame.setStyleSheet("""
                QGroupBox {
                    font-weight: bold;
                    border: 2px solid #16a34a;
                    border-radius: 5px;
                    margin-top: 10px;
                    padding-top: 10px;
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    left: 10px;
                    padding: 0 5px;
                    color: white;
                }
            """)
        else:
            # Normal border when not running
            frame.setStyleSheet("""
                QGroupBox {
                    font-weight: bold;
                    border: 2px solid #2d2d2d;
                    border-radius: 5px;
                    margin-top: 10px;
                    padding-top: 10px;
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    left: 10px;
                    padding: 0 5px;
                }
            """)


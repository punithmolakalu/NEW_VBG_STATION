"""
Main application window
"""

from PyQt5.QtWidgets import (QMainWindow, QTabWidget, QStatusBar, QLabel,
                             QMenuBar, QAction, QMessageBox, QPushButton)
from PyQt5.QtCore import Qt

from views.test_execution_tab import TestExecutionTab
from views.recipe_creator_tab import RecipeCreatorTab
from views.settings_tab import SettingsTab
from views.ando_control_tab import AndoControlTab
from views.omnicure_control_tab import OmnicureControlTab


class MainWindow(QMainWindow):
    """Main application window"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Automated Laser Characterization Test Stand")
        self.setMinimumSize(1200, 800)
        
        # Arroyo communication control
        self.arroyo_communication_enabled = True  # Default to enabled
        
        self.init_menu()
        self.init_ui()
        self.init_status_bar()
    
    def init_menu(self):
        """Initialize menu bar"""
        menubar = self.menuBar()
        
        # File menu
        file_menu = menubar.addMenu("File")
        
        exit_action = QAction("Exit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # Settings menu
        settings_menu = menubar.addMenu("Settings")
        
        # Help menu
        help_menu = menubar.addMenu("Help")
        
        about_action = QAction("About", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)
    
    def init_ui(self):
        """Initialize UI"""
        # Create tab widget
        self.tab_widget = QTabWidget()
        
        # Test Execution Tab
        self.test_execution_tab = TestExecutionTab()
        self.test_execution_tab.main_window_ref = self  # Pass reference to main window
        self.tab_widget.addTab(self.test_execution_tab, "Test Execution")
        
        # Recipe Creator Tab
        self.recipe_creator_tab = RecipeCreatorTab()
        self.tab_widget.addTab(self.recipe_creator_tab, "Recipe Creator")
        
        # Settings Tab
        self.settings_tab = SettingsTab()
        self.settings_tab.test_execution_tab_ref = self.test_execution_tab  # Pass reference
        self.tab_widget.addTab(self.settings_tab, "Settings")
        
        # Ando Control Tab
        self.ando_control_tab = AndoControlTab()
        self.tab_widget.addTab(self.ando_control_tab, "Ando Control")
        
        # Omnicure Control Tab
        self.omnicure_control_tab = OmnicureControlTab()
        self.tab_widget.addTab(self.omnicure_control_tab, "Omnicure Control")
        
        self.setCentralWidget(self.tab_widget)
        
        # Update Ando control tab when instruments connect
        self.test_execution_tab.ando_controller_ready.connect(self.on_ando_controller_ready)
        
        # Update Omnicure control tab when controller is available
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(1000, self.update_omnicure_control_tab)  # Update after 1 second
        
        # Update status bar after instruments connect
        # Use a timer to update status after a short delay to ensure connections are established
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(500, self.update_connection_status)  # Update after 500ms
    
    def on_ando_controller_ready(self, controller):
        """Called when Ando controller is ready"""
        self.ando_control_tab.set_ando_controller(controller)
        self.update_connection_status()  # Update status when Ando connects
    
    def update_omnicure_control_tab(self):
        """Update Omnicure control tab with controller reference"""
        if hasattr(self.test_execution_tab, 'omnicure_ctrl') and self.test_execution_tab.omnicure_ctrl:
            self.omnicure_control_tab.set_omnicure_controller(self.test_execution_tab.omnicure_ctrl)
        # Update status bar after updating omnicure tab
        self.update_connection_status()
    
    def init_status_bar(self):
        """Initialize status bar"""
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        # Add status labels
        self.connection_status_label = QLabel("Instruments: Checking...")
        self.connection_status_label.setWordWrap(False)  # Don't wrap, let it scroll horizontally if needed
        self.connection_status_label.setMinimumWidth(600)  # Minimum width to show more text
        self.status_bar.addWidget(self.connection_status_label)
        
        # Add Arroyo communication toggle button
        self.arroyo_comm_button = QPushButton("Arroyo Comm: ON")
        self.arroyo_comm_button.setCheckable(True)
        self.arroyo_comm_button.setChecked(True)  # Default to ON
        self.arroyo_comm_button.setStyleSheet("""
            QPushButton:checked {
                background-color: #4ecdc4;
                color: white;
                font-weight: bold;
            }
            QPushButton:!checked {
                background-color: #666666;
                color: white;
            }
        """)
        self.arroyo_comm_button.clicked.connect(self.toggle_arroyo_communication)
        self.status_bar.addPermanentWidget(self.arroyo_comm_button)
        
        self.simulation_label = QLabel("Mode: Normal")
        self.status_bar.addPermanentWidget(self.simulation_label)
    
    def toggle_arroyo_communication(self, enabled: bool):
        """Toggle Arroyo communication on/off - only affects Arroyo, not database"""
        self.arroyo_communication_enabled = enabled
        
        if enabled:
            self.arroyo_comm_button.setText("Arroyo Comm: ON")
            self.log_status("Arroyo communication enabled")
            # Reconnect Arroyo only if needed, without touching database
            if hasattr(self.test_execution_tab, 'arroyo_ctrl'):
                if not self.test_execution_tab.arroyo_ctrl or not self.test_execution_tab.arroyo_ctrl.connected:
                    # Connect Arroyo directly without calling connect_instruments (which reconnects database)
                    from controllers.arroyo_controller import ArroyoController
                    from models.settings import SettingsManager
                    settings_manager = SettingsManager()
                    settings = settings_manager.get_settings()
                    
                    self.test_execution_tab.arroyo_ctrl = ArroyoController(
                        simulation_mode=settings.arroyo_simulation,
                        mode=settings.arroyo_mode,
                        port=settings.arroyo_port if settings.arroyo_port else None,
                        tec_port=settings.arroyo_tec_port if settings.arroyo_tec_port else None,
                        laser_port=settings.arroyo_laser_port if settings.arroyo_laser_port else None
                    )
                    if self.test_execution_tab.arroyo_ctrl.connect():
                        mode_str = "Simulation" if settings.arroyo_simulation else "Hardware"
                        self.log_status(f"Connected to Arroyo ({mode_str})")
                        # Start status worker if it exists
                        if hasattr(self.test_execution_tab, 'start_status_worker'):
                            self.test_execution_tab.start_status_worker()
                    else:
                        self.log_status("Failed to connect to Arroyo")
        else:
            self.arroyo_comm_button.setText("Arroyo Comm: OFF")
            self.log_status("Arroyo communication disabled - manual control enabled")
            # Disconnect Arroyo only, leave database alone
            if hasattr(self.test_execution_tab, 'arroyo_ctrl') and self.test_execution_tab.arroyo_ctrl:
                if self.test_execution_tab.arroyo_ctrl.connected:
                    self.test_execution_tab.arroyo_ctrl.disconnect()
                    self.log_status("Arroyo disconnected")
                # Stop status worker
                if hasattr(self.test_execution_tab, 'stop_status_worker'):
                    self.test_execution_tab.stop_status_worker()
        
        self.update_connection_status()
    
    def log_status(self, message: str):
        """Log message to test execution tab status log"""
        if hasattr(self.test_execution_tab, 'log_status'):
            self.test_execution_tab.log_status(message)
    
    def update_connection_status(self):
        """Update connection status in status bar"""
        arroyo_connected = False
        ando_connected = False
        power_meter_connected = False
        camera_enabled = False
        
        arroyo_mode = ""
        ando_mode = ""
        power_meter_mode = ""
        
        # Check Arroyo connection
        if hasattr(self.test_execution_tab, 'arroyo_ctrl') and self.test_execution_tab.arroyo_ctrl:
            arroyo_connected = self.test_execution_tab.arroyo_ctrl.connected
            if arroyo_connected:
                arroyo_mode = " (Simulation)" if self.test_execution_tab.arroyo_ctrl.simulation_mode else " (Hardware)"
        
        # Check Ando connection
        if hasattr(self.test_execution_tab, 'ando_ctrl') and self.test_execution_tab.ando_ctrl:
            ando_connected = self.test_execution_tab.ando_ctrl.connected
            if ando_connected:
                ando_mode = " (Simulation)" if self.test_execution_tab.ando_ctrl.simulation_mode else " (Hardware)"
        
        # Check Power Meter connection
        if hasattr(self.test_execution_tab, 'power_meter_ctrl') and self.test_execution_tab.power_meter_ctrl:
            power_meter_connected = self.test_execution_tab.power_meter_ctrl.connected
            if power_meter_connected:
                sim_mode = getattr(self.test_execution_tab.power_meter_ctrl, 'simulation_mode', False)
                power_meter_mode = " (Simulation)" if sim_mode else " (Hardware)"
        
        # Check Camera status
        if hasattr(self.test_execution_tab, 'camera_window') and self.test_execution_tab.camera_window:
            camera_enabled = self.test_execution_tab.camera_window.isVisible()
        else:
            # Check settings for camera enabled status
            from models.settings import SettingsManager
            settings_manager = SettingsManager()
            settings = settings_manager.get_settings()
            camera_enabled = getattr(settings, 'camera_enabled', False)
        
        # Check Omnicure connection
        omnicure_connected = False
        omnicure_mode = ""
        if hasattr(self.test_execution_tab, 'omnicure_ctrl') and self.test_execution_tab.omnicure_ctrl:
            omnicure_connected = self.test_execution_tab.omnicure_ctrl.connected
            if omnicure_connected:
                sim_mode = getattr(self.test_execution_tab.omnicure_ctrl, 'simulation_mode', False)
                omnicure_mode = " (Simulation)" if sim_mode else " (Hardware)"
        
        # Update status text
        status_parts = []
        if arroyo_connected:
            status_parts.append(f"Arroyo{arroyo_mode}")
        else:
            status_parts.append("Arroyo: Not Connected")
        
        if ando_connected:
            status_parts.append(f"Ando{ando_mode}")
        else:
            status_parts.append("Ando: Not Connected")
        
        if power_meter_connected:
            status_parts.append(f"Power Meter{power_meter_mode}")
        else:
            status_parts.append("Power Meter: Not Connected")
        
        if omnicure_connected:
            status_parts.append(f"Omnicure{omnicure_mode}")
        else:
            status_parts.append("Omnicure: Not Connected")
        
        if camera_enabled:
            status_parts.append("Camera: Enabled")
        else:
            status_parts.append("Camera: Disabled")
        
        status_text = " | ".join(status_parts)
        self.connection_status_label.setText(f"Instruments: {status_text}")
        
        # Update simulation mode label
        sim_mode = False
        if arroyo_connected and self.test_execution_tab.arroyo_ctrl.simulation_mode:
            sim_mode = True
        if ando_connected and self.test_execution_tab.ando_ctrl.simulation_mode:
            sim_mode = True
        if power_meter_connected and self.test_execution_tab.power_meter_ctrl.simulation_mode:
            sim_mode = True
        if omnicure_connected and hasattr(self.test_execution_tab.omnicure_ctrl, 'simulation_mode') and self.test_execution_tab.omnicure_ctrl.simulation_mode:
            sim_mode = True
        
        if sim_mode:
            self.simulation_label.setText("Mode: Simulation")
        else:
            self.simulation_label.setText("Mode: Normal")
    
    def show_about(self):
        """Show about dialog"""
        QMessageBox.about(
            self,
            "About",
            "Automated Laser Characterization Test Stand\n\n"
            "Version 1.0\n\n"
            "Controls Arroyo TEC/Laser driver and Ando OSA\n"
            "for FWHM vs Temperature characterization."
        )
    
    def closeEvent(self, event):
        """Handle window close event"""
        # Check if test is running
        if hasattr(self.test_execution_tab, 'test_thread') and \
           self.test_execution_tab.test_thread and \
           self.test_execution_tab.test_thread.isRunning():
            reply = QMessageBox.question(
                self,
                "Test Running",
                "A test is currently running. Do you want to abort and exit?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                self.test_execution_tab.test_thread.abort()
                self.test_execution_tab.test_thread.wait()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


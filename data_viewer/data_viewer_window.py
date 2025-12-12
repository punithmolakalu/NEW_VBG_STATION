"""
Data Viewer Window - Main GUI for viewing test results
"""

import sys
import os
from datetime import datetime
from typing import Optional, List, Dict, Any

# Add parent directory to path
_parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _parent_dir not in sys.path:
    sys.path.insert(0, _parent_dir)

from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QLineEdit, QPushButton, QComboBox, QTextEdit,
                             QGroupBox, QFormLayout, QMessageBox, QCheckBox, QFileDialog)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

# Import matplotlib and set backend BEFORE importing backend-specific modules
# Use absolute import to avoid shadowing issues
import matplotlib as mpl
mpl.use('Qt5Agg')
# Ensure matplotlib is fully initialized by importing transforms
import matplotlib.transforms  # Explicit import to ensure module is available
import numpy as np

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure

from models.database import DatabaseManager
from models.settings import SettingsManager


class DataViewerWindow(QMainWindow):
    """Main window for Data Viewer application"""
    
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("VBG Test Data Viewer")
        self.setGeometry(100, 100, 1400, 900)
        
        # Initialize database manager
        self.db_manager = None
        self.settings_manager = SettingsManager()
        self.settings_manager.load()
        
        # Current test data
        self.current_tests: List[Dict[str, Any]] = []
        self.current_test_id: Optional[int] = None
        self.current_measurements: List[Dict[str, Any]] = []
        
        # Initialize UI
        self.init_ui()
        
        # Connect to database
        self.connect_to_database()
    
    def init_ui(self):
        """Initialize the user interface"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout()
        central_widget.setLayout(main_layout)
        
        # ========== SEARCH SECTION ==========
        search_group = QGroupBox("Search Tests")
        search_layout = QVBoxLayout()
        
        # Search input
        search_input_layout = QHBoxLayout()
        search_input_layout.addWidget(QLabel("Serial Number:"))
        self.serial_number_input = QLineEdit()
        self.serial_number_input.setPlaceholderText("Enter Laser SN or VBG SN")
        self.serial_number_input.returnPressed.connect(self.search_tests)
        search_input_layout.addWidget(self.serial_number_input)
        
        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self.search_tests)
        search_input_layout.addWidget(self.search_button)
        
        search_layout.addLayout(search_input_layout)
        
        # Test selection dropdown
        test_select_layout = QHBoxLayout()
        test_select_layout.addWidget(QLabel("Select Test:"))
        self.test_combo = QComboBox()
        self.test_combo.currentIndexChanged.connect(self.on_test_selected)
        test_select_layout.addWidget(self.test_combo)
        test_select_layout.addStretch()
        
        search_layout.addLayout(test_select_layout)
        search_group.setLayout(search_layout)
        main_layout.addWidget(search_group)
        
        # ========== METADATA SECTION ==========
        metadata_group = QGroupBox("Test Information")
        metadata_layout = QFormLayout()
        
        self.operator_label = QLabel("N/A")
        self.station_label = QLabel("N/A")
        self.laser_sn_label = QLabel("N/A")
        self.vbg_sn_label = QLabel("N/A")
        self.pn_label = QLabel("N/A")
        self.vbg_efficiency_label = QLabel("N/A")
        self.pass_fail_label = QLabel("N/A")
        self.start_time_label = QLabel("N/A")
        self.end_time_label = QLabel("N/A")
        
        # Style pass/fail label
        self.pass_fail_label.setFont(QFont("Arial", 12, QFont.Bold))
        
        metadata_layout.addRow("Operator:", self.operator_label)
        metadata_layout.addRow("Station:", self.station_label)
        metadata_layout.addRow("Laser SN:", self.laser_sn_label)
        metadata_layout.addRow("VBG SN:", self.vbg_sn_label)
        metadata_layout.addRow("Part Number:", self.pn_label)
        metadata_layout.addRow("VBG Efficiency:", self.vbg_efficiency_label)
        metadata_layout.addRow("Pass/Fail:", self.pass_fail_label)
        metadata_layout.addRow("Start Time:", self.start_time_label)
        metadata_layout.addRow("End Time:", self.end_time_label)
        
        metadata_group.setLayout(metadata_layout)
        main_layout.addWidget(metadata_group)
        
        # ========== PLOT SECTION ==========
        plot_group = QGroupBox("Test Results Plot")
        plot_layout = QVBoxLayout()
        
        # Plot controls (checkboxes and export button)
        controls_layout = QHBoxLayout()
        controls_layout.setContentsMargins(5, 5, 5, 5)
        
        # Checkboxes to show/hide plots
        self.show_fwhm_checkbox = QCheckBox("Show FWHM")
        self.show_fwhm_checkbox.setChecked(True)
        self.show_fwhm_checkbox.setStyleSheet("color: #4ecdc4;")
        self.show_fwhm_checkbox.stateChanged.connect(self.on_visibility_changed)
        controls_layout.addWidget(self.show_fwhm_checkbox)
        
        self.show_smsr_checkbox = QCheckBox("Show SMSR")
        self.show_smsr_checkbox.setChecked(True)
        self.show_smsr_checkbox.setStyleSheet("color: #ffd93d;")
        self.show_smsr_checkbox.stateChanged.connect(self.on_visibility_changed)
        controls_layout.addWidget(self.show_smsr_checkbox)
        
        self.show_peak_wl_checkbox = QCheckBox("Show Peak WL")
        self.show_peak_wl_checkbox.setChecked(True)
        self.show_peak_wl_checkbox.setStyleSheet("color: #ff6b9d;")
        self.show_peak_wl_checkbox.stateChanged.connect(self.on_visibility_changed)
        controls_layout.addWidget(self.show_peak_wl_checkbox)
        
        controls_layout.addStretch()
        
        # PDF Export button
        self.export_pdf_button = QPushButton("Export PDF")
        self.export_pdf_button.clicked.connect(self.export_to_pdf)
        controls_layout.addWidget(self.export_pdf_button)
        
        plot_layout.addLayout(controls_layout)
        
        # Create matplotlib figure
        mpl.rcParams.update({
            'figure.facecolor': '#2d2d2d',
            'axes.facecolor': '#2d2d2d',
            'axes.edgecolor': 'white',
            'axes.labelcolor': 'white',
            'xtick.color': 'white',
            'ytick.color': 'white',
            'text.color': 'white',
            'grid.color': 'gray',
            'grid.alpha': 0.3
        })
        
        self.figure = Figure(figsize=(10, 6), facecolor='#2d2d2d')
        self.canvas = FigureCanvas(self.figure)
        self.toolbar = NavigationToolbar(self.canvas, self)
        
        plot_layout.addWidget(self.toolbar)
        plot_layout.addWidget(self.canvas)
        
        plot_group.setLayout(plot_layout)
        main_layout.addWidget(plot_group)
        
        # Store plot line references for visibility control
        self.fwhm_line = None
        self.smsr_line = None
        self.peak_wl_line = None
        self.ax = None
        self.ax2 = None
        self.ax3 = None
        
        # Set stretch factors
        main_layout.setStretchFactor(search_group, 0)
        main_layout.setStretchFactor(metadata_group, 0)
        main_layout.setStretchFactor(plot_group, 1)
    
    def connect_to_database(self):
        """Connect to database"""
        try:
            settings = self.settings_manager.settings
            # Access dataclass attributes directly, not as dictionary
            server = getattr(settings, 'database_server', '451-srv-ipssql1\\ipssqlsrv')
            database = getattr(settings, 'database_name', 'IPSMES')
            
            self.db_manager = DatabaseManager(server=server, database=database)
            if self.db_manager.connect():
                self.statusBar().showMessage("Connected to database", 3000)
            else:
                QMessageBox.warning(self, "Database Connection", 
                                  "Failed to connect to database. Please check settings.")
                self.statusBar().showMessage("Database connection failed", 5000)
        except Exception as e:
            QMessageBox.critical(self, "Database Error", 
                               f"Error connecting to database: {e}")
            self.statusBar().showMessage(f"Database error: {e}", 5000)
    
    def search_tests(self):
        """Search for tests by serial number"""
        serial_number = self.serial_number_input.text().strip()
        
        if not serial_number:
            QMessageBox.warning(self, "Search Error", "Please enter a serial number")
            return
        
        if not self.db_manager or not self.db_manager.is_connected():
            QMessageBox.warning(self, "Database Error", "Not connected to database")
            return
        
        try:
            # Search both Laser SN and VBG SN
            self.current_tests = self.db_manager.search_tests_by_serial_number(
                serial_number, search_laser_sn=True, search_vbg_sn=True
            )
            
            if not self.current_tests:
                QMessageBox.information(self, "No Results", 
                                     f"No tests found for serial number: {serial_number}")
                self.test_combo.clear()
                self.clear_display()
                return
            
            # Populate dropdown with test results
            self.test_combo.clear()
            for test in self.current_tests:
                # Format timestamp for display
                start_time = test.get('start_time')
                if start_time:
                    if isinstance(start_time, str):
                        try:
                            start_time = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                        except:
                            pass
                    if isinstance(start_time, datetime):
                        timestamp_str = start_time.strftime("%Y-%m-%d %H:%M:%S")
                    else:
                        timestamp_str = str(start_time)
                else:
                    timestamp_str = "Unknown"
                
                display_text = f"{timestamp_str} - {test.get('status', 'N/A')}"
                self.test_combo.addItem(display_text, test.get('test_id'))
            
            # Select first (latest) test
            if self.test_combo.count() > 0:
                self.test_combo.setCurrentIndex(0)
                self.on_test_selected(0)
            
            self.statusBar().showMessage(f"Found {len(self.current_tests)} test(s)", 3000)
            
        except Exception as e:
            QMessageBox.critical(self, "Search Error", f"Error searching tests: {e}")
            self.statusBar().showMessage(f"Search error: {e}", 5000)
    
    def on_test_selected(self, index: int):
        """Handle test selection from dropdown"""
        if index < 0 or index >= len(self.current_tests):
            return
        
        test = self.current_tests[index]
        self.current_test_id = test.get('test_id')
        
        # Update metadata display
        self.update_metadata_display(test)
        
        # Load and plot measurements
        self.load_and_plot_measurements()
    
    def update_metadata_display(self, test: Dict[str, Any]):
        """Update metadata display with test information"""
        self.operator_label.setText(test.get('operator_name', 'N/A'))
        self.station_label.setText(test.get('station_name', 'N/A'))
        self.laser_sn_label.setText(test.get('laser_sn', 'N/A'))
        self.vbg_sn_label.setText(test.get('vbg_sn', 'N/A'))
        self.pn_label.setText(test.get('pn', 'N/A'))
        
        vbg_eff = test.get('vbg_efficiency', 0.0)
        self.vbg_efficiency_label.setText(f"{vbg_eff:.2f}" if vbg_eff else "N/A")
        
        # Pass/Fail display
        pass_fail = test.get('pass_fail')
        if pass_fail is True:
            self.pass_fail_label.setText("PASS")
            self.pass_fail_label.setStyleSheet("color: #4ecdc4; font-weight: bold;")
        elif pass_fail is False:
            self.pass_fail_label.setText("FAIL")
            self.pass_fail_label.setStyleSheet("color: #ff6b9d; font-weight: bold;")
        else:
            self.pass_fail_label.setText("N/A")
            self.pass_fail_label.setStyleSheet("color: gray;")
        
        # Timestamps
        start_time = test.get('start_time')
        if start_time:
            if isinstance(start_time, str):
                try:
                    start_time = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                except:
                    pass
            if isinstance(start_time, datetime):
                self.start_time_label.setText(start_time.strftime("%Y-%m-%d %H:%M:%S"))
            else:
                self.start_time_label.setText(str(start_time))
        else:
            self.start_time_label.setText("N/A")
        
        end_time = test.get('end_time')
        if end_time:
            if isinstance(end_time, str):
                try:
                    end_time = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                except:
                    pass
            if isinstance(end_time, datetime):
                self.end_time_label.setText(end_time.strftime("%Y-%m-%d %H:%M:%S"))
            else:
                self.end_time_label.setText(str(end_time))
        else:
            self.end_time_label.setText("N/A")
    
    def load_and_plot_measurements(self):
        """Load measurements for current test and plot them"""
        if not self.current_test_id or not self.db_manager:
            return
        
        try:
            # Load measurements
            self.current_measurements = self.db_manager.get_measurements_for_test(self.current_test_id)
            
            if not self.current_measurements:
                self.clear_plot()
                self.statusBar().showMessage("No measurements found for this test", 3000)
                return
            
            # Plot measurements
            self.plot_measurements()
            
            self.statusBar().showMessage(f"Loaded {len(self.current_measurements)} measurement(s)", 3000)
            
        except Exception as e:
            QMessageBox.critical(self, "Load Error", f"Error loading measurements: {e}")
            self.statusBar().showMessage(f"Load error: {e}", 5000)
    
    def plot_measurements(self):
        """Plot measurements on the figure"""
        if not self.current_measurements:
            return
        
        # Clear previous plot
        self.figure.clear()
        
        # Extract data
        temperatures = [m['temperature'] for m in self.current_measurements]
        fwhm_values = [m['fwhm'] for m in self.current_measurements]
        smsr_values = [m['smsr'] if m['smsr'] is not None else np.nan for m in self.current_measurements]
        peak_wl_values = [m['peak_wavelength'] if m['peak_wavelength'] is not None else np.nan 
                         for m in self.current_measurements]
        
        # Create subplot
        self.ax = self.figure.add_subplot(111, facecolor='#2d2d2d')
        self.ax.set_xlabel('Temperature (°C)', color='white', fontsize=11)
        self.ax.set_ylabel('FWHM (nm)', color='white', fontsize=11)
        self.ax.set_title('FWHM, SMSR & Peak WL vs Temperature', color='white', fontsize=12, fontweight='bold')
        self.ax.grid(True, alpha=0.3, color='gray', linestyle='--')
        self.ax.tick_params(colors='white')
        self.ax.spines['bottom'].set_color('white')
        self.ax.spines['top'].set_color('white')
        self.ax.spines['right'].set_color('white')
        self.ax.spines['left'].set_color('#4ecdc4')
        
        # Plot FWHM (if enabled)
        if self.show_fwhm_checkbox.isChecked():
            self.fwhm_line = self.ax.plot(temperatures, fwhm_values, 'o-', color='#4ecdc4', label='FWHM', linewidth=2, markersize=6)[0]
            self.ax.tick_params(colors='white', axis='y', labelcolor='#4ecdc4')
        else:
            self.fwhm_line = None
        
        # Create secondary y-axis for SMSR
        self.ax2 = self.ax.twinx()
        if self.show_smsr_checkbox.isChecked():
            self.ax2.set_ylabel('SMSR (dB)', color='#ffd93d', fontsize=11)
            self.smsr_line = self.ax2.plot(temperatures, smsr_values, 's-', color='#ffd93d', label='SMSR', linewidth=2, markersize=6)[0]
            self.ax2.tick_params(colors='white', axis='y', labelcolor='#ffd93d')
            self.ax2.spines['right'].set_color('#ffd93d')
        else:
            self.smsr_line = None
            self.ax2.set_ylabel('', color='#ffd93d', fontsize=11)
        
        # Create tertiary y-axis for Peak Wavelength
        self.ax3 = self.ax.twinx()
        self.ax3.spines['right'].set_position(('outward', 60))
        if self.show_peak_wl_checkbox.isChecked():
            self.ax3.set_ylabel('Peak WL (nm)', color='#ff6b9d', fontsize=11)
            self.peak_wl_line = self.ax3.plot(temperatures, peak_wl_values, '^-', color='#ff6b9d', label='Peak WL', linewidth=2, markersize=6)[0]
            self.ax3.tick_params(colors='white', axis='y', labelcolor='#ff6b9d')
            self.ax3.spines['right'].set_color('#ff6b9d')
        else:
            self.peak_wl_line = None
            self.ax3.set_ylabel('', color='#ff6b9d', fontsize=11)
        
        # Add legend with only visible plots
        lines = []
        labels = []
        if self.fwhm_line:
            lines.append(self.fwhm_line)
            labels.append('FWHM')
        if self.smsr_line:
            lines.append(self.smsr_line)
            labels.append('SMSR')
        if self.peak_wl_line:
            lines.append(self.peak_wl_line)
            labels.append('Peak WL')
        
        if lines:
            self.ax.legend(lines, labels, loc='upper left', facecolor='#2d2d2d', edgecolor='white', labelcolor='white')
        
        # Refresh canvas
        self.figure.tight_layout()
        self.canvas.draw()
    
    def on_visibility_changed(self):
        """Handle checkbox state changes - redraw plot with updated visibility"""
        if self.current_measurements:
            self.plot_measurements()
    
    def export_to_pdf(self):
        """Export the current plot to PDF with metadata and logo"""
        if not self.current_measurements:
            QMessageBox.warning(self, "Export Error", "No plot data to export. Please search for a test first.")
            return
        
        # Get test info for default filename
        test_info = ""
        test = None
        if self.current_tests and self.current_test_id:
            test = next((t for t in self.current_tests if t.get('test_id') == self.current_test_id), None)
            if test:
                laser_sn = test.get('laser_sn', 'Unknown')
                vbg_sn = test.get('vbg_sn', 'Unknown')
                start_time = test.get('start_time')
                if start_time:
                    if isinstance(start_time, str):
                        try:
                            start_time = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                        except:
                            pass
                    if isinstance(start_time, datetime):
                        timestamp_str = start_time.strftime("%Y%m%d_%H%M%S")
                        test_info = f"{laser_sn}_{vbg_sn}_{timestamp_str}"
        
        # Open file dialog
        default_filename = f"VBG_Test_{test_info}.pdf" if test_info else "VBG_Test_Plot.pdf"
        filename, _ = QFileDialog.getSaveFileName(
            self, 
            "Export Report to PDF", 
            default_filename,
            "PDF Files (*.pdf);;All Files (*)"
        )
        
        if filename:
            try:
                # Create a new figure for PDF export with metadata and logo
                self._create_pdf_with_metadata(filename, test)
                QMessageBox.information(self, "Export Successful", 
                                      f"Report exported successfully to:\n{filename}")
                self.statusBar().showMessage(f"Exported to {filename}", 3000)
            except Exception as e:
                QMessageBox.critical(self, "Export Error", 
                                   f"Failed to export report:\n{e}")
                self.statusBar().showMessage(f"Export error: {e}", 5000)
    
    def _create_pdf_with_metadata(self, filename: str, test: Optional[Dict[str, Any]]):
        """Create PDF with metadata, logo, and plot"""
        from matplotlib.backends.backend_pdf import PdfPages
        from matplotlib.patches import Rectangle
        import matplotlib.patches as mpatches
        
        # Create PDF pages
        with PdfPages(filename) as pdf:
            # Create figure for the report page
            fig = mpl.figure.Figure(figsize=(11, 8.5), facecolor='white')  # US Letter size
            
            # Create header with title
            header_ax = fig.add_axes([0.1, 0.95, 0.8, 0.04], frameon=False)
            header_ax.set_xlim(0, 1)
            header_ax.set_ylim(0, 1)
            header_ax.axis('off')
            
            # Add title
            header_ax.text(0.5, 0.5, 'VBG Stability Test Report', 
                         ha='center', va='center', fontsize=18, fontweight='bold')
            
            # Add metadata section - positioned below header
            # Use two columns to fit all metadata
            metadata_y_start = 0.90  # Start below header
            metadata_height = 0.50  # Height for metadata section
            metadata_ax = fig.add_axes([0.1, metadata_y_start - metadata_height, 0.8, metadata_height], frameon=False)
            metadata_ax.set_xlim(0, 1)
            metadata_ax.set_ylim(0, 1)
            metadata_ax.axis('off')
            
            if test:
                # Format timestamps
                start_time_str = "N/A"
                end_time_str = "N/A"
                vbg_start_time_str = "N/A"
                stability_start_time_str = "N/A"
                
                start_time = test.get('start_time')
                if start_time:
                    if isinstance(start_time, str):
                        try:
                            start_time = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                        except:
                            pass
                    if isinstance(start_time, datetime):
                        start_time_str = start_time.strftime("%Y-%m-%d %H:%M:%S")
                
                end_time = test.get('end_time')
                if end_time:
                    if isinstance(end_time, str):
                        try:
                            end_time = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                        except:
                            pass
                    if isinstance(end_time, datetime):
                        end_time_str = end_time.strftime("%Y-%m-%d %H:%M:%S")
                
                vbg_start = test.get('vbg_start_time')
                if vbg_start:
                    if isinstance(vbg_start, str):
                        try:
                            vbg_start = datetime.fromisoformat(vbg_start.replace('Z', '+00:00'))
                        except:
                            pass
                    if isinstance(vbg_start, datetime):
                        vbg_start_time_str = vbg_start.strftime("%Y-%m-%d %H:%M:%S")
                
                stability_start = test.get('stability_test_start_time')
                if stability_start:
                    if isinstance(stability_start, str):
                        try:
                            stability_start = datetime.fromisoformat(stability_start.replace('Z', '+00:00'))
                        except:
                            pass
                    if isinstance(stability_start, datetime):
                        stability_start_time_str = stability_start.strftime("%Y-%m-%d %H:%M:%S")
                
                # Pass/Fail status
                pass_fail = test.get('pass_fail')
                pass_fail_str = "PASS" if pass_fail is True else "FAIL" if pass_fail is False else "N/A"
                pass_fail_color = '#00AA00' if pass_fail is True else '#AA0000' if pass_fail is False else '#666666'
                
                # Create metadata table
                metadata_data = [
                    ['Operator:', test.get('operator_name', 'N/A')],
                    ['Station:', test.get('station_name', 'N/A')],
                    ['Laser SN:', test.get('laser_sn', 'N/A')],
                    ['VBG SN:', test.get('vbg_sn', 'N/A')],
                    ['Part Number:', test.get('pn', 'N/A')],
                    ['VBG Efficiency:', f"{test.get('vbg_efficiency', 0.0):.2f}" if test.get('vbg_efficiency') else 'N/A'],
                    ['Test Status:', test.get('status', 'N/A')],
                    ['Pass/Fail:', pass_fail_str],
                    ['VBG Start Time:', vbg_start_time_str],
                    ['Stability Test Start:', stability_start_time_str],
                    ['Test Start Time:', start_time_str],
                    ['Test End Time:', end_time_str],
                    ['Number of Measurements:', str(len(self.current_measurements))],
                ]
                
                # Draw metadata table in two columns
                # Left column
                left_column = metadata_data[:7]  # First 7 items
                right_column = metadata_data[7:]  # Remaining items
                
                y_pos = 0.98
                row_height = 0.065
                
                # Draw left column
                for row in left_column:
                    # Label
                    metadata_ax.text(0.05, y_pos, row[0], fontsize=9, fontweight='bold', 
                                   ha='left', va='top', color='black')
                    # Value
                    if row[0] == 'Pass/Fail:':
                        # Highlight Pass/Fail with background color and bold text
                        metadata_ax.text(0.28, y_pos, row[1], fontsize=11, color=pass_fail_color,
                                       fontweight='bold', ha='left', va='top')
                    else:
                        metadata_ax.text(0.28, y_pos, row[1], fontsize=9, ha='left', va='top', color='black')
                    y_pos -= row_height
                
                # Draw right column
                y_pos = 0.98
                for row in right_column:
                    # Label
                    metadata_ax.text(0.52, y_pos, row[0], fontsize=9, fontweight='bold', 
                                   ha='left', va='top', color='black')
                    # Value
                    metadata_ax.text(0.75, y_pos, row[1], fontsize=9, ha='left', va='top', color='black')
                    y_pos -= row_height
            
            # Add plot section - positioned below metadata
            plot_y_start = metadata_y_start - metadata_height - 0.02  # Small gap
            plot_height = 0.35
            plot_ax = fig.add_axes([0.1, 0.05, 0.85, plot_height])
            
            # Recreate plot on white background for PDF
            if self.current_measurements:
                temperatures = [m['temperature'] for m in self.current_measurements]
                fwhm_values = [m['fwhm'] for m in self.current_measurements]
                smsr_values = [m['smsr'] if m['smsr'] is not None else np.nan for m in self.current_measurements]
                peak_wl_values = [m['peak_wavelength'] if m['peak_wavelength'] is not None else np.nan 
                                 for m in self.current_measurements]
                
                plot_ax.set_xlabel('Temperature (°C)', fontsize=10)
                plot_ax.set_ylabel('FWHM (nm)', fontsize=10, color='#4ecdc4')
                plot_ax.set_title('FWHM, SMSR & Peak WL vs Temperature', fontsize=11, fontweight='bold')
                plot_ax.grid(True, alpha=0.3, linestyle='--')
                plot_ax.tick_params(axis='y', labelcolor='#4ecdc4')
                
                lines = []
                labels = []
                
                # Plot FWHM if visible
                if self.show_fwhm_checkbox.isChecked():
                    line1 = plot_ax.plot(temperatures, fwhm_values, 'o-', color='#4ecdc4', 
                                       label='FWHM', linewidth=2, markersize=4)[0]
                    lines.append(line1)
                    labels.append('FWHM')
                
                # Plot SMSR if visible
                if self.show_smsr_checkbox.isChecked():
                    ax2 = plot_ax.twinx()
                    ax2.set_ylabel('SMSR (dB)', fontsize=10, color='#ffd93d')
                    line2 = ax2.plot(temperatures, smsr_values, 's-', color='#ffd93d', 
                                   label='SMSR', linewidth=2, markersize=4)[0]
                    lines.append(line2)
                    labels.append('SMSR')
                    ax2.tick_params(axis='y', labelcolor='#ffd93d')
                
                # Plot Peak WL if visible
                if self.show_peak_wl_checkbox.isChecked():
                    ax3 = plot_ax.twinx()
                    ax3.spines['right'].set_position(('outward', 60))
                    ax3.set_ylabel('Peak WL (nm)', fontsize=10, color='#ff6b9d')
                    line3 = ax3.plot(temperatures, peak_wl_values, '^-', color='#ff6b9d', 
                                   label='Peak WL', linewidth=2, markersize=4)[0]
                    lines.append(line3)
                    labels.append('Peak WL')
                    ax3.tick_params(axis='y', labelcolor='#ff6b9d')
                
                if lines:
                    plot_ax.legend(lines, labels, loc='upper left', fontsize=9)
            
            fig.tight_layout()
            pdf.savefig(fig, bbox_inches='tight', facecolor='white')
            # Close figure to free memory
            import matplotlib.pyplot as plt
            plt.close(fig)
    
    def clear_plot(self):
        """Clear the plot"""
        self.figure.clear()
        self.fwhm_line = None
        self.smsr_line = None
        self.peak_wl_line = None
        self.ax = None
        self.ax2 = None
        self.ax3 = None
        self.canvas.draw()
    
    def clear_display(self):
        """Clear all display fields"""
        self.operator_label.setText("N/A")
        self.station_label.setText("N/A")
        self.laser_sn_label.setText("N/A")
        self.vbg_sn_label.setText("N/A")
        self.pn_label.setText("N/A")
        self.vbg_efficiency_label.setText("N/A")
        self.pass_fail_label.setText("N/A")
        self.start_time_label.setText("N/A")
        self.end_time_label.setText("N/A")
        self.clear_plot()


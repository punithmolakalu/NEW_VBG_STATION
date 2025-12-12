"""
Plotting utilities for real-time FWHM vs Temperature display
"""

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QCheckBox
from PyQt5.QtCore import Qt

# Import matplotlib and set backend BEFORE importing backend-specific modules
import matplotlib
matplotlib.use('Qt5Agg')  # Ensure Qt5 backend
import numpy as np

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure
from typing import Optional, List
from models.measurement import MeasurementPoint, PassFailCriteria


class PlotWidget(QWidget):
    """Real-time plotting widget for FWHM vs Temperature"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # Set dark theme for matplotlib - configure rcParams directly
        matplotlib.rcParams.update({
            'figure.facecolor': '#2d2d2d',
            'axes.facecolor': '#2d2d2d',
            'axes.edgecolor': 'white',
            'axes.labelcolor': 'white',
            'xtick.color': 'white',
            'ytick.color': 'white',
            'text.color': 'white',
            'grid.color': 'gray',
            'grid.alpha': 0.3,
            'axes.labelsize': 12,
            'axes.titlesize': 12,
            'xtick.labelsize': 10,
            'ytick.labelsize': 10
        })
        
        self.figure = Figure(figsize=(8, 5), facecolor='#2d2d2d')  # Decreased height to 5
        # Adjust subplot parameters to ensure x-axis label and title are visible
        self.figure.subplots_adjust(bottom=0.15, top=0.90, left=0.1, right=0.95)
        self.canvas = FigureCanvas(self.figure)
        
        # Add navigation toolbar with zoom, pan, and other tools
        self.toolbar = NavigationToolbar(self.canvas, self)
        
        # Create toolbar row with checkboxes on the right
        toolbar_row = QHBoxLayout()
        toolbar_row.setContentsMargins(5, 2, 5, 2)  # Reduced vertical margins
        toolbar_row.setSpacing(5)  # Minimal spacing
        toolbar_row.addWidget(self.toolbar)
        toolbar_row.addStretch()
        
        # Add checkboxes to show/hide plots on the right side
        self.show_fwhm_checkbox = QCheckBox("Show FWHM")
        self.show_fwhm_checkbox.setChecked(True)
        self.show_fwhm_checkbox.setStyleSheet("color: #4ecdc4;")
        self.show_fwhm_checkbox.stateChanged.connect(self._on_visibility_changed)
        toolbar_row.addWidget(self.show_fwhm_checkbox)
        
        self.show_smsr_checkbox = QCheckBox("Show SMSR")
        self.show_smsr_checkbox.setChecked(True)
        self.show_smsr_checkbox.setStyleSheet("color: #ffd93d;")
        self.show_smsr_checkbox.stateChanged.connect(self._on_visibility_changed)
        toolbar_row.addWidget(self.show_smsr_checkbox)
        
        self.show_peak_wl_checkbox = QCheckBox("Show Peak WL")
        self.show_peak_wl_checkbox.setChecked(True)
        self.show_peak_wl_checkbox.setStyleSheet("color: #ff6b9d;")
        self.show_peak_wl_checkbox.stateChanged.connect(self._on_visibility_changed)
        toolbar_row.addWidget(self.show_peak_wl_checkbox)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)  # Remove spacing between rows
        layout.addLayout(toolbar_row)
        layout.addWidget(self.canvas, 1)  # Give canvas stretch factor to maximize height
        self.setLayout(layout)
        
        # Store plot line references for visibility control
        self.fwhm_line = None
        self.fwhm_scatter = None
        self.smsr_line = None
        self.smsr_scatter = None
        self.peak_wl_line = None
        self.peak_wl_scatter = None
        
        self.ax = self.figure.add_subplot(111, facecolor='#2d2d2d')
        self.ax.set_xlabel('Temperature (°C)', color='white', fontsize=11, fontweight='bold', labelpad=10)
        self.ax.set_ylabel('FWHM (nm)', color='white', fontsize=11, fontweight='bold')
        self.ax.set_title('FWHM, SMSR & Peak WL vs Temperature', color='white', fontsize=11, fontweight='bold', pad=10)
        self.ax.grid(True, alpha=0.3, color='gray', linestyle='--')
        self.ax.tick_params(colors='white', axis='y', labelcolor='#4ecdc4', labelsize=10)
        self.ax.tick_params(colors='white', axis='x', labelsize=10)
        self.ax.spines['bottom'].set_color('white')
        self.ax.spines['top'].set_color('white')
        self.ax.spines['right'].set_color('white')
        self.ax.spines['left'].set_color('#4ecdc4')
        
        # Create secondary y-axis for SMSR (dB)
        self.ax2 = self.ax.twinx()
        self.ax2.set_ylabel('SMSR (dB)', color='#ffd93d', fontsize=11)
        self.ax2.tick_params(colors='white', axis='y', labelcolor='#ffd93d')
        self.ax2.spines['right'].set_color('#ffd93d')
        self.ax2.spines['left'].set_color('white')
        
        # Create tertiary y-axis for Peak Wavelength (nm) - offset to the right
        self.ax3 = self.ax.twinx()
        self.ax3.spines['right'].set_position(('outward', 60))  # Offset to the right
        self.ax3.set_ylabel('Peak Wavelength (nm)', color='#ff6b9d', fontsize=11)
        self.ax3.tick_params(colors='white', axis='y', labelcolor='#ff6b9d')
        self.ax3.spines['right'].set_color('#ff6b9d')
        
        # Data storage
        self.temperatures: List[float] = []
        self.fwhm_values: List[float] = []
        self.smsr_values: List[Optional[float]] = []
        self.peak_wl_values: List[Optional[float]] = []
        self.temperature_profile: Optional[List[float]] = None  # Expected temperature profile
        self.line = None
        
        # Pass/fail lines
        self.fwhm_upper_line = None
        self.fwhm_lower_line = None
        self.smsr_upper_line = None
        self.smsr_lower_line = None
        self.criteria: Optional[PassFailCriteria] = None
    
    def set_temperature_profile(self, temp_points: List[float]):
        """Set the expected temperature profile to display"""
        self.temperature_profile = temp_points
    
    def add_pass_fail_lines(self, criteria: PassFailCriteria):
        """Add pass/fail threshold lines to plot"""
        self.criteria = criteria
        
        # Get current x-axis limits or use default
        xlim = self.ax.get_xlim()
        if xlim[0] == 0 and xlim[1] == 1:
            xlim = (20, 50)  # Default range
        
        if criteria.fwhm_enable:
            # Remove existing lines if any
            if self.fwhm_upper_line:
                self.fwhm_upper_line.remove()
            if self.fwhm_lower_line:
                self.fwhm_lower_line.remove()
            
            # Draw upper and lower limit lines on FWHM axis
            self.fwhm_upper_line = self.ax.axhline(
                y=criteria.fwhm_upper_limit,
                color='#ff6b6b',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'FWHM Upper ({criteria.fwhm_upper_limit:.3f} nm)'
            )
            self.fwhm_lower_line = self.ax.axhline(
                y=criteria.fwhm_lower_limit,
                color='#ff6b6b',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'FWHM Lower ({criteria.fwhm_lower_limit:.3f} nm)'
            )
        
        if criteria.smsr_enable:
            # Remove existing lines if any
            if self.smsr_upper_line:
                self.smsr_upper_line.remove()
            if self.smsr_lower_line:
                self.smsr_lower_line.remove()
            
            # Draw upper and lower limit lines on SMSR axis
            self.smsr_upper_line = self.ax2.axhline(
                y=criteria.smsr_upper_limit,
                color='#ffa500',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'SMSR Upper ({criteria.smsr_upper_limit:.1f} dB)'
            )
            self.smsr_lower_line = self.ax2.axhline(
                y=criteria.smsr_lower_limit,
                color='#ffa500',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'SMSR Lower ({criteria.smsr_lower_limit:.1f} dB)'
            )
        
        # Combine legends from all axes
        lines1, labels1 = self.ax.get_legend_handles_labels()
        lines2, labels2 = self.ax2.get_legend_handles_labels()
        self.ax.legend(lines1 + lines2, labels1 + labels2, 
                      loc='best', facecolor='#2d2d2d', edgecolor='white', labelcolor='white')
        
        self.canvas.draw()
    
    def update_plot(self, measurement: MeasurementPoint):
        """
        Update plot with new measurement point
        
        Args:
            measurement: MeasurementPoint to add
        """
        self.temperatures.append(measurement.temperature)
        self.fwhm_values.append(measurement.fwhm)
        self.smsr_values.append(measurement.smsr)
        self.peak_wl_values.append(measurement.peak_wavelength)
        
        # Clear and redraw all axes
        self.ax.clear()
        self.ax2.clear()
        self.ax3.clear()
        
        # Ensure figure has proper margins for x-axis label visibility
        self.figure.subplots_adjust(bottom=0.15, top=0.90, left=0.1, right=0.95)
        
        # Reconfigure axes
        self.ax.set_facecolor('#2d2d2d')
        self.ax.set_xlabel('Temperature (°C)', color='white', fontsize=11, fontweight='bold', labelpad=10)
        self.ax.set_ylabel('FWHM (nm)', color='#4ecdc4', fontsize=11)
        self.ax.set_title('FWHM, SMSR & Peak WL vs Temperature', color='white', fontsize=11, fontweight='bold', pad=10)
        self.ax.grid(True, alpha=0.3, color='gray', linestyle='--')
        self.ax.tick_params(colors='white', axis='x', labelsize=10)
        self.ax.tick_params(colors='#4ecdc4', axis='y', labelcolor='#4ecdc4')
        self.ax.spines['bottom'].set_color('white')
        self.ax.spines['top'].set_color('white')
        self.ax.spines['right'].set_color('white')
        self.ax.spines['left'].set_color('#4ecdc4')
        
        # Configure SMSR axis (right)
        self.ax2.set_ylabel('SMSR (dB)', color='#ffd93d', fontsize=11)
        self.ax2.tick_params(colors='#ffd93d', axis='y', labelcolor='#ffd93d')
        self.ax2.spines['right'].set_color('#ffd93d')
        self.ax2.spines['left'].set_color('white')
        self.ax2.spines['top'].set_color('white')
        self.ax2.spines['bottom'].set_color('white')
        
        # Configure Peak WL axis (right, offset)
        self.ax3.spines['right'].set_position(('outward', 60))
        self.ax3.set_ylabel('Peak Wavelength (nm)', color='#ff6b9d', fontsize=11)
        self.ax3.tick_params(colors='#ff6b9d', axis='y', labelcolor='#ff6b9d')
        self.ax3.spines['right'].set_color('#ff6b9d')
        self.ax3.spines['left'].set_color('white')
        self.ax3.spines['top'].set_color('white')
        self.ax3.spines['bottom'].set_color('white')
        
        # Plot temperature profile if available
        if self.temperature_profile and len(self.temperature_profile) > 0:
            temp_min = min(self.temperature_profile)
            temp_max = max(self.temperature_profile)
            for temp in self.temperature_profile:
                self.ax.axvline(x=temp, color='#555555', linestyle=':', alpha=0.3, linewidth=1)
        
        # Plot actual data
        if len(self.temperatures) > 0:
            # Plot FWHM on left axis (if visible)
            if self.show_fwhm_checkbox.isChecked():
                self.fwhm_line = self.ax.plot(self.temperatures, self.fwhm_values, 
                            color='#4ecdc4', marker='o', markersize=8, 
                            linewidth=2.5, label='FWHM', markerfacecolor='#4ecdc4',
                            markeredgecolor='white', markeredgewidth=1.5, zorder=3)[0]
                self.fwhm_scatter = self.ax.scatter(self.temperatures, self.fwhm_values, 
                              color='#4ecdc4', s=100, alpha=0.8, zorder=4)
            else:
                self.fwhm_line = None
                self.fwhm_scatter = None
            
            # Plot SMSR on right axis (filter out None values, if visible)
            if self.show_smsr_checkbox.isChecked():
                smsr_valid = [(t, s) for t, s in zip(self.temperatures, self.smsr_values) if s is not None]
                if smsr_valid:
                    temps_smsr, smsr_vals = zip(*smsr_valid)
                    self.smsr_line = self.ax2.plot(temps_smsr, smsr_vals,
                                color='#ffd93d', marker='s', markersize=8,
                                linewidth=2.5, label='SMSR', markerfacecolor='#ffd93d',
                                markeredgecolor='white', markeredgewidth=1.5, zorder=3)[0]
                    self.smsr_scatter = self.ax2.scatter(temps_smsr, smsr_vals,
                                   color='#ffd93d', s=100, alpha=0.8, zorder=4)
                else:
                    self.smsr_line = None
                    self.smsr_scatter = None
            else:
                self.smsr_line = None
                self.smsr_scatter = None
            
            # Plot Peak Wavelength on tertiary axis (filter out None values, if visible)
            if self.show_peak_wl_checkbox.isChecked():
                peak_wl_valid = [(t, wl) for t, wl in zip(self.temperatures, self.peak_wl_values) if wl is not None]
                if peak_wl_valid:
                    temps_wl, wl_vals = zip(*peak_wl_valid)
                    self.peak_wl_line = self.ax3.plot(temps_wl, wl_vals,
                                color='#ff6b9d', marker='^', markersize=8,
                                linewidth=2.5, label='Peak WL', markerfacecolor='#ff6b9d',
                                markeredgecolor='white', markeredgewidth=1.5, zorder=3)[0]
                    self.peak_wl_scatter = self.ax3.scatter(temps_wl, wl_vals,
                                   color='#ff6b9d', s=100, alpha=0.8, zorder=4)
                else:
                    self.peak_wl_line = None
                    self.peak_wl_scatter = None
            else:
                self.peak_wl_line = None
                self.peak_wl_scatter = None
        
        # Auto-scale axes
        if len(self.temperatures) > 0:
            temp_min = min(self.temperatures)
            temp_max = max(self.temperatures)
            temp_range = temp_max - temp_min
            if temp_range > 0:
                self.ax.set_xlim(temp_min - temp_range * 0.1, temp_max + temp_range * 0.1)
                self.ax2.set_xlim(temp_min - temp_range * 0.1, temp_max + temp_range * 0.1)
                self.ax3.set_xlim(temp_min - temp_range * 0.1, temp_max + temp_range * 0.1)
            
            # Scale FWHM axis
            fwhm_min = min(self.fwhm_values)
            fwhm_max = max(self.fwhm_values)
            fwhm_range = fwhm_max - fwhm_min
            if fwhm_range > 0:
                self.ax.set_ylim(fwhm_min - fwhm_range * 0.15, fwhm_max + fwhm_range * 0.15)
            
            # Scale SMSR axis
            smsr_valid_vals = [s for s in self.smsr_values if s is not None]
            if smsr_valid_vals:
                smsr_min = min(smsr_valid_vals)
                smsr_max = max(smsr_valid_vals)
                smsr_range = smsr_max - smsr_min
                if smsr_range > 0:
                    self.ax2.set_ylim(smsr_min - smsr_range * 0.15, smsr_max + smsr_range * 0.15)
            
            # Scale Peak WL axis
            peak_wl_valid_vals = [wl for wl in self.peak_wl_values if wl is not None]
            if peak_wl_valid_vals:
                wl_min = min(peak_wl_valid_vals)
                wl_max = max(peak_wl_valid_vals)
                wl_range = wl_max - wl_min
                if wl_range > 0:
                    self.ax3.set_ylim(wl_min - wl_range * 0.15, wl_max + wl_range * 0.15)
        
        # Redraw pass/fail lines if criteria set
        lines = []
        labels = []
        
        if self.criteria and self.criteria.fwhm_enable:
            self.fwhm_upper_line = self.ax.axhline(
                y=self.criteria.fwhm_upper_limit,
                color='#ff6b6b',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'FWHM Upper ({self.criteria.fwhm_upper_limit:.3f} nm)',
                zorder=2
            )
            self.fwhm_lower_line = self.ax.axhline(
                y=self.criteria.fwhm_lower_limit,
                color='#ff6b6b',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'FWHM Lower ({self.criteria.fwhm_lower_limit:.3f} nm)',
                zorder=2
            )
            lines.extend([self.fwhm_upper_line, self.fwhm_lower_line])
            labels.extend([self.fwhm_upper_line.get_label(), self.fwhm_lower_line.get_label()])
        
        if self.criteria and self.criteria.smsr_enable:
            self.smsr_upper_line = self.ax2.axhline(
                y=self.criteria.smsr_upper_limit,
                color='#ffa500',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'SMSR Upper ({self.criteria.smsr_upper_limit:.1f} dB)',
                zorder=2
            )
            self.smsr_lower_line = self.ax2.axhline(
                y=self.criteria.smsr_lower_limit,
                color='#ffa500',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'SMSR Lower ({self.criteria.smsr_lower_limit:.1f} dB)',
                zorder=2
            )
            lines.extend([self.smsr_upper_line, self.smsr_lower_line])
            labels.extend([self.smsr_upper_line.get_label(), self.smsr_lower_line.get_label()])
        
        # Get data line labels
        lines1, labels1 = self.ax.get_legend_handles_labels()
        lines2, labels2 = self.ax2.get_legend_handles_labels()
        lines3, labels3 = self.ax3.get_legend_handles_labels()
        
        # Combine all legends
        all_lines = lines1 + lines2 + lines3 + lines
        all_labels = labels1 + labels2 + labels3 + labels
        
        self.ax.legend(all_lines, all_labels, loc='best', facecolor='#2d2d2d', 
                       edgecolor='white', labelcolor='white', framealpha=0.9)
        self.canvas.draw()
    
    def _on_visibility_changed(self):
        """Handle visibility checkbox changes - redraw plot without adding new data"""
        if len(self.temperatures) > 0:
            # Redraw plot with current data and updated visibility
            # Use update_plot logic but without adding new data
            self._redraw_plot_with_visibility()
    
    def _redraw_plot_with_visibility(self):
        """Redraw plot with current data and updated visibility settings"""
        # Clear axes
        self.ax.clear()
        self.ax2.clear()
        self.ax3.clear()
        
        # Ensure figure has proper margins for x-axis label visibility
        self.figure.subplots_adjust(bottom=0.15, top=0.90, left=0.1, right=0.95)
        
        # Reconfigure axes (same as in update_plot)
        self.ax.set_facecolor('#2d2d2d')
        self.ax.set_xlabel('Temperature (°C)', color='white', fontsize=11, fontweight='bold', labelpad=10)
        self.ax.set_ylabel('FWHM (nm)', color='#4ecdc4', fontsize=12, fontweight='bold')
        self.ax.set_title('FWHM, SMSR & Peak WL vs Temperature', color='white', fontsize=11, fontweight='bold', pad=10)
        self.ax.grid(True, alpha=0.3, color='gray', linestyle='--')
        self.ax.tick_params(colors='white', axis='x', labelsize=10)
        self.ax.tick_params(colors='#4ecdc4', axis='y', labelcolor='#4ecdc4', labelsize=10)
        self.ax.spines['bottom'].set_color('white')
        self.ax.spines['top'].set_color('white')
        self.ax.spines['right'].set_color('white')
        self.ax.spines['left'].set_color('#4ecdc4')
        
        # Configure SMSR axis (right)
        self.ax2.set_ylabel('SMSR (dB)', color='#ffd93d', fontsize=11)
        self.ax2.tick_params(colors='#ffd93d', axis='y', labelcolor='#ffd93d')
        self.ax2.spines['right'].set_color('#ffd93d')
        self.ax2.spines['left'].set_color('white')
        self.ax2.spines['top'].set_color('white')
        self.ax2.spines['bottom'].set_color('white')
        
        # Configure Peak WL axis (right, offset)
        self.ax3.spines['right'].set_position(('outward', 60))
        self.ax3.set_ylabel('Peak Wavelength (nm)', color='#ff6b9d', fontsize=11)
        self.ax3.tick_params(colors='#ff6b9d', axis='y', labelcolor='#ff6b9d')
        self.ax3.spines['right'].set_color('#ff6b9d')
        self.ax3.spines['left'].set_color('white')
        self.ax3.spines['top'].set_color('white')
        self.ax3.spines['bottom'].set_color('white')
        
        # Plot temperature profile if available
        if self.temperature_profile and len(self.temperature_profile) > 0:
            for temp in self.temperature_profile:
                self.ax.axvline(x=temp, color='#555555', linestyle=':', alpha=0.3, linewidth=1)
        
        # Plot actual data with visibility settings
        if len(self.temperatures) > 0:
            # Plot FWHM on left axis (if visible)
            if self.show_fwhm_checkbox.isChecked():
                self.fwhm_line = self.ax.plot(self.temperatures, self.fwhm_values, 
                            color='#4ecdc4', marker='o', markersize=8, 
                            linewidth=2.5, label='FWHM', markerfacecolor='#4ecdc4',
                            markeredgecolor='white', markeredgewidth=1.5, zorder=3)[0]
                self.fwhm_scatter = self.ax.scatter(self.temperatures, self.fwhm_values, 
                              color='#4ecdc4', s=100, alpha=0.8, zorder=4)
            else:
                self.fwhm_line = None
                self.fwhm_scatter = None
            
            # Plot SMSR on right axis (if visible)
            if self.show_smsr_checkbox.isChecked():
                smsr_valid = [(t, s) for t, s in zip(self.temperatures, self.smsr_values) if s is not None]
                if smsr_valid:
                    temps_smsr, smsr_vals = zip(*smsr_valid)
                    self.smsr_line = self.ax2.plot(temps_smsr, smsr_vals,
                                color='#ffd93d', marker='s', markersize=8,
                                linewidth=2.5, label='SMSR', markerfacecolor='#ffd93d',
                                markeredgecolor='white', markeredgewidth=1.5, zorder=3)[0]
                    self.smsr_scatter = self.ax2.scatter(temps_smsr, smsr_vals,
                                   color='#ffd93d', s=100, alpha=0.8, zorder=4)
                else:
                    self.smsr_line = None
                    self.smsr_scatter = None
            else:
                self.smsr_line = None
                self.smsr_scatter = None
            
            # Plot Peak Wavelength on tertiary axis (if visible)
            if self.show_peak_wl_checkbox.isChecked():
                peak_wl_valid = [(t, wl) for t, wl in zip(self.temperatures, self.peak_wl_values) if wl is not None]
                if peak_wl_valid:
                    temps_wl, wl_vals = zip(*peak_wl_valid)
                    self.peak_wl_line = self.ax3.plot(temps_wl, wl_vals,
                                color='#ff6b9d', marker='^', markersize=8,
                                linewidth=2.5, label='Peak WL', markerfacecolor='#ff6b9d',
                                markeredgecolor='white', markeredgewidth=1.5, zorder=3)[0]
                    self.peak_wl_scatter = self.ax3.scatter(temps_wl, wl_vals,
                                   color='#ff6b9d', s=100, alpha=0.8, zorder=4)
                else:
                    self.peak_wl_line = None
                    self.peak_wl_scatter = None
            else:
                self.peak_wl_line = None
                self.peak_wl_scatter = None
        
        # Auto-scale axes
        if len(self.temperatures) > 0:
            temp_min = min(self.temperatures)
            temp_max = max(self.temperatures)
            temp_range = temp_max - temp_min
            if temp_range > 0:
                self.ax.set_xlim(temp_min - temp_range * 0.1, temp_max + temp_range * 0.1)
                self.ax2.set_xlim(temp_min - temp_range * 0.1, temp_max + temp_range * 0.1)
                self.ax3.set_xlim(temp_min - temp_range * 0.1, temp_max + temp_range * 0.1)
            
            # Scale FWHM axis
            if self.show_fwhm_checkbox.isChecked():
                fwhm_min = min(self.fwhm_values)
                fwhm_max = max(self.fwhm_values)
                fwhm_range = fwhm_max - fwhm_min
                if fwhm_range > 0:
                    self.ax.set_ylim(fwhm_min - fwhm_range * 0.15, fwhm_max + fwhm_range * 0.15)
            
            # Scale SMSR axis
            if self.show_smsr_checkbox.isChecked():
                smsr_valid_vals = [s for s in self.smsr_values if s is not None]
                if smsr_valid_vals:
                    smsr_min = min(smsr_valid_vals)
                    smsr_max = max(smsr_valid_vals)
                    smsr_range = smsr_max - smsr_min
                    if smsr_range > 0:
                        self.ax2.set_ylim(smsr_min - smsr_range * 0.15, smsr_max + smsr_range * 0.15)
            
            # Scale Peak WL axis
            if self.show_peak_wl_checkbox.isChecked():
                peak_wl_valid_vals = [wl for wl in self.peak_wl_values if wl is not None]
                if peak_wl_valid_vals:
                    wl_min = min(peak_wl_valid_vals)
                    wl_max = max(peak_wl_valid_vals)
                    wl_range = wl_max - wl_min
                    if wl_range > 0:
                        self.ax3.set_ylim(wl_min - wl_range * 0.15, wl_max + wl_range * 0.15)
        
        # Redraw pass/fail lines if criteria set
        lines = []
        labels = []
        
        if self.criteria and self.criteria.fwhm_enable:
            self.fwhm_upper_line = self.ax.axhline(
                y=self.criteria.fwhm_upper_limit,
                color='#ff6b6b',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'FWHM Upper ({self.criteria.fwhm_upper_limit:.3f} nm)',
                zorder=2
            )
            self.fwhm_lower_line = self.ax.axhline(
                y=self.criteria.fwhm_lower_limit,
                color='#ff6b6b',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'FWHM Lower ({self.criteria.fwhm_lower_limit:.3f} nm)',
                zorder=2
            )
            lines.extend([self.fwhm_upper_line, self.fwhm_lower_line])
            labels.extend([self.fwhm_upper_line.get_label(), self.fwhm_lower_line.get_label()])
        
        if self.criteria and self.criteria.smsr_enable:
            self.smsr_upper_line = self.ax2.axhline(
                y=self.criteria.smsr_upper_limit,
                color='#ffa500',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'SMSR Upper ({self.criteria.smsr_upper_limit:.1f} dB)',
                zorder=2
            )
            self.smsr_lower_line = self.ax2.axhline(
                y=self.criteria.smsr_lower_limit,
                color='#ffa500',
                linestyle='--',
                linewidth=2,
                alpha=0.7,
                label=f'SMSR Lower ({self.criteria.smsr_lower_limit:.1f} dB)',
                zorder=2
            )
            lines.extend([self.smsr_upper_line, self.smsr_lower_line])
            labels.extend([self.smsr_upper_line.get_label(), self.smsr_lower_line.get_label()])
        
        # Get data line labels
        lines1, labels1 = self.ax.get_legend_handles_labels()
        lines2, labels2 = self.ax2.get_legend_handles_labels()
        lines3, labels3 = self.ax3.get_legend_handles_labels()
        
        # Combine all legends
        all_lines = lines1 + lines2 + lines3 + lines
        all_labels = labels1 + labels2 + labels3 + labels
        
        self.ax.legend(all_lines, all_labels, loc='best', facecolor='#2d2d2d', 
                       edgecolor='white', labelcolor='white', framealpha=0.9)
        self.canvas.draw()
    
    def clear_plot(self):
        """Clear all data from plot"""
        self.temperatures.clear()
        self.fwhm_values.clear()
        self.smsr_values.clear()
        self.peak_wl_values.clear()
        self.temperature_profile = None
        self.ax.clear()
        self.ax2.clear()
        self.ax3.clear()
        
        # Reconfigure axes
        self.ax.set_facecolor('#2d2d2d')
        self.ax.set_xlabel('Temperature (°C)', color='white', fontsize=11, fontweight='bold', labelpad=10)
        self.ax.set_ylabel('FWHM (nm)', color='#4ecdc4', fontsize=11)
        self.ax.set_title('FWHM, SMSR & Peak WL vs Temperature', color='white', fontsize=11, fontweight='bold', pad=10)
        self.ax.grid(True, alpha=0.3, color='gray', linestyle='--')
        self.ax.tick_params(colors='white', axis='x', labelsize=10)
        self.ax.tick_params(colors='#4ecdc4', axis='y', labelcolor='#4ecdc4')
        self.ax.spines['bottom'].set_color('white')
        self.ax.spines['top'].set_color('white')
        self.ax.spines['right'].set_color('white')
        self.ax.spines['left'].set_color('#4ecdc4')
        
        self.ax2.set_ylabel('SMSR (dB)', color='#ffd93d', fontsize=11)
        self.ax2.tick_params(colors='#ffd93d', axis='y', labelcolor='#ffd93d')
        self.ax2.spines['right'].set_color('#ffd93d')
        
        self.ax3.spines['right'].set_position(('outward', 60))
        self.ax3.set_ylabel('Peak Wavelength (nm)', color='#ff6b9d', fontsize=11)
        self.ax3.tick_params(colors='#ff6b9d', axis='y', labelcolor='#ff6b9d')
        self.ax3.spines['right'].set_color('#ff6b9d')
        
        self.fwhm_upper_line = None
        self.fwhm_lower_line = None
        self.smsr_upper_line = None
        self.smsr_lower_line = None
        self.canvas.draw()
    
    def save_plot(self, filepath: str):
        """Save plot to file"""
        self.figure.savefig(filepath, dpi=150, bbox_inches='tight')


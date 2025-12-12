"""
Metadata input dialog
"""

from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QDoubleSpinBox, QPushButton, QFormLayout, QComboBox, QMessageBox)
from PyQt5.QtCore import Qt
from typing import Optional


class MetadataDialog(QDialog):
    """Dialog for collecting test metadata"""
    
    def __init__(self, parent=None, db_manager=None):
        super().__init__(parent)
        self.setWindowTitle("Test Metadata")
        self.setModal(True)
        self.resize(400, 300)
        self.db_manager = db_manager
        self.laser_data = []  # Store LaserSN and PN pairs
        
        layout = QVBoxLayout()
        
        form_layout = QFormLayout()
        
        # Station Name
        self.station_combo = QComboBox()
        self.station_combo.addItems(["VBG Station 1", "VBG Station 2", "VBG Station 3"])
        form_layout.addRow("Station:", self.station_combo)
        
        # Operator Name
        self.operator_combo = QComboBox()
        self.operator_combo.addItems(["Elizabeth", "Ben"])
        self.operator_combo.setEditable(True)  # Allow custom operator names
        form_layout.addRow("Operator:", self.operator_combo)
        
        # Laser SN - Changed to dropdown
        self.laser_sn_combo = QComboBox()
        self.laser_sn_combo.setEditable(True)  # Allow manual entry if needed
        form_layout.addRow("Laser SN:", self.laser_sn_combo)
        
        # PN - Auto-filled when LaserSN is selected
        self.pn_edit = QLineEdit()
        self.pn_edit.setReadOnly(False)  # Allow manual editing if needed
        form_layout.addRow("PN:", self.pn_edit)
        
        # VBG SN (Lot#)
        self.vbg_sn_edit = QLineEdit()
        form_layout.addRow("VBG SN (Lot#):", self.vbg_sn_edit)
        
        # VBG Efficiency
        self.vbg_efficiency_spin = QDoubleSpinBox()
        self.vbg_efficiency_spin.setRange(0.0, 100.0)
        self.vbg_efficiency_spin.setDecimals(2)
        self.vbg_efficiency_spin.setSuffix(" %")
        form_layout.addRow("VBG Efficiency:", self.vbg_efficiency_spin)
        
        layout.addLayout(form_layout)
        
        # Buttons
        button_layout = QHBoxLayout()
        self.ok_button = QPushButton("OK")
        self.cancel_button = QPushButton("Cancel")
        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(self.ok_button)
        button_layout.addWidget(self.cancel_button)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
        
        # Connect signal AFTER all UI elements are created
        self.laser_sn_combo.currentIndexChanged.connect(self.on_laser_sn_selected)
        
        # Load LaserSN from database AFTER all UI elements are created
        self.load_laser_serial_numbers()
    
    def load_laser_serial_numbers(self):
        """Load Laser Serial Numbers from database"""
        import logging
        logger = logging.getLogger(__name__)
        
        if not self.db_manager:
            logger.warning("MetadataDialog: No database manager provided")
            self.laser_sn_combo.addItem("")
            return
        
        if not self.db_manager.is_connected():
            logger.warning("MetadataDialog: Database not connected, attempting to connect...")
            # Try to connect if not connected
            if not self.db_manager.connect():
                logger.error("MetadataDialog: Failed to connect to database")
                self.laser_sn_combo.addItem("")
                return
        
        try:
            logger.info("MetadataDialog: Loading Laser Serial Numbers from database...")
            self.laser_data = self.db_manager.get_laser_serial_numbers()
            logger.info(f"MetadataDialog: Retrieved {len(self.laser_data)} LaserSN records")
            
            self.laser_sn_combo.clear()
            self.laser_sn_combo.addItem("")  # Empty option
            
            count = 0
            for item in self.laser_data:
                laser_sn = item.get('laser_sn', '')
                if laser_sn:  # Only add non-empty serial numbers
                    # Convert to string in case it's an integer from database
                    laser_sn_str = str(laser_sn).strip()
                    if laser_sn_str:  # Only add if not empty after conversion
                        self.laser_sn_combo.addItem(laser_sn_str, item)  # Store full item as data
                        count += 1
            
            logger.info(f"MetadataDialog: Added {count} LaserSN items to dropdown")
            if count == 0:
                logger.warning("MetadataDialog: No LaserSN values found in database")
        except Exception as e:
            logger.error(f"MetadataDialog: Error loading Laser Serial Numbers: {e}", exc_info=True)
            # If query fails, just add empty item
            self.laser_sn_combo.addItem("")
    
    def on_laser_sn_selected(self, index: int):
        """Handle Laser SN selection - auto-fill PN"""
        if index < 0:
            return
        
        # Get the data associated with the selected item
        item_data = self.laser_sn_combo.itemData(index)
        
        if item_data:
            # Auto-fill PN from database
            partnumber = item_data.get('partnumber', '')
            if partnumber:
                self.pn_edit.setText(partnumber)
        else:
            # Manual entry or empty selection - clear PN
            if not self.laser_sn_combo.currentText():
                self.pn_edit.clear()
    
    def get_metadata(self) -> dict:
        """Get metadata from dialog"""
        return {
            'station_name': self.station_combo.currentText(),
            'operator_name': self.operator_combo.currentText(),
            'laser_sn': self.laser_sn_combo.currentText(),
            'pn': self.pn_edit.text(),
            'vbg_sn': self.vbg_sn_edit.text(),
            'vbg_efficiency': self.vbg_efficiency_spin.value()
        }
    
    def accept(self):
        """Validate and accept"""
        # Basic validation
        if not self.operator_combo.currentText().strip():
            self.operator_combo.setFocus()
            return
        
        super().accept()


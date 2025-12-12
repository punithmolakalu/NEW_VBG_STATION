# Automated Laser Characterization Test Stand - Implementation Plan

## Project Overview
Create a Python GUI application for characterizing FWHM vs Temperature of laser diodes, controlling Arroyo TEC/Laser driver and Ando OSA, with database logging and pass/fail criteria.

---

## Phase 1: Project Structure & Setup

### 1.1 Directory Structure
```
Arroyo/
├── main.py                 # Entry point
├── requirements.txt        # Python dependencies
├── config/
│   └── database_config.py  # SQL Server connection config
├── models/
│   ├── __init__.py
│   ├── recipe.py          # Recipe model/parser
│   ├── database.py        # Database operations
│   └── measurement.py     # Measurement data models
├── controllers/
│   ├── __init__.py
│   ├── arroyo_controller.py    # Wrapper for Arroyo driver
│   ├── ando_controller.py      # Wrapper for Ando driver
│   └── test_execution.py      # Test execution logic
├── views/
│   ├── __init__.py
│   ├── main_window.py         # Main GUI window
│   ├── test_execution_tab.py   # Test Execution tab
│   ├── recipe_creator_tab.py  # Recipe Creator tab
│   └── metadata_dialog.py     # Metadata input dialog
├── utils/
│   ├── __init__.py
│   ├── simulation.py          # Simulation mode helpers
│   └── plotting.py            # Plotting utilities
├── recipes/                   # Recipe files directory
└── logs/                      # Application logs
```

### 1.2 Dependencies (requirements.txt)
```
PyQt5>=5.15.0
pyvisa>=1.11.0
pyserial>=3.5
numpy>=1.21.0
pandas>=1.3.0
matplotlib>=3.4.0
configparser>=5.0.0
pyodbc>=4.0.0  # For SQL Server connection
```

---

## Phase 2: Core Models & Database

### 2.1 Recipe Model (`models/recipe.py`)
**Purpose**: Parse and manage .ini recipe files

**Key Functions**:
- `load_recipe(filepath)` - Load recipe from .ini file
- `save_recipe(filepath, recipe_data)` - Save recipe to .ini file
- `validate_recipe(recipe_data)` - Validate recipe parameters

**Recipe Structure** (.ini format):
```ini
[Settings]
recipe_name = Test_Profile_1
laser_current = 0.5
temp_start = 25.0
temp_end = 45.0
temp_increment = 0.1
delay_at_setpoint = 5.0
sweep_direction = COLD_TO_HOT  # or HOT_TO_COLD

[PassFail]
max_fwhm = 0.5
min_smsr = 30.0
max_smsr = 50.0
```

### 2.2 Database Model (`models/database.py`)
**Purpose**: Handle SQL Server database operations

**Key Functions**:
- `connect_to_database()` - Establish SQL Server connection
- `create_test_record(metadata)` - Create new test record
- `log_measurement(test_id, temp, fwhm, smsr, peak_wl)` - Log measurement data
- `update_test_status(test_id, status, pass_fail)` - Update test completion status

**Database Schema** (to be created):
- `Tests` table: TestID, OperatorName, LaserSN, PN, VBGSN, VBGEfficiency, StartTime, EndTime, Status, PassFail
- `Measurements` table: MeasurementID, TestID, Temperature, FWHM, SMSR, PeakWavelength, Timestamp

### 2.3 Measurement Model (`models/measurement.py`)
**Purpose**: Data structures for measurements

**Classes**:
- `MeasurementPoint` - Single measurement data point
- `TestRun` - Complete test run data
- `PassFailCriteria` - Pass/fail evaluation logic

---

## Phase 3: Instrument Controllers

### 3.1 Arroyo Controller (`controllers/arroyo_controller.py`)
**Purpose**: Wrapper around existing Arroyo driver with simulation mode support

**Key Methods**:
- `connect(port=None)` - Connect to Arroyo device
- `set_tec_temperature(temp)` - Set TEC setpoint
- `set_laser_current(current)` - Set laser current
- `read_temperature()` - Read actual TEC temperature
- `read_laser_current()` - Read actual laser current
- `read_laser_power()` - Read laser power (if available)
- `disconnect()` - Close connection

**Simulation Mode**:
- Mock responses for all read operations
- Simulate temperature stabilization delays
- Generate realistic measurement data

### 3.2 Ando Controller (`controllers/ando_controller.py`)
**Purpose**: Wrapper around existing Ando driver with simulation mode support

**Key Methods**:
- `connect(gpib_address)` - Connect to Ando OSA via GPIB
- `configure_sweep(center_wl, span, resolution)` - Configure sweep parameters
- `set_repeat_mode(enabled)` - Enable/disable repeat mode
- `read_fwhm()` - Read FWHM from instrument
- `read_smsr()` - Read SMSR (Side Mode Suppression Ratio)
- `read_peak_wavelength()` - Read peak wavelength
- `trigger_sweep()` - Trigger single sweep
- `disconnect()` - Close connection

**Simulation Mode**:
- Generate simulated spectral data
- Calculate FWHM from simulated spectrum
- Mock GPIB communication

---

## Phase 4: Test Execution Logic

### 4.1 Test Execution Controller (`controllers/test_execution.py`)
**Purpose**: Core algorithm for executing temperature sweeps

**Key Methods**:
- `execute_test(recipe, metadata, arroyo_ctrl, ando_ctrl, progress_callback)` - Main test execution
- `calculate_temperature_points(start, end, increment, direction)` - Generate temperature sequence
- `wait_for_stabilization(delay)` - Wait for temperature stabilization
- `take_measurement(ando_ctrl)` - Take single measurement
- `evaluate_pass_fail(measurements, criteria)` - Evaluate pass/fail criteria

**Core Algorithm Flow**:
1. Load recipe
2. Set laser current from recipe
3. Calculate temperature points based on direction (cold-to-hot or hot-to-cold)
4. For each temperature point:
   a. Set TEC setpoint
   b. Wait for stabilization delay
   c. Configure Ando OSA (if automated)
   d. Trigger sweep (if automated) or wait for manual measurement
   e. Read FWHM, SMSR, Peak WL from Ando
   f. Log measurement to database
   g. Update real-time plot
   h. Check for abort signal
5. Calculate pass/fail based on criteria
6. Update database with final status
7. Return results

---

## Phase 5: GUI Implementation

### 5.1 Main Window (`views/main_window.py`)
**Purpose**: Main application window with tabbed interface

**Components**:
- Menu bar (File, Settings, Help)
- Tab widget with two tabs:
  - Test Execution Tab
  - Recipe Creator Tab
- Status bar (connection status, simulation mode indicator)

### 5.2 Test Execution Tab (`views/test_execution_tab.py`)
**Purpose**: Main interface for test execution

**Layout Sections**:

**1. Manual Control Section** (Always Visible):
- TEC Setpoint:
  - Input field (QDoubleSpinBox)
  - "+" button (increment by 0.1°C)
  - "-" button (decrement by 0.1°C)
- Laser Current:
  - Input field (QDoubleSpinBox)
  - "+" button (increment by 0.01A or 0.1A)
  - "-" button (decrement by 0.01A or 0.1A)
- Instrument Status Display:
  - Actual TEC Temperature (QLabel, auto-update)
  - Actual Laser Current (QLabel, auto-update)
  - Laser Power (QLabel, auto-update)
- Ando Control Toggle:
  - Checkbox: "Enable Automated Ando Control"

**2. Metadata Input Section**:
- "Start Test" button (opens metadata dialog)

**3. Recipe Selection Section**:
- Dropdown/ComboBox: Select recipe file
- "Browse" button: File browser for recipes
- Display selected recipe parameters

**4. Test Execution Section**:
- "RUN" button: Start test execution
- "STOP" button: Abort test (enabled during execution)
- Progress Bar: Show test progress
- Status Log: QTextEdit showing real-time status messages

**5. Plotting Area**:
- Matplotlib widget: Real-time FWHM vs Temperature plot
- Update plot as measurements are taken

### 5.3 Recipe Creator Tab (`views/recipe_creator_tab.py`)
**Purpose**: Create and save new test recipes

**Input Fields**:
- Recipe Name (QLineEdit)
- Set Current (Amps) (QDoubleSpinBox)
- Temperature Start (°C) (QDoubleSpinBox)
- Temperature End (°C) (QDoubleSpinBox)
- Temperature Increment (°C) (QDoubleSpinBox)
- Delay at Setpoint (seconds) (QDoubleSpinBox)
- Sweep Direction (QComboBox: Cold-to-Hot / Hot-to-Cold)
- Max Allowed FWHM (nm) (QDoubleSpinBox)
- Min SMSR (dB) (QDoubleSpinBox, optional)
- Max SMSR (dB) (QDoubleSpinBox, optional)

**Actions**:
- "SAVE" button: Save recipe to recipes/ directory
- Validation: Check all required fields before saving

### 5.4 Metadata Dialog (`views/metadata_dialog.py`)
**Purpose**: Modal dialog to collect test metadata before execution

**Input Fields**:
- Operator Name (QLineEdit)
- Laser SN (QLineEdit)
- PN (QLineEdit)
- VBG SN (Lot#) (QLineEdit)
- VBG Efficiency (QDoubleSpinBox)

**Actions**:
- "OK" button: Validate and accept
- "Cancel" button: Cancel test start

---

## Phase 6: Utilities & Simulation

### 6.1 Simulation Mode (`utils/simulation.py`)
**Purpose**: Simulate instrument behavior for testing without hardware

**Key Functions**:
- `simulate_arroyo()` - Create simulated Arroyo controller
- `simulate_ando()` - Create simulated Ando controller
- `generate_simulated_fwhm(temp)` - Generate realistic FWHM vs temp data
- `simulate_temperature_stabilization()` - Simulate temperature settling

**Simulation Features**:
- Realistic temperature response curves
- Simulated measurement noise
- Configurable delays
- Simulated instrument errors (optional)

### 6.2 Plotting Utilities (`utils/plotting.py`)
**Purpose**: Real-time plotting functionality

**Key Functions**:
- `create_fwhm_plot()` - Initialize plot widget
- `update_plot(temperature, fwhm)` - Update plot with new data point
- `add_pass_fail_lines(criteria)` - Add pass/fail threshold lines
- `save_plot(filepath)` - Save plot to file

---

## Phase 7: Integration & Testing

### 7.1 Integration Steps
1. **Connect all components**:
   - Wire GUI to controllers
   - Connect controllers to instrument drivers
   - Integrate database operations
   - Connect plotting to measurement updates

2. **Threading**:
   - Run test execution in separate thread (QThread)
   - Use signals/slots for GUI updates
   - Ensure thread-safe database operations

3. **Error Handling**:
   - Instrument connection errors
   - Communication timeouts
   - Database connection failures
   - Invalid recipe files
   - Measurement failures

### 7.2 Testing Strategy
1. **Unit Tests**:
   - Recipe loading/saving
   - Database operations
   - Measurement calculations
   - Pass/fail evaluation

2. **Integration Tests**:
   - Full test execution in simulation mode
   - GUI interactions
   - Database logging

3. **Hardware Tests**:
   - Connect to real instruments
   - Verify communication
   - Test measurement accuracy
   - Validate database logging

---

## Phase 8: Additional Features & Polish

### 8.1 Enhanced Features
- **Data Export**: Export measurements to CSV/Excel
- **Test History**: View previous test results
- **Recipe Validation**: Visual validation of recipe parameters
- **Instrument Status Monitoring**: Real-time connection status
- **Error Recovery**: Automatic retry on communication errors
- **Logging**: Comprehensive application logging

### 8.2 User Experience Improvements
- **Keyboard Shortcuts**: Common actions
- **Tooltips**: Helpful hints on UI elements
- **Progress Indicators**: Clear feedback during long operations
- **Confirmation Dialogs**: Prevent accidental actions
- **Settings Persistence**: Remember user preferences

---

## Implementation Order

### Week 1: Foundation
- [ ] Set up project structure
- [ ] Create requirements.txt
- [ ] Implement Recipe model
- [ ] Implement Database model
- [ ] Set up SQL Server connection

### Week 2: Instrument Controllers
- [ ] Implement Arroyo controller wrapper
- [ ] Implement Ando controller wrapper
- [ ] Add simulation mode support
- [ ] Test instrument communication

### Week 3: Test Execution Logic
- [ ] Implement test execution controller
- [ ] Implement temperature sweep algorithm
- [ ] Implement measurement collection
- [ ] Implement pass/fail evaluation

### Week 4: GUI - Basic Layout
- [ ] Create main window
- [ ] Implement Test Execution tab layout
- [ ] Implement Recipe Creator tab layout
- [ ] Create metadata dialog

### Week 5: GUI - Functionality
- [ ] Wire up manual controls
- [ ] Implement recipe selection
- [ ] Connect test execution to GUI
- [ ] Implement real-time plotting

### Week 6: Integration & Testing
- [ ] Integrate all components
- [ ] Test in simulation mode
- [ ] Fix bugs and issues
- [ ] Test with real instruments

### Week 7: Polish & Documentation
- [ ] Add error handling
- [ ] Improve user experience
- [ ] Write user documentation
- [ ] Create installation guide

---

## Technical Considerations

### Threading Model
- Use QThread for test execution to prevent GUI freezing
- Use Qt signals/slots for thread-safe GUI updates
- Ensure database operations are thread-safe

### Database Connection
- Use connection pooling for SQL Server
- Implement retry logic for connection failures
- Use parameterized queries to prevent SQL injection

### Instrument Communication
- Implement timeout handling
- Add retry logic for failed commands
- Log all instrument communications for debugging

### Error Handling
- Graceful degradation when instruments unavailable
- Clear error messages to user
- Comprehensive logging for troubleshooting

### Configuration Management
- Store application settings in config file
- Allow user to configure instrument addresses
- Store database connection settings securely

---

## Risk Mitigation

### Risks Identified:
1. **Instrument Communication Issues**
   - Mitigation: Robust error handling, simulation mode for testing

2. **Database Connection Problems**
   - Mitigation: Connection retry logic, fallback to file logging

3. **Threading Complexity**
   - Mitigation: Use Qt's threading model, thorough testing

4. **Recipe File Format Changes**
   - Mitigation: Versioning, backward compatibility

5. **GPIB Communication Reliability**
   - Mitigation: Proper initialization, error recovery

---

## Success Criteria

1. ✅ Successfully execute temperature sweeps
2. ✅ Collect FWHM measurements at each temperature point
3. ✅ Log all data to SQL Server database
4. ✅ Apply pass/fail criteria correctly
5. ✅ Provide intuitive GUI for operators
6. ✅ Support both automated and manual Ando control
7. ✅ Work in simulation mode for testing
8. ✅ Handle errors gracefully

---

## Notes

- **Instrument Drivers**: Already provided in separate folders
- **Recipe Format**: Will be provided (LabVIEW screenshot reference)
- **Simulation Mode**: Critical for development and testing
- **Database**: SQL Server on-premise, trusted connection
- **GPIB**: Ando uses GPIB, needs proper initialization
- **Arroyo**: Uses serial communication (USB/RS-232)

---

## Next Steps

1. Review and approve this plan
2. Set up development environment
3. Begin Phase 1 implementation
4. Regular progress reviews
5. Iterative testing and refinement


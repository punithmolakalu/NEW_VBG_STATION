# VBG Stability Test System - Architecture Documentation

## Table of Contents
1. [System Overview](#system-overview)
2. [Application Architecture](#application-architecture)
3. [Main Components](#main-components)
4. [Instrument Controllers](#instrument-controllers)
5. [Recipe System](#recipe-system)
6. [Database System](#database-system)
7. [Test Execution Flow](#test-execution-flow)
8. [Background Threads](#background-threads)
9. [UI Components](#ui-components)
10. [Settings Management](#settings-management)
11. [Key Algorithms](#key-algorithms)
12. [File Structure](#file-structure)

---

## System Overview

### Purpose
Automated Laser Characterization Test Stand for VBG (Volume Bragg Grating) stability testing. The system performs bidirectional temperature sweeps while measuring optical parameters (FWHM, SMSR, Peak Wavelength) using:
- **Arroyo TEC/Laser Controller**: Controls temperature and laser current
- **Ando AQ6317B OSA**: Optical Spectrum Analyzer for measurements

### Key Features
- Bidirectional temperature sweeps (cold→hot, hot→cold)
- Real-time plotting of FWHM, SMSR, and Peak Wavelength
- Recipe-based test configuration (INI files)
- SQL Server database integration for test data storage
- Pass/fail evaluation with FWHM recovery check
- Auto-center wavelength feature
- Simulation mode for testing without hardware

---

## Application Architecture

### High-Level Flow
```
main.py
  └─> MainWindow (views/main_window.py)
       ├─> Test Execution Tab
       ├─> Recipe Creator Tab
       ├─> Settings Tab
       └─> Ando Control Tab
```

### Entry Point
**File**: `main.py`
- Sets up logging
- Creates QApplication
- Applies dark theme
- Creates and shows MainWindow

### Main Window
**File**: `views/main_window.py`
- Manages tab widget with 4 tabs
- Status bar showing instrument connection status
- Coordinates communication between tabs
- Handles window close events (aborts running tests)

---

## Main Components

### 1. Views (UI Components)
Located in `views/` directory:

#### Test Execution Tab (`test_execution_tab.py`)
**Purpose**: Main interface for running stability tests

**Key Features**:
- Recipe loading and display
- Manual temperature/current controls
- TEC/Laser status indicators (circular, blue when ON, grey when OFF)
- Real-time plot widget
- "Start NEW VBG" button (tracks VBG start timestamp)
- "RUN" button (starts stability test, tracks test start timestamp)
- Progress bar and status messages
- Metadata collection dialog

**Key Methods**:
- `load_recipe()`: Loads recipe from INI file
- `run_test()`: Starts test execution thread
- `on_test_completed()`: Handles test completion, saves to database
- `update_indicators()`: Updates TEC/Laser status indicators

**Threading**:
- Uses `TestExecutionThread` (QThread) to run tests without freezing UI
- Uses `StatusUpdateWorker` (QThread) for continuous status updates

#### Recipe Creator Tab (`recipe_creator_tab.py`)
**Purpose**: Create and edit test recipes

**Key Features**:
- Form fields for all recipe parameters
- Load existing recipe for modification
- Save recipe as INI file
- Validation of parameter ranges
- FWHM recovery parameters (threshold, steps)

**Recipe Parameters**:
- Temperature: min, max, init, increment
- Current: in Amps (converted to mA for storage)
- Ando settings: center WL (500-1400nm), span (1-10nm), resolution (0.001-2.0nm), sensitivity
- Pass/fail limits: FWHM, SMSR, Delta WL per deg C
- FWHM recovery: threshold (default 0.3nm), steps (default 2)

#### Settings Tab (`settings_tab.py`)
**Purpose**: Configure application settings

**Key Features**:
- Arroyo connection settings (port, simulation mode)
- Ando connection settings (GPIB address, simulation mode)
- Database connection settings
- Test settings (auto-center wavelength toggle)
- "Reconnect Instruments" button

**Settings File**: `config.json` (managed by `SettingsManager`)

#### Ando Control Tab (`ando_control_tab.py`)
**Purpose**: Manual control of Ando OSA settings

**Key Features**:
- Center wavelength control (500-1400nm)
- Span control (1-10nm)
- Resolution control (0.001-2.0nm)
- Sensitivity dropdown (NORMAL, MID, HIGH)
- Sweep mode control (Single, Repeat, Stop)
- "Read Current Values" button
- "Apply Recipe Settings" button

**Live Updates**: Changes to settings immediately send commands to instrument

#### Metadata Dialog (`metadata_dialog.py`)
**Purpose**: Collect test metadata before starting test

**Fields**:
- Station Name (dropdown: VBG Station 1, VBG Station 2)
- Operator Name (dropdown: Elizabeth, Ben, or custom)
- Laser Serial Number
- Part Number
- VBG Serial Number
- VBG Efficiency

**Timestamps Tracked**:
- `vbg_start_time`: When "Start NEW VBG" is clicked
- Test start/end times tracked in database

---

### 2. Controllers
Located in `controllers/` directory:

#### Arroyo Controller (`arroyo_controller.py`)
**Purpose**: Wrapper for Arroyo TEC/Laser driver

**Connection**: Serial port (COM port) via `serial_interface.py`

**Key Methods**:
- `connect()`: Connect to serial port
- `set_tec_temperature(temp)`: Set TEC temperature setpoint
- `read_temperature()`: Read actual temperature
- `set_laser_current(current_amps)`: Set laser current (in Amps, converted internally)
- `read_laser_current()`: Read laser current
- `set_output(enabled)`: Enable/disable TEC output
- `laser_set_output(enabled)`: Enable/disable laser output
- `read_output()`: Read TEC output status
- `laser_read_output()`: Read laser output status

**Simulation Mode**: Simulates instrument responses when hardware unavailable

#### Ando Controller (`ando_controller.py`)
**Purpose**: Simplified Ando OSA controller using GPIB commands directly

**Connection**: GPIB via PyVISA (e.g., `GPIB0::10::INSTR`)

**Key Methods**:
- `connect()`: Connect to GPIB address
- `configure_sweep(center_wl, span, resolution)`: Configure sweep parameters
- `set_sensitivity(mode)`: Set sensitivity (NORMAL, MID, HIGH)
- `trigger_sweep()`: Trigger single sweep
- `set_repeat_mode(enabled)`: Set repeat/single sweep mode
- `stop_sweep()`: Stop sweep
- `wait_for_sweep_complete(timeout)`: Wait for sweep to finish
- `read_all_analysis_results()`: **Single call** to read FWHM, SMSR, Peak WL from `ANA_QUERY`
- `read_fwhm()`, `read_smsr()`, `read_peak_wavelength()`: Individual reads (use `read_all_analysis_results()` instead)

**GPIB Commands**: Uses `ando/utils/gpib_commands.py` for command registry

**Important**:
- GPIB timeout: 5000ms (5 seconds) for `ANA_QUERY` analysis completion
- Retry logic: 3 retries with 200ms delay for `ANA_QUERY` (handles I/O errors)
- Single `ANA_QUERY` call returns all three values (FWHM, SMSR, Peak WL)

#### Test Execution Controller (`test_execution.py`)
**Purpose**: Core algorithm for executing stability tests

**Key Method**: `execute_test()`

**Execution Flow** (detailed in [Test Execution Flow](#test-execution-flow)):
1. Initial setup (Ando config, temperature, TEC enable, current, laser enable)
2. Auto-center wavelength (if enabled)
3. Calculate temperature points
4. Execute bidirectional sweep
5. Evaluate pass/fail
6. Cleanup (laser off, sweep stop)

**Key Helper Methods**:
- `_calculate_temp_points(start, end, increment)`: Generate temperature array
- `_execute_measurement_point()`: Execute single measurement
- `_take_measurement()`: Take measurement at temperature
- `_wait_for_delay()`: Wait with progress updates
- `_evaluate_fwhm_recovery()`: Check FWHM recovery logic
- `_evaluate_pass_fail()`: Evaluate all pass/fail criteria

**Timing Logs**: Extensive `[TIMING]` logs for performance analysis

---

### 3. Models
Located in `models/` directory:

#### Recipe (`recipe.py`)
**Purpose**: Data structure for test recipes (INI file format)

**File Format**: INI file in `recipes/` directory

**Sections**:
- `[Control]`: Temperature, current, delay parameters
- `[Ando]`: OSA settings (center WL, span, resolution, sensitivity)
- `[Limits]`: Pass/fail criteria and FWHM recovery parameters

**Key Methods**:
- `load_recipe(filepath)`: Load from INI file
- `save_recipe(recipe, filepath)`: Save to INI file
- `get_current_amps()`: Convert mA to Amps
- `get_delay_seconds()`: Convert ms to seconds

**Default Values**:
- Center WL: 785nm (range: 500-1400nm)
- Span: 2nm (range: 1-10nm)
- Resolution: 0.001nm (range: 0.001-2.0nm)
- Sensitivity: "MID"
- FWHM recovery threshold: 0.3nm
- FWHM recovery steps: 2

#### Measurement (`measurement.py`)
**Purpose**: Data models for measurements and test runs

**Classes**:
- `MeasurementPoint`: Single measurement (temperature, FWHM, SMSR, Peak WL, timestamp)
- `PassFailCriteria`: Pass/fail evaluation criteria
- `TestRun`: Complete test run with all measurements

**Pass/Fail Evaluation**:
- FWHM limits (lower/upper)
- SMSR limits (lower/upper)
- Delta WL per deg C (slope of wavelength vs temperature)
- FWHM recovery check (see [Key Algorithms](#key-algorithms))

#### Database (`database.py`)
**Purpose**: SQL Server database operations

**Connection**: Windows Authentication to SQL Server (`451-srv-ipssql1\ipssqlsrv`, database `IPSMES`)

**Tables**:
- `Tests`: Test records (metadata, timestamps, status, pass/fail)
- `Measurements`: Individual measurement points (linked to Tests via `test_id`)

**Key Methods**:
- `connect()`: Connect to database
- `create_test_record()`: Create new test record, returns `test_id`
- `log_measurement()`: Log measurement point
- `update_test_status()`: Update test status and pass/fail result

**Schema Columns** (Tests table):
- `TestID` (PK, auto-increment)
- `OperatorName`, `LaserSN`, `PN`, `VBGSN`, `VBGEfficiency`
- `StationName` (VBG Station 1/2)
- `VBGStartTime`, `StabilityTestStartTime`, `TestFinishTime`
- `Status` (RUNNING, COMPLETED, ABORTED, ERROR)
- `PassFail` (bit)
- `CreatedDate`, `ModifiedDate`

#### Settings (`settings.py`)
**Purpose**: Application settings management

**Settings File**: `config.json` (JSON format)

**Settings**:
- Arroyo: port, simulation mode, max current limit
- Ando: GPIB address, simulation mode
- Database: enabled flag, server, database name
- Test: auto-center wavelength toggle

**Key Methods**:
- `load()`: Load from JSON file
- `save()`: Save to JSON file
- `update_settings()`: Update specific settings

---

### 4. Utils
Located in `utils/` directory:

#### Plotting (`plotting.py`)
**Purpose**: Real-time plotting widget for test results

**Features**:
- Multi-axis plotting:
  - Left axis (cyan): FWHM (nm)
  - Right axis (yellow): SMSR (dB)
  - Right axis offset (pink): Peak Wavelength (nm)
- Matplotlib Navigation Toolbar (zoom, pan, home, back/forward)
- Show/hide checkboxes for each plot
- Dark theme styling

**Key Methods**:
- `update_plot()`: Add new measurement point and redraw
- `clear_plot()`: Clear all data
- `_redraw_plot_with_visibility()`: Redraw plot based on visibility settings

#### Status Update Worker (`views/status_update_worker.py`)
**Purpose**: Background thread for continuous instrument status updates

**Thread**: `QThread` subclass

**Updates** (every 2 seconds):
- Temperature
- Laser current
- Laser power
- TEC output status
- Laser output status

**Error Handling**: Wrapped in try-except to handle serial port conflicts gracefully (when test execution is using the port)

**Signals**:
- `temperature_updated(float)`
- `current_updated(float)`
- `power_updated(float)`
- `tec_output_updated(int)`
- `laser_output_updated(int)`

---

## Instrument Controllers

### Arroyo Controller Details

**Communication**: Serial port (RS-232) via `serial_interface.py`

**Commands**:
- Temperature control: `TEC:TEMP:SET {temp}`
- Current control: `LASER:CURR:SET {current_amps}`
- Output control: `OUTPUT:STATE {0|1}`
- Status queries: `TEC:TEMP?`, `LASER:CURR?`, `OUTPUT:STATE?`

**Current Units**:
- Input: Amps (e.g., 0.25A)
- Internal storage: mA (e.g., 250mA)
- Conversion: `current_ma = current_amps * 1000`

**Simulation**:
- Simulates temperature ramp
- Simulates current/power responses
- Configurable limits (max temp, max current)

### Ando Controller Details

**Communication**: GPIB via PyVISA

**GPIB Commands** (from `ando/utils/gpib_commands.py`):
- `CTRWL {wavelength}`: Set center wavelength (space required)
- `SPAN{span}`: Set span (no space)
- `RESLN{resolution}`: Set resolution (no space)
- `SNHD`, `SMID`, `SHGH`: Set sensitivity (NORMAL, MID, HIGH)
- `SGL`: Single sweep
- `RPT`: Repeat sweep
- `STP`: Stop sweep
- `ANA_QUERY?`: Query analysis results (returns FWHM, SMSR, Peak WL)

**Command Format**:
- Ando uses specific format (some commands have spaces, some don't)
- See `ando/ALL_COMMANDS.md` for full command reference

**Analysis Results Parsing**:
- `ANA_QUERY?` returns comma-separated values
- Format: `DFB-LD,SPECWIDTH,SMSR,PEAKWL,{values}`
- Parsed by `read_all_analysis_results()` to extract:
  - FWHM (SPECWIDTH)
  - SMSR
  - Peak WL (PEAKWL)

**Timeout and Retry**:
- GPIB timeout: 5000ms (5 seconds) for analysis completion
- `ANA_QUERY` retry: 3 attempts with 200ms delay between retries
- Handles `VI_ERROR_IO` errors gracefully

---

## Recipe System

### Recipe File Format (INI)

```ini
[Control]
MinTemp = 25.0
MaxTemp = 45.0
TempIncrement = 0.2
WaitTimeMs = 3000.0
SetCurrentMa = 250.0
UseCurrentAtRatedPower = False
InitTemp = 25.0

[Ando]
CenterWavelength = 785.0
Span = 2.0
Resolution = 0.001
Sensitivity = MID
ContinuousScan = False

[Limits]
FWHMLowerLimit = 0.0
FWHMUpperLimit = 0.3
FWHMEnable = True
SMSRLowerLimit = 30.0
SMSRUpperLimit = 50.0
SMSREnable = True
DeltaWLPerDegCLowerLimit = 0.0
DeltaWLPerDegCUpperLimit = 0.1
DeltaWLPerDegCEnable = False
FWHMRecoveryThreshold = 0.3
FWHMRecoverySteps = 2
```

### Recipe Loading Flow
1. User clicks "Load Recipe" in Test Execution tab
2. File dialog opens (`recipes/` directory)
3. `Recipe.load_recipe()` parses INI file
4. Recipe object created with all parameters
5. UI fields populated with recipe values
6. Recipe displayed in Test Execution tab

### Recipe Saving Flow
1. User creates/edits recipe in Recipe Creator tab
2. User clicks "Save Recipe" or "Save As..."
3. File dialog opens (`recipes/` directory)
4. `Recipe.save_recipe()` converts Recipe object to INI format
5. INI file saved to disk

---

## Database System

### Connection
- **Server**: `451-srv-ipssql1\ipssqlsrv`
- **Database**: `IPSMES`
- **Authentication**: Windows Authentication (Trusted Connection)
- **Driver**: ODBC Driver 17 for SQL Server

### Tables

#### Tests Table
```sql
CREATE TABLE Tests (
    TestID INT PRIMARY KEY IDENTITY(1,1),
    OperatorName NVARCHAR(100),
    LaserSN NVARCHAR(100),
    PN NVARCHAR(100),
    VBGSN NVARCHAR(100),
    VBGEfficiency FLOAT,
    StationName NVARCHAR(50),
    VBGStartTime DATETIME,
    StabilityTestStartTime DATETIME,
    TestFinishTime DATETIME,
    Status NVARCHAR(50),
    PassFail BIT,
    CreatedDate DATETIME DEFAULT GETDATE(),
    ModifiedDate DATETIME DEFAULT GETDATE()
)
```

#### Measurements Table
```sql
CREATE TABLE Measurements (
    MeasurementID INT PRIMARY KEY IDENTITY(1,1),
    TestID INT FOREIGN KEY REFERENCES Tests(TestID),
    Temperature FLOAT,
    FWHM FLOAT,
    SMSR FLOAT,
    PeakWavelength FLOAT,
    Timestamp DATETIME DEFAULT GETDATE()
)
```

### Database Operations Flow

**Test Start**:
1. User clicks "Start NEW VBG" → `vbg_start_time` recorded
2. User clicks "RUN" → Metadata dialog shown
3. `create_test_record()` called → Test record created, `test_id` returned
4. `StabilityTestStartTime` set to current time

**During Test**:
- Measurements logged via `log_measurement()` as they're taken
- Each measurement linked to `test_id`

**Test End**:
1. `update_test_status()` called with final status and pass/fail result
2. `TestFinishTime` set to current time

---

## Test Execution Flow

### Complete Flow Diagram

```
[User clicks "RUN"]
    │
    ├─> Load Recipe (if not loaded)
    ├─> Show Metadata Dialog
    ├─> Create Test Record in Database
    │
    └─> Start TestExecutionThread
            │
            └─> TestExecutionController.execute_test()
                    │
                    ├─> [INITIAL SETUP]
                    │   ├─> Configure Ando OSA (center WL, span, resolution, sensitivity)
                    │   ├─> Set initial temperature
                    │   ├─> Enable TEC
                    │   ├─> Set laser current (convert A to mA)
                    │   ├─> Enable laser
                    │   └─> Wait 0.5s for laser stabilization
                    │
                    ├─> [AUTO-CENTER WAVELENGTH] (if enabled)
                    │   ├─> Set span to 10nm
                    │   ├─> Trigger single sweep
                    │   ├─> Wait for sweep complete
                    │   ├─> Read peak wavelength from ANA_QUERY
                    │   ├─> Update center_wl to peak wavelength
                    │   └─> Configure Ando back to recipe span (1nm)
                    │
                    ├─> [CALCULATE TEMPERATURE POINTS]
                    │   ├─> Cold→Hot: init_temp to max_temp (with increment)
                    │   └─> Hot→Cold: max_temp to init_temp (with increment)
                    │
                    ├─> [BIDIRECTIONAL SWEEP]
                    │   ├─> COLD→HOT SWEEP
                    │   │   └─> For each temperature point:
                    │   │       ├─> Set TEC temperature
                    │   │       ├─> Trigger sweep (if not continuous)
                    │   │       ├─> Wait for sweep complete
                    │   │       ├─> Wait for delay (from recipe)
                    │   │       ├─> Send DFB_ANALYSIS command
                    │   │       ├─> Read ANA_QUERY (FWHM, SMSR, Peak WL)
                    │   │       ├─> Create MeasurementPoint
                    │   │       ├─> Emit measurement_callback
                    │   │       └─> Evaluate FWHM recovery check
                    │   │
                    │   └─> HOT→COLD SWEEP
                    │       └─> (Same as cold→hot)
                    │
                    ├─> [EVALUATE PASS/FAIL]
                    │   ├─> Check FWHM limits
                    │   ├─> Check SMSR limits
                    │   ├─> Check Delta WL per deg C
                    │   └─> Check FWHM recovery (if exceeded threshold)
                    │
                    └─> [CLEANUP]
                        ├─> Turn off laser
                        └─> Stop Ando sweep
```

### Detailed Step: Taking a Measurement

**Method**: `_take_measurement()` in `test_execution.py`

**Steps**:
1. **Set Temperature**: `arroyo_ctrl.set_tec_temperature(temp_setpoint)`
2. **Trigger Sweep** (if not continuous scan):
   - `ando_ctrl.trigger_sweep()`
   - `ando_ctrl.wait_for_sweep_complete(timeout=2.0)`
3. **Wait for Delay** (from recipe):
   - `_wait_for_delay(delay_seconds)` with progress updates
   - Occurs AFTER TEC temp set and sweep complete, BEFORE reading ANA_QUERY
4. **Perform Analysis**:
   - `ando_ctrl._send_command("DFB_ANALYSIS")`
   - `analysis_results = ando_ctrl.read_all_analysis_results()`
   - Returns: `(fwhm, smsr, peak_wl)` tuple
5. **Create MeasurementPoint**:
   - Uses `temp_setpoint` (not read temperature) for x-axis
   - Stores FWHM, SMSR, Peak WL

**Timing**:
- Each step logged with `[TIMING]` prefix
- Total measurement time: ~0.5-1 second (excluding delay)
- Delay adds additional time (configurable in recipe)

---

## Background Threads

### Test Execution Thread
**Class**: `TestExecutionThread` (QThread subclass)
**File**: `views/test_execution_tab.py`

**Purpose**: Execute test without freezing UI

**Lifecycle**:
1. Created when user clicks "RUN"
2. `run()` method executes test
3. Emits signals for progress, measurements, completion
4. UI updates via signal/slot connections

**Signals**:
- `progress_updated(float, str)`: Progress percentage and message
- `measurement_taken(MeasurementPoint)`: New measurement available
- `test_completed(TestRun)`: Test finished
- `error_occurred(str)`: Error occurred

**Abort**:
- `abort()` method sets `abort_requested` flag
- Test execution checks flag and stops gracefully

### Status Update Worker
**Class**: `StatusUpdateWorker` (QThread subclass)
**File**: `views/status_update_worker.py`

**Purpose**: Continuously update UI with instrument status

**Lifecycle**:
1. Started when Test Execution tab initializes
2. Runs continuously (even during tests)
3. Updates every 2 seconds
4. Stops when application closes

**Error Handling**:
- Wrapped in try-except blocks
- Logs errors at DEBUG level (non-critical)
- Continues running even if serial port conflicts occur (test execution using port)

**Conflict Resolution**:
- Test execution has priority for serial port access
- Status worker gracefully handles `VI_ERROR_IO` errors
- Status updates resume when port becomes available

---

## UI Components

### Main Window Layout
```
┌─────────────────────────────────────────┐
│ Menu Bar                                │
├─────────────────────────────────────────┤
│ Tab Widget                              │
│ ┌─────────────────────────────────────┐ │
│ │ Test Execution │ Recipe │ Settings │ │
│ │                 │        │ Ando     │ │
│ └─────────────────────────────────────┘ │
├─────────────────────────────────────────┤
│ Status Bar: Instruments: Arroyo | Ando  │
└─────────────────────────────────────────┘
```

### Test Execution Tab Layout
```
┌─────────────────────────────────────────┐
│ Recipe Info                             │
│ ┌─────────────────────────────────────┐ │
│ │ Recipe: [filename] [Load Recipe]    │ │
│ │ Temp: 25-45°C, Current: 0.25A       │ │
│ └─────────────────────────────────────┘ │
├─────────────────────────────────────────┤
│ Manual Controls                         │
│ ┌──────────┐ ┌──────────┐ ┌─────────┐ │
│ │ Temp:    │ │ Current: │ │ [TEC]   │ │
│ │ [25.0]   │ │ [0.25]   │ │ [LASER] │ │
│ └──────────┘ └──────────┘ └─────────┘ │
├─────────────────────────────────────────┤
│ Plot Widget                             │
│ ┌─────────────────────────────────────┐ │
│ │ [Show FWHM] [Show SMSR] [Show Peak] │ │
│ │ [Zoom] [Pan] [Home] [Back] [Forward]│ │
│ │ ┌─────────────────────────────────┐ │ │
│ │ │                                 │ │ │
│ │ │      Plot (FWHM, SMSR, Peak)    │ │ │
│ │ │                                 │ │ │
│ │ └─────────────────────────────────┘ │ │
│ └─────────────────────────────────────┘ │
├─────────────────────────────────────────┤
│ Test Controls                           │
│ [Start NEW VBG] [RUN] [ABORT]          │
│ Progress: [████████░░] 80%              │
│ Status: Running cold→hot sweep...       │
└─────────────────────────────────────────┘
```

### Indicator Styling
**TEC/Laser Indicators**:
- Size: 60x60px
- Shape: Circular (border-radius: 30px)
- Font: 12px
- Colors:
  - ON: Blue (`#4444ff`)
  - OFF: Grey (`#555555`)
- Text: "TEC ON" / "TEC OFF", "LASER ON" / "LASER OFF"

---

## Settings Management

### Settings File: `config.json`
```json
{
  "arroyo_port": "COM3",
  "arroyo_simulation": false,
  "max_laser_current_ma": 500.0,
  "ando_gpib_address": "GPIB0::10::INSTR",
  "ando_simulation": false,
  "database_enabled": true,
  "database_server": "451-srv-ipssql1\\ipssqlsrv",
  "database_name": "IPSMES",
  "auto_center_wavelength": true
}
```

### Settings Loading Flow
1. `SettingsManager` initialized on app start
2. `load()` reads `config.json`
3. Settings applied to controllers
4. UI fields populated with settings

### Settings Saving Flow
1. User changes settings in Settings tab
2. User clicks "Save Settings"
3. `SettingsManager.save()` writes to `config.json`
4. Settings persist for next session

---

## Key Algorithms

### 1. Temperature Point Calculation
**Method**: `_calculate_temp_points(start, end, increment)`

**Algorithm**:
```python
points = []
current = start
if start < end:
    # Ascending
    while current <= end:
        points.append(current)
        current += increment
else:
    # Descending
    while current >= end:
        points.append(current)
        current -= increment
return points
```

**Example**:
- Start: 25.0°C, End: 45.0°C, Increment: 0.2°C
- Result: [25.0, 25.2, 25.4, ..., 44.8, 45.0]

### 2. FWHM Recovery Check
**Method**: `_evaluate_fwhm_recovery()` in `test_execution.py`

**Algorithm**:
1. Track FWHM history as measurements are taken
2. For each measurement:
   - If FWHM > threshold (default 0.3nm):
     - Check next N steps (default 2) for recovery
     - Recovery = FWHM < threshold
     - If no recovery in N steps → FAIL
     - If recovery occurs → continue (PASS so far)

**Example**:
- Threshold: 0.3nm
- Recovery steps: 2
- Measurement sequence: [0.25, 0.28, 0.35, 0.38, 0.40, 0.32]
- At index 2 (0.35 > 0.3): Check next 2 steps
- Index 3: 0.38 > 0.3 (no recovery)
- Index 4: 0.40 > 0.3 (no recovery)
- Result: FAIL (didn't recover in 2 steps)

### 3. Pass/Fail Evaluation
**Method**: `PassFailCriteria.evaluate()` in `measurement.py`

**Checks**:
1. **FWHM Limits** (if enabled):
   - Check each measurement: `fwhm_lower_limit <= fwhm <= fwhm_upper_limit`
2. **SMSR Limits** (if enabled):
   - Check each measurement: `smsr_lower_limit <= smsr <= smsr_upper_limit`
3. **Delta WL per deg C** (if enabled):
   - Calculate linear fit: `wavelength = slope * temperature + intercept`
   - Check: `delta_wl_lower_limit <= slope <= delta_wl_upper_limit`
4. **FWHM Recovery** (always checked):
   - See [FWHM Recovery Check](#2-fwhm-recovery-check)

**Final Result**: PASS if all checks pass, FAIL if any check fails

### 4. Auto-Center Wavelength
**Location**: `test_execution.py`, lines 171-225

**Algorithm**:
1. After initial setup (TEC/laser enabled, current set)
2. Set Ando span to 10nm (wide span for peak finding)
3. Trigger single sweep
4. Wait for sweep complete
5. Send `DFB_ANALYSIS` command
6. Read `ANA_QUERY` → extract Peak WL
7. Update `center_wl` to Peak WL
8. Configure Ando back to recipe span (1nm) with new center WL

**Purpose**: Automatically center measurement window on actual laser peak wavelength

---

## File Structure

```
Arroyo/
├── main.py                          # Entry point
├── config.json                      # Settings file
├── requirements.txt                 # Python dependencies
│
├── controllers/                     # Instrument controllers
│   ├── arroyo_controller.py        # Arroyo TEC/Laser controller
│   ├── ando_controller.py          # Ando OSA controller
│   └── test_execution.py            # Test execution algorithm
│
├── models/                          # Data models
│   ├── recipe.py                   # Recipe data structure
│   ├── measurement.py              # Measurement data models
│   ├── database.py                 # Database operations
│   └── settings.py                 # Settings management
│
├── views/                           # UI components
│   ├── main_window.py              # Main window
│   ├── test_execution_tab.py       # Test execution UI
│   ├── recipe_creator_tab.py      # Recipe creator UI
│   ├── settings_tab.py             # Settings UI
│   ├── ando_control_tab.py        # Ando manual control UI
│   ├── metadata_dialog.py         # Metadata collection dialog
│   └── status_update_worker.py    # Background status updates
│
├── utils/                           # Utilities
│   ├── plotting.py                 # Plotting widget
│   ├── dark_theme.py               # Dark theme styling
│   └── simulation.py               # Simulation helpers
│
├── recipes/                         # Recipe files (INI format)
│   ├── sample_recipe.ini
│   └── Test.ini
│
├── logs/                            # Log files
│   └── app.log
│
├── ando/                            # Ando OSA library (legacy)
│   ├── utils/
│   │   └── gpib_commands.py        # GPIB command registry
│   └── ALL_COMMANDS.md             # Command reference
│
├── tools/                           # Testing/debugging tools
│   ├── ando_command_tester_gui.py
│   └── arroyo_command_tester_gui.py
│
└── serial_interface.py              # Arroyo serial interface
```

---

## Key Design Decisions

### 1. Simplified Ando Controller
- **Decision**: Direct PyVISA GPIB communication instead of complex controller wrapper
- **Rationale**: Only need basic commands, simpler maintenance
- **Trade-off**: Less abstraction, but more direct control

### 2. Single ANA_QUERY Call
- **Decision**: `read_all_analysis_results()` performs single `ANA_QUERY` and parses all values
- **Rationale**: Reduces measurement time from ~3s to ~0.5s
- **Trade-off**: Less granular error handling, but much faster

### 3. Background Status Updates
- **Decision**: Status worker runs continuously, even during tests
- **Rationale**: UI stays responsive, real-time status display
- **Trade-off**: Potential serial port conflicts, handled gracefully

### 4. Bidirectional Sweep
- **Decision**: Cold→Hot then Hot→Cold sweep
- **Rationale**: Tests thermal hysteresis, more comprehensive
- **Trade-off**: Longer test time, but better characterization

### 5. Set Temperature vs Read Temperature
- **Decision**: Use set temperature for x-axis (not read temperature)
- **Rationale**: Faster execution, no waiting for stabilization
- **Trade-off**: Less accurate temperature, but acceptable for sweep tests

### 6. Recipe-Based Configuration
- **Decision**: INI file format for recipes
- **Rationale**: Human-readable, easy to edit, version control friendly
- **Trade-off**: Less flexible than JSON/YAML, but simpler

---

## Common Issues and Solutions

### Issue 1: GPIB I/O Errors
**Symptom**: `VI_ERROR_IO (-1073807298)` when querying `ANA_QUERY`
**Solution**: 
- Increased GPIB timeout to 5000ms
- Added retry logic (3 retries, 200ms delay)
- Ensure instrument has time to complete analysis

### Issue 2: UI Freezing During Test
**Symptom**: UI becomes unresponsive during test execution
**Solution**: 
- Test runs in `TestExecutionThread` (separate thread)
- Status updates in `StatusUpdateWorker` (separate thread)
- UI updates via signal/slot (thread-safe)

### Issue 3: Serial Port Conflicts
**Symptom**: Status worker fails when test is running
**Solution**: 
- Wrapped status reads in try-except
- Log errors at DEBUG level (non-critical)
- Status worker continues, resumes when port available

### Issue 4: Delay Not Applied
**Symptom**: Delay from recipe ignored
**Solution**: 
- Delay occurs AFTER TEC temp set and sweep complete
- Delay occurs BEFORE reading ANA_QUERY
- Check `_take_measurement()` method for correct delay placement

### Issue 5: Current Units Mismatch
**Symptom**: Current set incorrectly (e.g., 0.3A becomes 0.3mA)
**Solution**: 
- Recipe stores current in mA
- UI displays current in Amps (3 decimals)
- Conversion: `current_ma = current_amps * 1000`

---

## Future Enhancements

### Potential Improvements
1. **Multi-threaded Measurements**: Parallel measurement at multiple temperatures
2. **Real-time Pass/Fail Display**: Show pass/fail status during test
3. **Export Results**: Export plots and data to CSV/Excel
4. **Recipe Templates**: Pre-defined recipe templates for common tests
5. **Test History**: View previous test results in UI
6. **Advanced Plotting**: Additional plot types (wavelength shift, SMSR vs temp)
7. **Automated Reporting**: Generate PDF reports with plots and results
8. **Multi-Station Support**: Support for multiple test stations simultaneously

---

## Conclusion

This documentation provides a comprehensive overview of the VBG Stability Test System architecture. Key points:

- **Modular Design**: Clear separation between controllers, models, views, and utils
- **Threading**: Background threads for test execution and status updates
- **Recipe-Based**: Flexible test configuration via INI files
- **Database Integration**: SQL Server for test data storage
- **Real-Time Visualization**: Live plotting with multi-axis support
- **Robust Error Handling**: Graceful handling of instrument errors and conflicts

For specific implementation details, refer to the source code files mentioned in each section.


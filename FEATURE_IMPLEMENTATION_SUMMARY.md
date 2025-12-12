# Feature Implementation Summary

## Feature 1: Enhanced FWHM Recovery Check

### Overview
Modified the stability test protocol to take multiple measurements when FWHM exceeds the threshold for 2 consecutive increments.

### Implementation Details

**Location**: `Arroyo/controllers/test_execution.py`

**Changes**:
1. Added tracking of previous FWHM value during temperature sweeps
2. Added check for 2 consecutive increments above threshold
3. Created `_take_multiple_measurements_at_temp()` method to take 4-5 additional measurements at the same temperature
4. Modified both cold→hot and hot→cold sweep loops to implement the enhanced check

**Behavior**:
- When FWHM exceeds the threshold (from recipe, default 0.03nm) at measurement N
- And FWHM still exceeds threshold at measurement N+1 (2nd consecutive increment)
- The system will:
  1. Stay at the current temperature setpoint (no temperature change)
  2. Take 5 additional measurements using ANA_QUERY command
  3. Use the latest (5th) measurement for that temperature point
  4. Continue with the normal sweep

**Key Methods**:
- `_take_multiple_measurements_at_temp()`: Takes multiple measurements at the same temperature
- Modified sweep loops in `execute_test()`: Check for consecutive threshold violations

**Logging**:
- Logs when FWHM threshold is exceeded for 2 consecutive increments
- Logs each multiple measurement taken
- Logs which measurement number is used (the last one)

---

## Feature 2: Data Viewer GUI Application

### Overview
Created a separate GUI application for viewing test results from the database.

### Implementation Details

**Location**: `Arroyo/data_viewer/`

**Files Created**:
- `main.py`: Entry point for the Data Viewer application
- `data_viewer_window.py`: Main GUI window with search, metadata display, and plotting
- `__init__.py`: Package initialization
- `README.md`: Usage documentation

**Database Methods Added** (`Arroyo/models/database.py`):
- `search_tests_by_serial_number()`: Search for tests by Laser SN or VBG SN
- `get_measurements_for_test()`: Get all measurements for a specific test

### Features

1. **Search Functionality**:
   - Search by Laser Serial Number or VBG Serial Number
   - Searches both fields simultaneously
   - Returns all matching tests ordered by most recent first

2. **Test Selection**:
   - Dropdown shows all tests for a serial number
   - Each entry displays timestamp and status for easy identification
   - Latest test is selected by default

3. **Metadata Display**:
   - Operator name
   - Station name
   - Laser SN
   - VBG SN
   - Part Number
   - VBG Efficiency
   - Pass/Fail status (color-coded: green for PASS, red for FAIL)
   - Start and End timestamps

4. **Plotting**:
   - Multi-axis plot showing:
     - FWHM vs Temperature (cyan, left axis)
     - SMSR vs Temperature (yellow, right axis)
     - Peak Wavelength vs Temperature (pink, offset right axis)
   - Interactive matplotlib toolbar (zoom, pan, home, back/forward)
   - Dark theme styling consistent with main application

### Usage

**Running the Data Viewer**:
```bash
python data_viewer/main.py
```

**Workflow**:
1. Enter serial number in search field
2. Click "Search" or press Enter
3. Select test from dropdown (if multiple results)
4. View metadata and plot

### Database Connection

- Uses same database settings as main application (`config.json`)
- Default server: `451-srv-ipssql1\ipssqlsrv`
- Default database: `IPSMES`
- Uses Windows Authentication (Trusted Connection)

---

## Testing Recommendations

### Feature 1 Testing:
1. Create a recipe with FWHM recovery threshold = 0.03nm
2. Run a test where FWHM exceeds 0.03nm for 2 consecutive increments
3. Verify that:
   - System stays at the same temperature
   - Takes 5 additional measurements
   - Uses the last measurement for that temperature point
   - Continues with normal sweep
   - Pass/fail evaluation uses the updated measurement

### Feature 2 Testing:
1. Ensure database has test data
2. Run Data Viewer application
3. Search for a serial number with multiple tests
4. Verify:
   - Latest test is shown by default
   - Dropdown shows all tests with timestamps
   - Metadata displays correctly
   - Plot shows all three parameters (FWHM, SMSR, Peak WL)
   - Plotting tools work (zoom, pan, etc.)

---

## Notes

- Both features are backward compatible with existing tests
- Feature 1 only activates when threshold is exceeded for 2 consecutive increments
- Feature 2 is a standalone application and doesn't affect the main test execution application
- Database methods added are safe and don't modify existing functionality


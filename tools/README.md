# Instrument Command Test Tools

This directory contains tools for testing and verifying all instrument commands used in the codebase.

## Files

1. **`test_arroyo_commands.py`** - Command-line script to test all Arroyo commands
2. **`test_ando_commands.py`** - Command-line script to test all Ando OSA commands
3. **`instrument_test_gui.py`** - Interactive GUI for testing commands visually
4. **`arroyo_command_tester_gui.py`** - Interactive GUI specifically for Arroyo command testing
5. **`ando_command_tester_gui.py`** - Interactive GUI specifically for Ando OSA command testing

## Usage

### Command-Line Scripts

#### Test Arroyo Commands

```bash
# Test with real hardware (auto-detect port)
python tools/test_arroyo_commands.py

# Test with specific port
python tools/test_arroyo_commands.py --port COM6

# Test in simulation mode
python tools/test_arroyo_commands.py --simulation

# Save results to specific file
python tools/test_arroyo_commands.py --port COM6 --output my_results.json
```

#### Test Ando OSA Commands

```bash
# Test with real hardware (auto-detect GPIB)
python tools/test_ando_commands.py

# Test with specific GPIB address
python tools/test_ando_commands.py --gpib GPIB0::1::INSTR

# Test in simulation mode
python tools/test_ando_commands.py --simulation

# Save results to specific file
python tools/test_ando_commands.py --gpib GPIB0::1::INSTR --output my_results.json
```

### GUI Applications

#### Unified Instrument Test GUI

Launch the unified interactive GUI:

```bash
python tools/instrument_test_gui.py
```

#### Arroyo Command Tester GUI

Interactive GUI specifically for Arroyo commands:

```bash
python tools/arroyo_command_tester_gui.py
```

**Features:**
- Select commands from dropdown
- Customize arguments via GUI inputs (temperature, current, etc.)
- Real-time response display
- Command history with color coding
- Save/load test results
- Simulation mode support
- COM port selection

#### Ando OSA Command Tester GUI

Interactive GUI specifically for Ando OSA GPIB commands:

```bash
python tools/ando_command_tester_gui.py
```

**Features:**
- Select GPIB commands from registry (all commands from `gpib_commands.py`)
- Customize arguments via GUI inputs (wavelength, span, resolution, etc.)
- Real-time response display
- Command history with color coding
- Save/load test results
- GPIB address scanning
- Simulation mode support
- Automatic parameter type detection (wavelength, span, resolution, etc.)

#### GUI Features:

1. **Connection Panel**
   - Connect to Arroyo (specify COM port or use simulation)
   - Connect to Ando OSA (specify GPIB address or use simulation)
   - Visual connection status indicators

2. **Arroyo Tab**
   - Test TEC temperature commands (read, set)
   - Test laser current commands (read, set)
   - Test laser power reading
   - Test output control (enable/disable TEC and Laser)
   - Test limit settings (max temperature, max current)
   - "Run All Tests" button for comprehensive testing

3. **Ando OSA Tab**
   - Test configuration commands (center wavelength, span, resolution)
   - Test sweep control (configure, trigger, wait for completion)
   - Test measurement commands (FWHM, SMSR, peak wavelength)
   - "Run All Tests" button for comprehensive testing

4. **Results Tab**
   - Table view of all test results
   - Color-coded by status (green=pass, red=fail, yellow=error)
   - Shows timestamp, command name, status, response, and duration
   - Save results to JSON file
   - Load previously saved results

## Output Format

Results are saved as JSON files with the following structure:

```json
{
  "instrument": "Arroyo" or "Ando OSA",
  "port" or "gpib_address": "...",
  "simulation_mode": true/false,
  "test_date": "2025-11-21T13:00:00",
  "summary": {
    "total_tests": 25,
    "passed": 23,
    "failed": 2,
    "errors": ["error1", "error2"]
  },
  "results": [
    {
      "command": "read_temperature",
      "timestamp": "2025-11-21T13:00:00",
      "status": "PASS",
      "response": "25.5",
      "duration_ms": 45.2,
      "error": null
    },
    ...
  ]
}
```

## Test Coverage

### Arroyo Commands Tested:

- **TEC Temperature**: read_mode, set_mode, read_temperature, read_set_temperature, set_tec_temperature
- **Laser Current**: set_laser_current, read_laser_current
- **Laser Power**: read_laser_power
- **Output Control**: set_output, read_output, laser_set_output, laser_read_output
- **Limits**: set_max_temperature, set_max_current

### Ando OSA Commands Tested:

- **Configuration**: get_center_wavelength, set_center_wavelength, get_span, set_span, get_resolution, set_resolution
- **Sweep Control**: configure_sweep, set_repeat_mode, trigger_sweep, wait_for_sweep_complete
- **Measurements**: read_fwhm, read_smsr, read_peak_wavelength
- **Direct GPIB Queries**: CENTER:WL?, SPAN? (if available)

## Analysis

Results files can be analyzed to:
- Identify which commands are working correctly
- Measure command execution times
- Detect intermittent failures
- Compare performance between simulation and real hardware
- Generate test reports

## Example Workflow

1. **Run command-line tests** to get comprehensive results:
   ```bash
   python tools/test_arroyo_commands.py --port COM6
   python tools/test_ando_commands.py --gpib GPIB0::1::INSTR
   ```

2. **Use GUI for interactive testing**:
   ```bash
   python tools/instrument_test_gui.py
   ```
   - Connect to instruments
   - Test individual commands
   - Visualize results in real-time
   - Save results for analysis

3. **Analyze results**:
   - Open JSON files in a text editor or JSON viewer
   - Check summary statistics
   - Review failed commands and errors
   - Compare execution times

## Notes

- Tests run sequentially, so total time depends on instrument response times
- Some commands may take longer (e.g., sweep completion)
- Simulation mode runs much faster than real hardware
- Results are automatically saved to `test_results/` directory
- GUI allows real-time testing without running full test suite


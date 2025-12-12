# Arroyo Commands Usage in Main Program

This document lists all Arroyo commands actually used in the main program, grouped by context (Initialization, GUI Actions, Timeout-Critical, etc.).

---

## 1. INITIALIZATION / CONNECTION

**When**: During application startup and instrument connection  
**Frequency**: Once per connection  
**Impact**: Medium (affects startup time)

| Command | Serial Command | Method | Location | Purpose |
|---------|---------------|--------|----------|---------|
| Device Identification | `*IDN?` | `write_command("*IDN?")` | `serial_interface.py::__init__()` | Identify device type (TEC/LASER) |
| Read Mode | `TEC:MODE?` | `device.read_mode()` | `arroyo_controller.py::set_tec_temperature()` | Check if device is in temperature mode |
| Set Mode (if needed) | `TEC:MODE:T` | `device.set_mode("T")` | `arroyo_controller.py::set_tec_temperature()` | Ensure device is in temperature mode |

**Notes**:
- `*IDN?` is called during `ArroyoDriver.__init__()` to detect device type
- Mode check happens before setting temperature to ensure correct mode
- These commands are called once during connection setup

---

## 2. GUI SETTINGS / USER ACTIONS

**When**: User interacts with GUI controls  
**Frequency**: On-demand (user-triggered)  
**Impact**: Low (user-initiated, not automatic)

### 2.1 TEC Output Control

| Command | Serial Command | Method | Location | Trigger |
|---------|---------------|--------|----------|---------|
| Set TEC Output | `TEC:OUT <value>` | `arroyo_ctrl.set_output(True/False)` | `test_execution_tab.py::on_tec_output_toggle()` | User clicks "Enable TEC" / "Disable TEC" button |
| Read TEC Output | `TEC:OUT?` | `arroyo_ctrl.read_output()` | `test_execution_tab.py::update_indicators()` | Status indicator update |

### 2.2 Laser Output Control

| Command | Serial Command | Method | Location | Trigger |
|---------|---------------|--------|----------|---------|
| Set Laser Output | `LASER:OUTPUT <value>` | `arroyo_ctrl.laser_set_output(True/False)` | `test_execution_tab.py::on_laser_output_toggle()` | User clicks "Enable Laser" / "Disable Laser" button |
| Set TEC Output (auto) | `TEC:OUT 1` | `device.set_output(1)` | `arroyo_controller.py::laser_set_output()` | Auto-enabled when laser is enabled |
| Read Laser Output | `LASER:OUTPUT?` | `arroyo_ctrl.laser_read_output()` | `test_execution_tab.py::update_indicators()` | Status indicator update |

### 2.3 Limit Settings

| Command | Serial Command | Method | Location | Trigger |
|---------|---------------|--------|----------|---------|
| Set Max Temperature | `TEC:LIM:THI <value>` | `arroyo_ctrl.set_max_temperature(value)` | `test_execution_tab.py::on_max_temp_changed()` | User changes "Max Temp" spinbox value |
| Set Max Current | `LASER:LIMIT:LDI <value>` | `arroyo_ctrl.set_max_current(value)` | `test_execution_tab.py::on_max_current_changed()` | User changes "Max Current" spinbox value |

### 2.4 Manual Control Settings

| Command | Serial Command | Method | Location | Trigger |
|---------|---------------|--------|----------|---------|
| Set TEC Temperature | `TEC:T <value>` | `arroyo_ctrl.set_tec_temperature(value)` | `test_execution_tab.py::on_tec_setpoint_changed()` | User changes TEC setpoint (if manual control exists) |
| Set Laser Current | `LASER:LDI <value>` | `arroyo_ctrl.set_laser_current(value)` | `test_execution_tab.py::on_laser_current_changed()` | User changes laser current spinbox value |

**Notes**:
- These commands are only called when user explicitly changes settings
- Not part of automatic loops, so they don't contribute to slowdowns
- Laser output enable automatically enables TEC output (safety feature)

---

## 3. TIMEOUT-CRITICAL COMMANDS (Status Update Loop)

**When**: Background timer (every 1-2 seconds)  
**Frequency**: High (continuous polling)  
**Impact**: **HIGH - Primary cause of slowdowns**

### 3.1 Status Update Loop

| Command | Serial Command | Method | Location | Frequency | Max Timeout |
|---------|---------------|--------|----------|-----------|-------------|
| Read Temperature | `TEC:T?` | `arroyo_ctrl.read_temperature()` | `test_execution_tab.py::update_instrument_status()` | Every 1-2 seconds | 1.8s (3 retries × 0.6s) |
| Read Laser Current | `LASER:LDI?` or `LASER:I?` | `arroyo_ctrl.read_laser_current()` | `test_execution_tab.py::update_instrument_status()` | Every 1-2 seconds | 1.8s (3 retries × 0.6s) |
| Read Laser Power | `LASER:MDP?` | `arroyo_ctrl.read_laser_power()` | `test_execution_tab.py::update_instrument_status()` | Every 1-2 seconds | 1.8s (3 retries × 0.6s) |

**Performance Impact**:
- **Total per status update**: Up to 5.4 seconds worst case (3 × 1.8s)
- **Normal case**: ~1.8 seconds (3 × 0.6s)
- **At 1-second interval**: Can cause UI lag if reads take long
- **At 2-second interval**: Better, but still can lag

**Notes**:
- These commands are called **continuously** in the background
- They are the **primary cause** of slowdowns when connected to real hardware
- Each command can take up to 1.8 seconds (with retries)
- All three are called sequentially, blocking the UI thread

---

## 4. TEST EXECUTION COMMANDS

**When**: During automated test execution  
**Frequency**: Per temperature point in sweep  
**Impact**: Medium (affects test duration)

### 4.1 Test Setup

| Command | Serial Command | Method | Location | When |
|---------|---------------|--------|----------|------|
| Set Laser Current | `LASER:LDI <value>` | `arroyo_ctrl.set_laser_current(current)` | `test_execution.py::execute_test()` | Once at test start |

### 4.2 Temperature Sweep Loop

**Per Temperature Point**:

| Command | Serial Command | Method | Location | When |
|---------|---------------|--------|----------|------|
| Read Mode | `TEC:MODE?` | `device.read_mode()` | `arroyo_controller.py::set_tec_temperature()` | Before setting temperature |
| Set Mode (if needed) | `TEC:MODE:T` | `device.set_mode("T")` | `arroyo_controller.py::set_tec_temperature()` | If not already in T mode |
| Set Temperature | `TEC:T <value>` | `arroyo_ctrl.set_tec_temperature(temp)` | `test_execution.py::execute_test()` | For each temperature point |
| Read Set Temperature | `TEC:SET:T?` | `device.read_set_temp()` | `serial_interface.py::set_temp()` | After setting (verification) |
| Read Temperature | `TEC:T?` | `arroyo_ctrl.read_temperature()` | `test_execution.py::execute_test()` | After stabilization delay |

**Performance Impact**:
- **Per temperature point**: ~3-5 seconds (set + read + verification)
- **For 10 points**: ~30-50 seconds total
- These commands are called sequentially, so they don't cause UI lag (test runs in separate thread)

**Notes**:
- Mode check happens before each temperature set (if device mode changed)
- Temperature set includes verification read
- Actual temperature is read after stabilization delay

---

## 5. INDICATOR UPDATE COMMANDS

**When**: Status indicator updates (less frequent than status loop)  
**Frequency**: Low (only when needed)  
**Impact**: Low

| Command | Serial Command | Method | Location | When |
|---------|---------------|--------|----------|------|
| Read TEC Output | `TEC:OUT?` | `arroyo_ctrl.read_output()` | `test_execution_tab.py::update_indicators()` | When updating status indicators |
| Read Laser Output | `LASER:OUTPUT?` | `arroyo_ctrl.laser_read_output()` | `test_execution_tab.py::update_indicators()` | When updating status indicators |

**Notes**:
- These are called less frequently than the main status update loop
- Used to update visual indicators (red/grey circles)
- Not a major contributor to slowdowns

---

## SUMMARY STATISTICS

### Commands by Category

| Category | Count | Impact Level |
|----------|-------|--------------|
| **Initialization** | 3 | Medium |
| **GUI Settings** | 8 | Low |
| **Timeout-Critical (Status Loop)** | 3 | **HIGH** |
| **Test Execution** | 5 | Medium |
| **Indicator Updates** | 2 | Low |
| **Total Unique Commands Used** | **14** | |

### Commands by Frequency

| Frequency | Commands | Impact |
|-----------|----------|--------|
| **Continuous (1-2s)** | `TEC:T?`, `LASER:LDI?`, `LASER:MDP?` | **HIGH - Causes slowdowns** |
| Per Test Point | `TEC:MODE?`, `TEC:MODE:T`, `TEC:T`, `TEC:SET:T?`, `TEC:T?` | Medium |
| On User Action | `TEC:OUT`, `LASER:OUTPUT`, `TEC:LIM:THI`, `LASER:LIMIT:LDI` | Low |
| Once at Startup | `*IDN?` | Low |

---

## PERFORMANCE ANALYSIS

### Primary Bottlenecks

1. **Status Update Loop** (Lines 606-618 in `test_execution_tab.py`)
   - **3 commands** called every 1-2 seconds
   - **Total time**: 1.8-5.4 seconds per cycle
   - **Impact**: UI can freeze/lag during reads
   - **Solution**: Reduce frequency, add caching, or make async

2. **Temperature Set Verification** (Line 323 in `serial_interface.py`)
   - `set_temp()` calls `read_set_temp()` for verification
   - Adds extra read during test execution
   - **Impact**: Adds ~0.6-1.8s per temperature set

### Commands NOT Used

The following commands from `serial_interface.py` are **NOT used** in the main program:
- All TEC current control commands (ITE mode)
- All TEC voltage control commands
- All TEC fan control commands
- All TEC PID/gain control commands
- All TEC tolerance commands
- All TEC autotune commands
- All laser voltage control commands
- All laser mode control commands
- All laser pulse control commands
- All laser monitor diode current commands
- All laser temperature limit commands
- All laser sensor constants commands
- All laser range commands
- All laser photodiode bias commands
- All laser resistance commands
- All laser frequency commands
- All laser pulse width commands

**Total unused commands**: ~62 out of 74 available commands

---

## RECOMMENDATIONS

### To Reduce Slowdowns:

1. **Optimize Status Update Loop**:
   - Reduce update frequency from 1s to 2s (already done in lightweight branch)
   - Implement caching (already done in lightweight branch)
   - Make reads asynchronous/non-blocking
   - Skip reads during test execution

2. **Optimize Temperature Setting**:
   - Remove verification read in `set_temp()` (optional)
   - Cache mode check result
   - Reduce retry count for faster failures

3. **Consider Command Batching**:
   - Read multiple values in single command if device supports
   - Use device-specific optimized commands

4. **Monitor Command Timing**:
   - Use `test_arroyo_timeout_commands.py` to measure actual execution times
   - Identify which specific commands are slowest
   - Optimize those commands first

---

## COMMAND MAPPING

### Controller Method → Serial Command

| Controller Method | Serial Command | Used In |
|-------------------|----------------|---------|
| `read_temperature()` | `TEC:T?` | Status loop, test execution |
| `read_set_temperature()` | `TEC:SET:T?` | Temperature set verification |
| `set_tec_temperature()` | `TEC:T <value>` | Test execution |
| `read_laser_current()` | `LASER:LDI?` | Status loop |
| `set_laser_current()` | `LASER:LDI <value>` | Test execution |
| `read_laser_power()` | `LASER:MDP?` | Status loop |
| `set_output()` | `TEC:OUT <value>` | GUI action |
| `read_output()` | `TEC:OUT?` | Status indicators |
| `laser_set_output()` | `LASER:OUTPUT <value>` | GUI action |
| `laser_read_output()` | `LASER:OUTPUT?` | Status indicators |
| `set_max_temperature()` | `TEC:LIM:THI <value>` | GUI action |
| `set_max_current()` | `LASER:LIMIT:LDI <value>` | GUI action |
| `device.read_mode()` | `TEC:MODE?` | Before temperature set |
| `device.set_mode()` | `TEC:MODE:T` | Before temperature set |

---

## CONCLUSION

**Only 12 out of 74 available commands are actually used** in the main program. The **3 status update loop commands** are the primary cause of slowdowns, called every 1-2 seconds and taking up to 5.4 seconds total per cycle.

**Key Finding**: The slowdown is caused by **frequent polling** of 3 commands (`TEC:T?`, `LASER:LDI?`, `LASER:MDP?`), not by the number of different commands used.


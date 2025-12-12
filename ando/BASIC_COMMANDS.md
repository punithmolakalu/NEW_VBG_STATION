# Basic Ando GPIB Commands Reference

This document describes the **simplified** GPIB command set for basic Ando AQ6317B control.

## Overview

The `gpib_commands.py` file has been simplified to contain only the essential commands needed for basic instrument control. All commands use the correct Ando GPIB format (not SCPI).

## Key Changes from Previous Version

1. **Removed SCPI-style commands**: Removed incorrect commands like `:DISP:WIND:TRAC:Y:SCAL:PDIV` which are not Ando commands
2. **Fixed command formats**: Commands now match the Ando manual exactly:
   - `RESLN{resolution}` - NO space (was `RESOLN {resolution}`)
   - `REFL{level}` - NO space (was `REFL {level}`)
   - `STARTWL{wavelength}` - NO space
   - `STOPWL{wavelength}` - NO space
   - `CTRWL {wavelength}` - HAS space
   - `SPAN {span}` - HAS space
   - `LSCL{scale}` - NO space

3. **Simplified command set**: Reduced from 100+ commands to ~40 essential commands

## Available Commands

### System Commands
- `IDN_QUERY` - Get instrument identification
- `RESET` - Reset instrument
- `STATUS_QUERY` - Get instrument status

### Sweep Control
- `AUTO_SWEEP` - Auto sweep mode
- `SINGLE_SWEEP` - Single sweep
- `REPEAT_SWEEP` - Repeat sweep
- `STOP_SWEEP` - Stop sweep

### Wavelength/Span Settings
- `CENTER_WL_SET` - Set center wavelength (requires `wavelength` parameter)
- `CENTER_WL_QUERY` - Query center wavelength
- `START_WL_SET` - Set start wavelength (requires `wavelength` parameter)
- `STOP_WL_SET` - Set stop wavelength (requires `wavelength` parameter)
- `SPAN_SET` - Set span (requires `span` parameter)
- `SPAN_QUERY` - Query span

### Resolution Settings
- `RESOLUTION_SET` - Set resolution (requires `resolution` parameter)
- `RESOLUTION_QUERY` - Query resolution

### Reference Level
- `REF_LEVEL_DBM_SET` - Set reference level in dBm (requires `level` parameter)
- `REF_LEVEL_QUERY` - Query reference level
- `LEVEL_SCALE_SET` - Set level scale (requires `scale` parameter)
- `LEVEL_SCALE_QUERY` - Query level scale
- `LEVEL_SCALE_LINEAR` - Set linear scale

### Sensitivity
- `SENS_NORMAL_RANGE_HOLD` - Normal range hold
- `SENS_NORMAL_RANGE_AUTO` - Normal range auto
- `SENS_MID` - MID sensitivity
- `SENS_HIGH_1` - HIGH 1 sensitivity
- `SENS_HIGH_2` - HIGH 2 sensitivity
- `SENS_HIGH_3` - HIGH 3 sensitivity
- `SENSITIVITY_QUERY` - Query sensitivity mode

### Trace Control
- `TRACE_A_ACTIVE` - Set trace A active
- `TRACE_B_ACTIVE` - Set trace B active
- `TRACE_C_ACTIVE` - Set trace C active

### Peak Search
- `PEAK_SEARCH` - Perform peak search
- `PEAK_WL_QUERY` - Query peak wavelength
- `PEAK_LVL_QUERY` - Query peak level

### Analysis Commands
- `DFB_ANALYSIS` - DFB-LD analysis
- `LED_ANALYSIS` - LED analysis
- `FP_ANALYSIS` - FP-LD analysis
- `ANA_QUERY` - Query analysis results
- `SPEC_WIDTH_THRESH_SET` - Set spectral width threshold (requires `threshold_db` parameter)
- `SPEC_WIDTH_SEARCH` - Search spectral width
- `SPEC_WIDTH_QUERY` - Query spectral width

### Trace Data Output
- `WDATA_A_QUERY` - Query wavelength data trace A
- `LDATA_A_QUERY` - Query level data trace A
- `WDATA_B_QUERY` - Query wavelength data trace B
- `LDATA_B_QUERY` - Query level data trace B
- `WDATA_C_QUERY` - Query wavelength data trace C
- `LDATA_C_QUERY` - Query level data trace C

### Other Settings
- `AVERAGE_TIMES_SET` - Set average times (requires `times` parameter)
- `WLMODE_AIR` - Set wavelength mode to Air
- `WLMODE_VACUUM` - Set wavelength mode to Vacuum
- `SCALEMODE_LINEAR` - Set scale mode to Linear
- `SCALEMODE_LOG` - Set scale mode to Log

## Usage Examples

```python
from ando.utils.gpib_commands import get_command

# Set center wavelength
cmd, is_query = get_command("CENTER_WL_SET", wavelength=1550.0)
# Returns: ("CTRWL 1550.00", False)
instrument.write(cmd)

# Query center wavelength
cmd, is_query = get_command("CENTER_WL_QUERY")
# Returns: ("CTRWL?", True)
response = instrument.query(cmd)

# Set resolution (note: NO space in command)
cmd, is_query = get_command("RESOLUTION_SET", resolution=0.1)
# Returns: ("RESLN0.100", False)
instrument.write(cmd)

# Set reference level (note: NO space in command)
cmd, is_query = get_command("REF_LEVEL_DBM_SET", level=-10.0)
# Returns: ("REFL-10.0", False)
instrument.write(cmd)

# Trigger single sweep
cmd, is_query = get_command("SINGLE_SWEEP")
# Returns: ("SINGLE", False)
instrument.write(cmd)
```

## Adding More Commands

If you need additional commands, refer to `ALL_COMMANDS.md` for the complete command reference. Add them to `gpib_commands.py` following the same format:

```python
"COMMAND_NAME": CommandSpec("GPIB_COMMAND_FORMAT", is_query=False),
"COMMAND_NAME_QUERY": CommandSpec("GPIB_COMMAND?", is_query=True),
```

**Important**: Pay attention to whether the Ando command format uses spaces or not:
- Commands with spaces: `CTRWL {wavelength}`, `SPAN {span}`, `PEAK SEARCH`
- Commands without spaces: `RESLN{resolution}`, `REFL{level}`, `STARTWL{wavelength}`

## Notes

- All commands are case-insensitive when using `get_command()`
- Query commands return `is_query=True` and should use `instrument.query()` instead of `instrument.write()`
- Parameter formatting uses Python format strings (e.g., `{wavelength:.2f}` for 2 decimal places)
- For the complete command reference, see `ALL_COMMANDS.md`


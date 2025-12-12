# Simplified Ando Controller

## Overview

The `ando_controller.py` has been **simplified** to use GPIB commands directly via PyVISA, removing the dependency on the complex `aq6317b_controller.py`.

## What Changed

### Before
- Depended on `AQ6317BController` from `aNDO` package
- Required complex controller with many features you don't need
- Import: `from ando import AQ6317BController as AndoDriver`

### After
- Uses **PyVISA directly** for GPIB communication
- Uses **simplified GPIB commands** from `ando/utils/gpib_commands.py`
- No dependency on complex controller
- Import: `from controllers.ando_controller import AndoController`

## Key Benefits

1. **Simpler**: Only ~460 lines vs thousands in the complex controller
2. **Direct GPIB**: Uses PyVISA directly - no abstraction layers
3. **Correct Commands**: Uses the corrected GPIB command formats
4. **No Dependencies**: Doesn't require the `aNDO` package's complex controller
5. **Backward Compatible**: Still works with existing code

## How It Works

### Connection
```python
controller = AndoController(gpib_address='GPIB0::10::INSTR')
controller.connect()
```

### Sending Commands
Uses the simplified `gpib_commands.py` registry:
```python
# Internally uses get_command() from gpib_commands.py
controller.set_center_wavelength(1550.0)  # Sends: CTRWL 1550.00
controller.set_span(2.0)                  # Sends: SPAN 2.00
controller.set_resolution(0.1)            # Sends: RESLN0.100
```

### Querying Values
```python
center_wl = controller.get_center_wavelength()  # Queries: CTRWL?
span = controller.get_span()                    # Queries: SPAN?
```

## Available Methods

### Basic Control
- `connect()` - Connect to GPIB device
- `disconnect()` - Disconnect and release to local control
- `configure_sweep(center_wl, span, resolution)` - Configure sweep parameters
- `trigger_sweep()` - Start single sweep
- `stop_sweep()` - Stop current sweep
- `set_repeat_mode(enabled)` - Set continuous/single mode

### Wavelength Settings
- `set_center_wavelength(wavelength)` - Set center wavelength
- `set_span(span)` - Set span
- `set_resolution(resolution)` - Set resolution
- `get_center_wavelength()` - Get center wavelength
- `get_span()` - Get span
- `get_resolution()` - Get resolution

### Analysis
- `read_fwhm()` - Read FWHM (spectral width) from analysis
- `read_smsr()` - Read SMSR from DFB-LD analysis
- `read_peak_wavelength()` - Read peak wavelength

### Simulation Support
- `set_simulation_helper(helper)` - Set simulation helper
- `set_simulation_temperature(temp)` - Set simulation temperature
- `set_simulation_direction(direction)` - Set simulation direction

## Backward Compatibility

The controller maintains backward compatibility with existing code:

```python
# Old code that still works:
controller.device.set_center_wavelength(1550.0)  # device returns self
controller.device.instrument.write("SINGLE")     # instrument property available
```

## Direct GPIB Access

If you need direct GPIB access:

```python
# Access PyVISA instrument directly
if controller.connected:
    controller.instrument.write("SINGLE")
    response = controller.instrument.query("CTRWL?")
```

## Adding More Commands

To add more GPIB commands:

1. Add to `ando/utils/gpib_commands.py`:
```python
"NEW_COMMAND": CommandSpec("GPIB_COMMAND_FORMAT", is_query=False),
```

2. Use in controller:
```python
self._send_command("NEW_COMMAND", param=value)
```

## Dependencies

**Required:**
- `pyvisa` - For GPIB communication
- `ando.utils.gpib_commands` - Simplified command registry

**Not Required:**
- `aNDO` package's `AQ6317BController` (removed dependency)
- Complex controller with hundreds of methods

## Example Usage

```python
from controllers.ando_controller import AndoController

# Create controller
controller = AndoController(
    simulation_mode=False,
    gpib_address='GPIB0::10::INSTR'
)

# Connect
if controller.connect():
    # Configure sweep
    controller.configure_sweep(
        center_wavelength=1550.0,
        span=2.0,
        resolution=0.1
    )
    
    # Trigger sweep
    controller.trigger_sweep()
    
    # Wait for completion
    controller.wait_for_sweep_complete(timeout=30.0)
    
    # Read results
    fwhm = controller.read_fwhm()
    smsr = controller.read_smsr()
    peak_wl = controller.read_peak_wavelength()
    
    print(f"FWHM: {fwhm} nm")
    print(f"SMSR: {smsr} dB")
    print(f"Peak WL: {peak_wl} nm")
    
    # Disconnect
    controller.disconnect()
```

## Migration Notes

If you were using the old controller:

1. **No changes needed** - The API is the same
2. **Import stays the same**: `from controllers.ando_controller import AndoController`
3. **All methods work the same way**
4. **Backward compatible** - `controller.device` and `controller.device.instrument` still work

## Summary

✅ **Simplified** - Direct GPIB via PyVISA  
✅ **Correct** - Uses proper Ando command formats  
✅ **Lightweight** - No complex dependencies  
✅ **Compatible** - Works with existing code  
✅ **Maintainable** - Easy to understand and extend  


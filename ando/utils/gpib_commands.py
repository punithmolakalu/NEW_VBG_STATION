"""
Simplified GPIB command registry for Ando AQ6317B.
Contains only the essential commands needed for basic instrument control.

All commands use the correct Ando GPIB format (not SCPI).
Commands are based on the Ando AQ6317B manual (see ALL_COMMANDS.md).
"""

from typing import Dict, Any, Tuple, List


class CommandSpec:
    """Specification for a single GPIB command."""

    def __init__(self, template: str, is_query: bool = False):
        self.template = template
        self.is_query = is_query

    def format(self, **params: Any) -> str:
        try:
            return self.template.format(**params)
        except KeyError as exc:
            missing = str(exc).strip("'")
            raise ValueError(f"Missing parameter '{missing}' for command template '{self.template}'")


# Essential GPIB commands for basic Ando AQ6317B control
gpib_commands: Dict[str, CommandSpec] = {
    # ===== System Commands =====
    "IDN_QUERY": CommandSpec("*IDN?", is_query=True),
    "RESET": CommandSpec("*RST"),
    "STATUS_QUERY": CommandSpec("STATUS?", is_query=True),
    
    # ===== Sweep Control =====
    "AUTO_SWEEP": CommandSpec("AUTO"),
    "SINGLE_SWEEP": CommandSpec("SGL"),
    "REPEAT_SWEEP": CommandSpec("RPT"),
    "STOP_SWEEP": CommandSpec("STP"),
    "SWEEP_QUERY": CommandSpec("SWEEP?", is_query=True),  # Returns: 0=STOP, 1=SINGLE, 2=REPEAT, 3=AUTO, etc.
    
    
    # ===== Wavelength/Span Settings =====
    # Note: CTRWL command uses space before value
    "CENTER_WL_SET": CommandSpec("CTRWL {wavelength:.2f}"),
    "CENTER_WL_QUERY": CommandSpec("CTRWL?", is_query=True),
    
    # STARTWL and STOPWL have no space (per manual)
    "START_WL_SET": CommandSpec("STARTWL{wavelength:.2f}"),
    "STOP_WL_SET": CommandSpec("STOPWL{wavelength:.2f}"),
    
    # SPAN command uses space before value
    "SPAN_SET": CommandSpec("SPAN {span:.2f}"),
    "SPAN_QUERY": CommandSpec("SPAN?", is_query=True),
    
    # ===== Resolution Settings =====
    # RESLN command has NO space (per manual: RESLN{resolution})
    "RESOLUTION_SET": CommandSpec("RESLN{resolution:.3f}"),
    "RESOLUTION_QUERY": CommandSpec("RESOLN?", is_query=True),
    
    # ===== Reference Level =====
    # REFL command has NO space (per manual: REFL{level})
    "REF_LEVEL_DBM_SET": CommandSpec("REFL{level:.1f}"),
    "REF_LEVEL_QUERY": CommandSpec("REFL?", is_query=True),
    
    # Level scale - LSCL command has NO space (per manual: LSCL{scale})
    "LEVEL_SCALE_SET": CommandSpec("LSCL{scale:.1f}"),
    "LEVEL_SCALE_QUERY": CommandSpec("LSCL?", is_query=True),
    "LEVEL_SCALE_LINEAR": CommandSpec("LSCL0"),
    
    # ===== Sensitivity =====
    "SENS_NORMAL_RANGE_HOLD": CommandSpec("SNHD"),
    "SENS_NORMAL_RANGE_AUTO": CommandSpec("SNAT"),
    "SENS_MID": CommandSpec("SMID"),
    "SENS_HIGH_1": CommandSpec("SHI1"),
    "SENS_HIGH_2": CommandSpec("SHI2"),
    "SENS_HIGH_3": CommandSpec("SHI3"),
    "SENSITIVITY_QUERY": CommandSpec("SENS?", is_query=True),
    
    # ===== Trace Control =====
    "TRACE_A_ACTIVE": CommandSpec("TRACE A"),
    "TRACE_B_ACTIVE": CommandSpec("TRACE B"),
    "TRACE_C_ACTIVE": CommandSpec("TRACE C"),
    
    # ===== Peak Search =====
    "PEAK_SEARCH": CommandSpec("PEAK SEARCH"),
    "PEAK_WL_QUERY": CommandSpec("PKWL?", is_query=True),
    "PEAK_LVL_QUERY": CommandSpec("PKLVL?", is_query=True),
    
    # ===== Analysis Commands =====
    # DFB-LD and LED analysis
    "DFB_ANALYSIS": CommandSpec("DFBAN"),
    "LED_ANALYSIS": CommandSpec("LEDAN"),
    "FP_ANALYSIS": CommandSpec("FPAN"),
    "ANA_QUERY": CommandSpec("ANA?", is_query=True),
    
    # Spectral width analysis
    "SPEC_WIDTH_THRESH_SET": CommandSpec("SPEC WD THRESH {threshold_db:.1f}dB"),
    "SPEC_WIDTH_SEARCH": CommandSpec("SPEC WD SEARCH"),
    "SPEC_WIDTH_QUERY": CommandSpec("SPWD?", is_query=True),
    
    # ===== Trace Data Output =====
    # WDATA and LDATA commands - these are query commands (return data)
    "WDATA_A_QUERY": CommandSpec("WDATA?", is_query=True),
    "LDATA_A_QUERY": CommandSpec("LDATA?", is_query=True),
    "WDATA_B_QUERY": CommandSpec("WDATB?", is_query=True),
    "LDATA_B_QUERY": CommandSpec("LDATB?", is_query=True),
    "WDATA_C_QUERY": CommandSpec("WDATC?", is_query=True),
    "LDATA_C_QUERY": CommandSpec("LDATC?", is_query=True),
    
    # ===== Average Times =====
    "AVERAGE_TIMES_SET": CommandSpec("AVERAGE TIMES {times}"),
    
    # ===== Wavelength Mode =====
    "WLMODE_AIR": CommandSpec("WLMODE0"),
    "WLMODE_VACUUM": CommandSpec("WLMODE1"),
    
    # ===== Scale Mode =====
    "SCALEMODE_LINEAR": CommandSpec("SCALEMODE0"),
    "SCALEMODE_LOG": CommandSpec("SCALEMODE1"),
}


def get_command(name: str, **params: Any) -> Tuple[str, bool]:
    """
    Get a formatted GPIB command string.
    
    Args:
        name: Command name (case-insensitive)
        **params: Parameters for command formatting
        
    Returns:
        Tuple of (command_string, is_query)
        
    Example:
        >>> cmd, is_query = get_command("CENTER_WL_SET", wavelength=1550.0)
        >>> print(cmd)
        'CTRWL 1550.00'
    """
    key = name.strip().upper()
    if key not in gpib_commands:
        raise KeyError(f"Unknown command name '{name}'. Available commands: {', '.join(sorted(gpib_commands.keys()))}")
    spec = gpib_commands[key]
    return spec.format(**params), spec.is_query


def is_query(name: str) -> bool:
    """Check if a command is a query command (returns data)."""
    key = name.strip().upper()
    if key not in gpib_commands:
        raise KeyError(f"Unknown command name '{name}'")
    return gpib_commands[key].is_query


def list_command_names() -> List[str]:
    """List all available command names."""
    return sorted(gpib_commands.keys())

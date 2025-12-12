"""
Recipe model for managing test recipe files (.ini format)
Based on LabVIEW recipe format shown in image.png
"""

import configparser
import os
from typing import Dict, Any, Optional
from dataclasses import dataclass


class RecipeError(Exception):
    """Exception raised for recipe-related errors"""
    pass


@dataclass
class Recipe:
    """Recipe data structure"""
    # Control Parameters
    min_temp: float = 0.0
    max_temp: float = 0.0
    temp_increment: float = 0.0
    wait_time_ms: float = 0.0
    set_current_ma: float = 0.0
    use_current_at_rated_power: bool = False
    init_temp: float = 0.0
    
    # Ando Parameters
    center_wavelength: float = 785.0  # Center wavelength in nm (default 785nm)
    span: float = 2.0  # Span in nm (default 2nm, range 1-10nm)
    sampling: float = 0.0  # Legacy field - kept for backward compatibility (use resolution instead)
    resolution: float = 0.001  # Resolution in nm (default 0.001nm)
    sensitivity: str = "MID"  # Sensitivity mode (default MID)
    continuous_scan: bool = False
    
    # Limits (Pass/Fail Criteria)
    fwhm_lower_limit: float = 0.0
    fwhm_upper_limit: float = 0.0
    fwhm_enable: bool = False
    smsr_lower_limit: float = 0.0
    smsr_upper_limit: float = 0.0
    smsr_enable: bool = False
    delta_wl_per_deg_c_lower_limit: float = 0.0
    delta_wl_per_deg_c_upper_limit: float = 0.0
    delta_wl_per_deg_c_enable: bool = False
    
    # FWHM Recovery Check Parameters
    fwhm_recovery_threshold: float = 0.3  # Threshold for FWHM recovery check (default 0.3nm)
    fwhm_recovery_steps: int = 2  # Number of consecutive steps to check for recovery (default 2)
    
    # Additional metadata
    recipe_name: str = "Untitled"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert recipe to dictionary"""
        return {
            'recipe_name': self.recipe_name,
            'min_temp': self.min_temp,
            'max_temp': self.max_temp,
            'temp_increment': self.temp_increment,
            'wait_time_ms': self.wait_time_ms,
            'set_current_ma': self.set_current_ma,
            'use_current_at_rated_power': self.use_current_at_rated_power,
            'init_temp': self.init_temp,
            'center_wavelength': self.center_wavelength,
            'span': self.span,
            'sampling': self.sampling,
            'resolution': self.resolution,
            'sensitivity': self.sensitivity,
            'continuous_scan': self.continuous_scan,
            'fwhm_lower_limit': self.fwhm_lower_limit,
            'fwhm_upper_limit': self.fwhm_upper_limit,
            'fwhm_enable': self.fwhm_enable,
            'smsr_lower_limit': self.smsr_lower_limit,
            'smsr_upper_limit': self.smsr_upper_limit,
            'smsr_enable': self.smsr_enable,
            'delta_wl_per_deg_c_lower_limit': self.delta_wl_per_deg_c_lower_limit,
            'delta_wl_per_deg_c_upper_limit': self.delta_wl_per_deg_c_upper_limit,
            'delta_wl_per_deg_c_enable': self.delta_wl_per_deg_c_enable,
            'fwhm_recovery_threshold': self.fwhm_recovery_threshold,
            'fwhm_recovery_steps': self.fwhm_recovery_steps,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Recipe':
        """Create recipe from dictionary"""
        return cls(**data)
    
    def calculate_temperature_points(self, direction: str = 'COLD_TO_HOT') -> list:
        """
        Calculate temperature points based on recipe parameters
        
        Args:
            direction: 'COLD_TO_HOT' or 'HOT_TO_COLD'
        
        Returns:
            List of temperature points
        """
        if self.temp_increment <= 0:
            raise RecipeError("Temperature increment must be greater than 0")
        
        if self.min_temp >= self.max_temp:
            raise RecipeError("MIN temperature must be less than MAX temperature")
        
        points = []
        current = self.min_temp
        
        while current <= self.max_temp + 0.0001:  # Add small epsilon for floating point
            points.append(round(current, 3))
            current += self.temp_increment
        
        if direction.upper() == 'HOT_TO_COLD':
            points.reverse()
        
        return points
    
    def get_delay_seconds(self) -> float:
        """Get delay in seconds (convert from milliseconds)"""
        return self.wait_time_ms / 1000.0
    
    def get_current_amps(self) -> float:
        """Get current in Amps (convert from milliamps)"""
        return self.set_current_ma / 1000.0


def load_recipe(filepath: str) -> Recipe:
    """
    Load recipe from .ini file
    
    Args:
        filepath: Path to recipe file
    
    Returns:
        Recipe object
    """
    if not os.path.exists(filepath):
        raise RecipeError(f"Recipe file not found: {filepath}")
    
    config = configparser.ConfigParser()
    config.read(filepath)
    
    recipe_data = {
        'recipe_name': os.path.splitext(os.path.basename(filepath))[0]
    }
    
    # Control Parameters
    if 'Control Parameters' in config:
        cp = config['Control Parameters']
        recipe_data['min_temp'] = float(cp.get('MINTemp', 0.0))
        recipe_data['max_temp'] = float(cp.get('MAXTemp', 0.0))
        recipe_data['temp_increment'] = float(cp.get('INC', 0.0))
        recipe_data['wait_time_ms'] = float(cp.get('WAIT TIME', 0.0))
        recipe_data['set_current_ma'] = float(cp.get('Set Curr', 0.0))
        recipe_data['use_current_at_rated_power'] = cp.getboolean('Use I@Rated_P', False)
        recipe_data['init_temp'] = float(cp.get('Init Temp', 0.0))
    
    # Ando Parameters
    if 'Ando Parameters' in config:
        ap = config['Ando Parameters']
        recipe_data['center_wavelength'] = float(ap.get('Center WL', 785.0))
        recipe_data['span'] = float(ap.get('Span', 2.0))
        recipe_data['sampling'] = float(ap.get('Sampling', 0.0))  # Legacy - kept for backward compatibility
        recipe_data['resolution'] = float(ap.get('Resolution', ap.get('Sampling', 0.001)))  # Use Resolution if available, fallback to Sampling
        recipe_data['sensitivity'] = ap.get('Sensitivity', 'MID')
        recipe_data['continuous_scan'] = ap.getboolean('Continuous Scan', False)
    
    # Limits
    if 'Limits' in config:
        lim = config['Limits']
        recipe_data['fwhm_lower_limit'] = float(lim.get('FWHM_LL', 0.0))
        recipe_data['fwhm_upper_limit'] = float(lim.get('FWHM_UL', 0.0))
        recipe_data['fwhm_enable'] = lim.getboolean('FWHM_Enable', False)
        recipe_data['smsr_lower_limit'] = float(lim.get('SMSR_LL', 0.0))
        recipe_data['smsr_upper_limit'] = float(lim.get('SMSR_UL', 0.0))
        recipe_data['smsr_enable'] = lim.getboolean('SMSR_Enable', False)
        recipe_data['delta_wl_per_deg_c_lower_limit'] = float(lim.get('Delta WL per deg C_LL', 0.0))
        recipe_data['delta_wl_per_deg_c_upper_limit'] = float(lim.get('Delta WL per deg C_UL', 0.0))
        recipe_data['delta_wl_per_deg_c_enable'] = lim.getboolean('Delta WL per deg C_Enable', False)
        # FWHM Recovery Check Parameters
        recipe_data['fwhm_recovery_threshold'] = float(lim.get('FWHM_Recovery_Threshold', 0.3))
        recipe_data['fwhm_recovery_steps'] = int(lim.get('FWHM_Recovery_Steps', 2))
    
    return Recipe.from_dict(recipe_data)


def save_recipe(recipe: Recipe, filepath: str) -> None:
    """
    Save recipe to .ini file
    
    Args:
        recipe: Recipe object to save
        filepath: Path to save recipe file
    """
    config = configparser.ConfigParser()
    
    # Control Parameters
    config['Control Parameters'] = {
        'MINTemp': str(recipe.min_temp),
        'MAXTemp': str(recipe.max_temp),
        'INC': str(recipe.temp_increment),
        'WAIT TIME': str(recipe.wait_time_ms),
        'Set Curr': str(recipe.set_current_ma),
        'Use I@Rated_P': str(recipe.use_current_at_rated_power),
        'Init Temp': str(recipe.init_temp)
    }
    
    # Ando Parameters
    config['Ando Parameters'] = {
        'Center WL': str(recipe.center_wavelength),
        'Span': str(recipe.span),
        'Sampling': str(recipe.sampling),  # Legacy - kept for backward compatibility
        'Resolution': str(recipe.resolution),
        'Sensitivity': str(recipe.sensitivity),
        'Continuous Scan': str(recipe.continuous_scan)
    }
    
    # Limits
    config['Limits'] = {
        'FWHM_LL': str(recipe.fwhm_lower_limit),
        'FWHM_UL': str(recipe.fwhm_upper_limit),
        'FWHM_Enable': str(recipe.fwhm_enable),
        'SMSR_LL': str(recipe.smsr_lower_limit),
        'SMSR_UL': str(recipe.smsr_upper_limit),
        'SMSR_Enable': str(recipe.smsr_enable),
        'Delta WL per deg C_LL': str(recipe.delta_wl_per_deg_c_lower_limit),
        'Delta WL per deg C_UL': str(recipe.delta_wl_per_deg_c_upper_limit),
        'Delta WL per deg C_Enable': str(recipe.delta_wl_per_deg_c_enable),
        'FWHM_Recovery_Threshold': str(recipe.fwhm_recovery_threshold),
        'FWHM_Recovery_Steps': str(recipe.fwhm_recovery_steps)
    }
    
    # Ensure directory exists
    os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else '.', exist_ok=True)
    
    with open(filepath, 'w') as f:
        config.write(f)


def validate_recipe(recipe: Recipe) -> tuple[bool, str]:
    """
    Validate recipe parameters
    
    Returns:
        (is_valid, error_message)
    """
    if recipe.min_temp >= recipe.max_temp:
        return False, "MIN temperature must be less than MAX temperature"
    
    if recipe.temp_increment <= 0:
        return False, "Temperature increment must be greater than 0"
    
    if recipe.wait_time_ms < 0:
        return False, "Wait time cannot be negative"
    
    if recipe.set_current_ma < 0:
        return False, "Current cannot be negative"
    
    # Validate Ando parameters
    if not (500.0 <= recipe.center_wavelength <= 1400.0):
        return False, "Center wavelength must be between 500 and 1400 nm"
    
    if not (1.0 <= recipe.span <= 10.0):
        return False, "Span must be between 1 and 10 nm"
    
    if recipe.resolution < 0.001 or recipe.resolution > 2.0:
        return False, "Resolution must be between 0.001 and 2.0 nm"
    
    valid_sensitivity = ["NORMAL RANGE HOLD", "NORMAL RANGE AUTO", "MID", "HIGH 1", "HIGH 2", "HIGH 3"]
    if recipe.sensitivity not in valid_sensitivity:
        return False, f"Sensitivity must be one of: {', '.join(valid_sensitivity)}"
    
    return True, ""


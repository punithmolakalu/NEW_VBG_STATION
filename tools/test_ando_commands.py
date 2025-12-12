"""
Ando OSA Command Test Script
Tests all commands used in the codebase and saves results to file
"""

import sys
import os
import json
from datetime import datetime
from typing import Dict, List, Any
import traceback
from time import sleep

# Add project root to path
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from controllers.ando_controller import AndoController


class AndoCommandTester:
    """Test all Ando OSA commands"""
    
    def __init__(self, gpib_address: str = None, simulation_mode: bool = False):
        self.gpib_address = gpib_address
        self.simulation_mode = simulation_mode
        self.controller = None
        self.results = []
        self.summary = {
            'total_tests': 0,
            'passed': 0,
            'failed': 0,
            'errors': []
        }
    
    def connect(self) -> bool:
        """Connect to instrument"""
        print(f"\n{'='*60}")
        print(f"Connecting to Ando OSA...")
        print(f"GPIB Address: {self.gpib_address or 'Auto-detect'}")
        print(f"Simulation Mode: {self.simulation_mode}")
        print(f"{'='*60}\n")
        
        self.controller = AndoController(
            simulation_mode=self.simulation_mode,
            gpib_address=self.gpib_address
        )
        
        if self.controller.connect():
            print(f"✓ Connected successfully")
            if not self.simulation_mode and self.controller.device:
                print(f"  GPIB Address: {self.controller.device.current_address}")
            return True
        else:
            print(f"✗ Connection failed")
            return False
    
    def test_command(self, name: str, func, *args, **kwargs) -> Dict[str, Any]:
        """Test a single command"""
        self.summary['total_tests'] += 1
        result = {
            'command': name,
            'timestamp': datetime.now().isoformat(),
            'status': 'UNKNOWN',
            'args': str(args) if args else '',
            'kwargs': str(kwargs) if kwargs else '',
            'response': None,
            'error': None,
            'duration_ms': 0
        }
        
        try:
            import time
            start_time = time.time()
            
            print(f"Testing: {name}...", end=' ', flush=True)
            
            # Execute command
            response = func(*args, **kwargs)
            
            duration = (time.time() - start_time) * 1000
            result['duration_ms'] = round(duration, 2)
            
            # Handle different response types
            if isinstance(response, (int, float)):
                result['response'] = response
            elif isinstance(response, bool):
                result['response'] = response
            elif response is None:
                result['response'] = None
            else:
                result['response'] = str(response)[:200]  # Truncate long responses
            
            # Check if command succeeded
            if response is not None and response is not False:
                result['status'] = 'PASS'
                self.summary['passed'] += 1
                print(f"✓ PASS ({duration:.1f}ms)")
            else:
                result['status'] = 'FAIL'
                self.summary['failed'] += 1
                print(f"✗ FAIL ({duration:.1f}ms)")
                result['error'] = f"Command returned: {response}"
            
        except Exception as e:
            duration = (time.time() - start_time) * 1000 if 'start_time' in locals() else 0
            result['duration_ms'] = round(duration, 2)
            result['status'] = 'ERROR'
            result['error'] = str(e)
            result['traceback'] = traceback.format_exc()
            self.summary['failed'] += 1
            self.summary['errors'].append(f"{name}: {str(e)}")
            print(f"✗ ERROR: {str(e)}")
        
        self.results.append(result)
        return result
    
    def run_all_tests(self):
        """Run all command tests"""
        if not self.controller or not self.controller.connected:
            print("Error: Not connected to instrument")
            return
        
        print(f"\n{'='*60}")
        print(f"Running Ando OSA Command Tests")
        print(f"{'='*60}\n")
        
        # Configuration Commands
        print("\n--- Configuration Commands ---")
        self.test_command("get_center_wavelength", self.controller.get_center_wavelength)
        self.test_command("set_center_wavelength_1550nm", self.controller.set_center_wavelength, 1550.0)
        self.test_command("get_center_wavelength_after_set", self.controller.get_center_wavelength)
        
        self.test_command("get_span", self.controller.get_span)
        self.test_command("set_span_2nm", self.controller.set_span, 2.0)
        self.test_command("get_span_after_set", self.controller.get_span)
        
        self.test_command("get_resolution", self.controller.get_resolution)
        self.test_command("set_resolution_0.1nm", self.controller.set_resolution, 0.1)
        self.test_command("get_resolution_after_set", self.controller.get_resolution)
        
        # Sweep Configuration
        print("\n--- Sweep Configuration Commands ---")
        self.test_command("configure_sweep", self.controller.configure_sweep, 1550.0, 2.0, 0.1)
        self.test_command("set_repeat_mode_false", self.controller.set_repeat_mode, False)
        self.test_command("set_repeat_mode_true", self.controller.set_repeat_mode, True)
        self.test_command("set_repeat_mode_false_again", self.controller.set_repeat_mode, False)
        
        # Sweep Control
        print("\n--- Sweep Control Commands ---")
        self.test_command("trigger_sweep", self.controller.trigger_sweep)
        if not self.simulation_mode:
            print("  Waiting for sweep to complete...")
            sleep(2)  # Give sweep time to start
        self.test_command("wait_for_sweep_complete", self.controller.wait_for_sweep_complete, 30.0)
        
        # Measurement Commands
        print("\n--- Measurement Commands ---")
        self.test_command("read_fwhm", self.controller.read_fwhm)
        self.test_command("read_smsr", self.controller.read_smsr)
        self.test_command("read_peak_wavelength", self.controller.read_peak_wavelength)
        
        # Multiple reads to check consistency
        print("\n--- Consistency Tests (Multiple Reads) ---")
        for i in range(3):
            self.test_command(f"read_fwhm_consistency_{i+1}", self.controller.read_fwhm)
            sleep(0.5)
        
        # Direct Device Commands (if available)
        if not self.simulation_mode and self.controller.device:
            print("\n--- Direct Device Commands ---")
            try:
                # Test direct instrument queries
                if hasattr(self.controller.device, 'instrument'):
                    print("Testing direct GPIB queries...")
                    try:
                        center_wl = self.controller.device.instrument.query("CENTER:WL?")
                        self.results.append({
                            'command': 'direct_query_CENTER_WL',
                            'status': 'PASS',
                            'response': center_wl.strip(),
                            'timestamp': datetime.now().isoformat()
                        })
                        print(f"  ✓ CENTER:WL? = {center_wl.strip()}")
                    except Exception as e:
                        print(f"  ✗ CENTER:WL? failed: {e}")
                    
                    try:
                        span = self.controller.device.instrument.query("SPAN?")
                        self.results.append({
                            'command': 'direct_query_SPAN',
                            'status': 'PASS',
                            'response': span.strip(),
                            'timestamp': datetime.now().isoformat()
                        })
                        print(f"  ✓ SPAN? = {span.strip()}")
                    except Exception as e:
                        print(f"  ✗ SPAN? failed: {e}")
            except Exception as e:
                print(f"  Direct device commands not available: {e}")
        
        print(f"\n{'='*60}")
        print(f"Test Summary")
        print(f"{'='*60}")
        print(f"Total Tests: {self.summary['total_tests']}")
        if self.summary['total_tests'] > 0:
            print(f"Passed: {self.summary['passed']} ({self.summary['passed']/self.summary['total_tests']*100:.1f}%)")
            print(f"Failed: {self.summary['failed']} ({self.summary['failed']/self.summary['total_tests']*100:.1f}%)")
        if self.summary['errors']:
            print(f"\nErrors:")
            for error in self.summary['errors']:
                print(f"  - {error}")
    
    def save_results(self, filename: str = None):
        """Save test results to file"""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"ando_test_results_{timestamp}.json"
        
        output_dir = os.path.join(_project_root, 'test_results')
        os.makedirs(output_dir, exist_ok=True)
        filepath = os.path.join(output_dir, filename)
        
        report = {
            'instrument': 'Ando OSA',
            'gpib_address': self.gpib_address,
            'simulation_mode': self.simulation_mode,
            'test_date': datetime.now().isoformat(),
            'summary': self.summary,
            'results': self.results
        }
        
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\nResults saved to: {filepath}")
        return filepath
    
    def disconnect(self):
        """Disconnect from instrument"""
        if self.controller:
            self.controller.disconnect()
            print("\nDisconnected from Ando OSA")


def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Test Ando OSA commands')
    parser.add_argument('--gpib', type=str, help='GPIB address (e.g., GPIB0::1::INSTR)')
    parser.add_argument('--simulation', action='store_true', help='Use simulation mode')
    parser.add_argument('--output', type=str, help='Output filename')
    
    args = parser.parse_args()
    
    tester = AndoCommandTester(
        gpib_address=args.gpib,
        simulation_mode=args.simulation
    )
    
    try:
        if tester.connect():
            tester.run_all_tests()
            tester.save_results(args.output)
        else:
            print("Failed to connect. Exiting.")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
        traceback.print_exc()
        sys.exit(1)
    finally:
        tester.disconnect()


if __name__ == "__main__":
    main()


"""
Arroyo Command Test Script
Tests all commands used in the codebase and saves results to file
"""

import sys
import os
import json
from datetime import datetime
from typing import Dict, List, Any
import traceback
import serial.tools.list_ports

# Add project root to path
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from controllers.arroyo_controller import ArroyoController


class ArroyoCommandTester:
    """Test all Arroyo commands"""
    
    def __init__(self, port: str = None, simulation_mode: bool = False):
        self.port = port
        self.simulation_mode = simulation_mode
        self.controller = None
        self.results = []
        self.summary = {
            'total_tests': 0,
            'passed': 0,
            'failed': 0,
            'errors': []
        }
    
    def list_available_ports(self):
        """List all available serial ports"""
        print("\nAvailable COM ports:")
        ports = serial.tools.list_ports.comports()
        if not ports:
            print("  No COM ports found")
            return []
        
        port_list = []
        for port in ports:
            port_info = f"  {port.device}"
            if port.description:
                port_info += f" - {port.description}"
            if port.manufacturer:
                port_info += f" ({port.manufacturer})"
            print(port_info)
            port_list.append(port.device)
        
        return port_list
    
    def connect(self) -> bool:
        """Connect to instrument"""
        print(f"\n{'='*60}")
        print(f"Connecting to Arroyo...")
        print(f"Port: {self.port or 'Auto-detect'}")
        print(f"Simulation Mode: {self.simulation_mode}")
        print(f"{'='*60}\n")
        
        # List available ports if not in simulation mode
        if not self.simulation_mode:
            available_ports = self.list_available_ports()
            
            # Check if specified port exists
            if self.port:
                if self.port not in available_ports:
                    print(f"\n✗ ERROR: Port '{self.port}' not found!")
                    print(f"Available ports: {', '.join(available_ports) if available_ports else 'None'}")
                    print("\nPossible causes:")
                    print("  - Port name is incorrect")
                    print("  - Device is not connected")
                    print("  - Port is already in use by another application")
                    print("  - Driver not installed")
                    return False
        
        self.controller = ArroyoController(
            simulation_mode=self.simulation_mode,
            port=self.port
        )
        
        try:
            if self.controller.connect():
                print(f"✓ Connected successfully")
                if not self.simulation_mode:
                    print(f"  Device Port: {self.controller.device.port}")
                    print(f"  Device Type: {self.controller.device.device_type}")
                    print(f"  Device ID: {self.controller.device.idn_string}")
                return True
            else:
                print(f"✗ Connection failed")
                if not self.simulation_mode and self.port:
                    print(f"\nTroubleshooting:")
                    print(f"  1. Verify device is powered on")
                    print(f"  2. Check cable connection")
                    print(f"  3. Try a different COM port")
                    print(f"  4. Close other applications using the port")
                return False
        except Exception as e:
            print(f"✗ Connection error: {e}")
            if not self.simulation_mode:
                print(f"\nError details:")
                print(f"  {type(e).__name__}: {str(e)}")
                if self.port:
                    print(f"\nPort '{self.port}' may not exist or be accessible")
                    available_ports = self.list_available_ports()
                    if available_ports:
                        print(f"\nTry one of these available ports:")
                        for port in available_ports:
                            print(f"  python tools/test_arroyo_commands.py --port {port}")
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
            result['response'] = str(response) if response is not None else None
            
            # Check if command succeeded (response is not None or True)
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
        print(f"Running Arroyo Command Tests")
        print(f"{'='*60}\n")
        
        # TEC Temperature Commands
        print("\n--- TEC Temperature Commands ---")
        self.test_command("read_mode", self.controller.device.read_mode)
        self.test_command("set_mode_T", self.controller.device.set_mode, "T")
        self.test_command("read_temperature", self.controller.read_temperature)
        self.test_command("read_set_temperature", self.controller.read_set_temperature)
        self.test_command("set_tec_temperature_25C", self.controller.set_tec_temperature, 25.0)
        self.test_command("set_tec_temperature_30C", self.controller.set_tec_temperature, 30.0)
        self.test_command("read_temperature_after_set", self.controller.read_temperature)
        
        # Laser Current Commands
        print("\n--- Laser Current Commands ---")
        self.test_command("set_laser_current_0.1A", self.controller.set_laser_current, 0.1)
        self.test_command("read_laser_current", self.controller.read_laser_current)
        self.test_command("set_laser_current_0.2A", self.controller.set_laser_current, 0.2)
        self.test_command("read_laser_current_after_set", self.controller.read_laser_current)
        
        # Laser Power Commands
        print("\n--- Laser Power Commands ---")
        self.test_command("read_laser_power", self.controller.read_laser_power)
        
        # Output Control Commands
        print("\n--- Output Control Commands ---")
        self.test_command("read_output_status", self.controller.read_output)
        self.test_command("set_output_enable", self.controller.set_output, True)
        self.test_command("read_output_after_enable", self.controller.read_output)
        self.test_command("set_output_disable", self.controller.set_output, False)
        self.test_command("read_output_after_disable", self.controller.read_output)
        
        # Laser Output Commands
        print("\n--- Laser Output Commands ---")
        self.test_command("read_laser_output_status", self.controller.laser_read_output)
        self.test_command("set_laser_output_enable", self.controller.laser_set_output, True)
        self.test_command("read_laser_output_after_enable", self.controller.laser_read_output)
        self.test_command("set_laser_output_disable", self.controller.laser_set_output, False)
        self.test_command("read_laser_output_after_disable", self.controller.laser_read_output)
        
        # Limit Commands
        print("\n--- Limit Commands ---")
        self.test_command("set_max_temperature_50C", self.controller.set_max_temperature, 50.0)
        self.test_command("set_max_current_0.2A", self.controller.set_max_current, 0.2)
        
        # Status Read Commands (comprehensive)
        print("\n--- Status Read Commands ---")
        self.test_command("read_temperature_final", self.controller.read_temperature)
        self.test_command("read_set_temperature_final", self.controller.read_set_temperature)
        self.test_command("read_laser_current_final", self.controller.read_laser_current)
        self.test_command("read_laser_power_final", self.controller.read_laser_power)
        self.test_command("read_output_final", self.controller.read_output)
        self.test_command("read_laser_output_final", self.controller.laser_read_output)
        
        print(f"\n{'='*60}")
        print(f"Test Summary")
        print(f"{'='*60}")
        print(f"Total Tests: {self.summary['total_tests']}")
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
            filename = f"arroyo_test_results_{timestamp}.json"
        
        output_dir = os.path.join(_project_root, 'test_results')
        os.makedirs(output_dir, exist_ok=True)
        filepath = os.path.join(output_dir, filename)
        
        report = {
            'instrument': 'Arroyo',
            'port': self.port,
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
            print("\nDisconnected from Arroyo")


def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Test Arroyo commands')
    parser.add_argument('--port', type=str, help='Serial port (e.g., COM3)')
    parser.add_argument('--simulation', action='store_true', help='Use simulation mode')
    parser.add_argument('--output', type=str, help='Output filename')
    
    args = parser.parse_args()
    
    tester = ArroyoCommandTester(
        port=args.port,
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


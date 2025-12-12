"""
Arroyo Timeout-Critical Command Test Script
Tests only the commands that are called frequently and cause timeouts/slowdowns
Focuses on status update loop and test execution commands
"""

import sys
import os
import json
from datetime import datetime
from typing import Dict, List, Any
import traceback
import serial.tools.list_ports
import time

# Add project root to path
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from controllers.arroyo_controller import ArroyoController


class ArroyoTimeoutTester:
    """Test timeout-critical Arroyo commands"""
    
    def __init__(self, port: str = None, simulation_mode: bool = False):
        self.port = port
        self.simulation_mode = simulation_mode
        self.controller = None
        self.results = []
        self.summary = {
            'total_tests': 0,
            'passed': 0,
            'failed': 0,
            'errors': [],
            'total_time_ms': 0,
            'avg_time_ms': 0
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
                return False
        except Exception as e:
            print(f"✗ Connection error: {e}")
            return False
    
    def test_command_multiple(self, name: str, func, iterations: int = 10, *args, **kwargs) -> Dict[str, Any]:
        """Test a command multiple times to measure average and worst-case timing"""
        self.summary['total_tests'] += 1
        
        durations = []
        responses = []
        errors = []
        
        print(f"\nTesting: {name} ({iterations} iterations)...")
        
        for i in range(iterations):
            try:
                start_time = time.time()
                response = func(*args, **kwargs)
                duration = (time.time() - start_time) * 1000
                durations.append(duration)
                responses.append(response)
                
                if i == 0:
                    print(f"  Iteration {i+1}: {duration:.1f}ms - Response: {response}")
                elif i == iterations - 1:
                    print(f"  Iteration {i+1}: {duration:.1f}ms - Response: {response}")
                
            except Exception as e:
                duration = (time.time() - start_time) * 1000 if 'start_time' in locals() else 0
                durations.append(duration)
                errors.append(str(e))
                print(f"  Iteration {i+1}: ERROR - {str(e)}")
        
        # Calculate statistics
        if durations:
            avg_duration = sum(durations) / len(durations)
            min_duration = min(durations)
            max_duration = max(durations)
            
            result = {
                'command': name,
                'timestamp': datetime.now().isoformat(),
                'iterations': iterations,
                'status': 'PASS' if not errors else 'FAIL',
                'avg_duration_ms': round(avg_duration, 2),
                'min_duration_ms': round(min_duration, 2),
                'max_duration_ms': round(max_duration, 2),
                'total_duration_ms': round(sum(durations), 2),
                'durations': [round(d, 2) for d in durations],
                'errors': errors,
                'sample_responses': responses[:3] if responses else []
            }
            
            self.summary['total_time_ms'] += sum(durations)
            
            print(f"  Average: {avg_duration:.1f}ms | Min: {min_duration:.1f}ms | Max: {max_duration:.1f}ms")
            
            if not errors:
                self.summary['passed'] += 1
            else:
                self.summary['failed'] += 1
                self.summary['errors'].extend([f"{name}: {e}" for e in errors])
        else:
            result = {
                'command': name,
                'status': 'ERROR',
                'error': 'All iterations failed'
            }
            self.summary['failed'] += 1
        
        self.results.append(result)
        return result
    
    def run_timeout_tests(self):
        """Run tests on timeout-critical commands"""
        if not self.controller or not self.controller.connected:
            print("Error: Not connected to instrument")
            return
        
        print(f"\n{'='*60}")
        print(f"Testing Timeout-Critical Arroyo Commands")
        print(f"{'='*60}\n")
        print("These commands are called frequently and can cause slowdowns:")
        print("  1. Status update loop (every 1-2 seconds)")
        print("  2. Test execution commands")
        print()
        
        # STATUS UPDATE LOOP COMMANDS (called every 1-2 seconds)
        print("=" * 60)
        print("STATUS UPDATE LOOP COMMANDS")
        print("(Called every 1-2 seconds during normal operation)")
        print("=" * 60)
        
        self.test_command_multiple(
            "read_temperature",
            self.controller.read_temperature,
            iterations=20  # Test 20 times to simulate status updates
        )
        
        self.test_command_multiple(
            "read_laser_current",
            self.controller.read_laser_current,
            iterations=20
        )
        
        self.test_command_multiple(
            "read_laser_power",
            self.controller.read_laser_power,
            iterations=20
        )
        
        # TEST EXECUTION COMMANDS (called during test runs)
        print("\n" + "=" * 60)
        print("TEST EXECUTION COMMANDS")
        print("(Called during temperature sweep test execution)")
        print("=" * 60)
        
        self.test_command_multiple(
            "set_tec_temperature",
            self.controller.set_tec_temperature,
            iterations=5,
            25.0  # Set to 25°C
        )
        
        self.test_command_multiple(
            "read_temperature_after_set",
            self.controller.read_temperature,
            iterations=5
        )
        
        self.test_command_multiple(
            "set_laser_current",
            self.controller.set_laser_current,
            iterations=5,
            0.1  # Set to 0.1A
        )
        
        self.test_command_multiple(
            "read_laser_current_after_set",
            self.controller.read_laser_current,
            iterations=5
        )
        
        # Calculate average
        if self.summary['total_tests'] > 0:
            self.summary['avg_time_ms'] = self.summary['total_time_ms'] / self.summary['total_tests']
        
        # Print summary
        print(f"\n{'='*60}")
        print(f"Test Summary")
        print(f"{'='*60}")
        print(f"Total Commands Tested: {self.summary['total_tests']}")
        print(f"Passed: {self.summary['passed']}")
        print(f"Failed: {self.summary['failed']}")
        print(f"\nTiming Statistics:")
        print(f"  Total Time: {self.summary['total_time_ms']:.1f}ms ({self.summary['total_time_ms']/1000:.2f}s)")
        print(f"  Average per Command: {self.summary['avg_time_ms']:.1f}ms")
        
        # Status update loop impact
        status_commands = [r for r in self.results if 'read_temperature' in r['command'] or 
                          'read_laser_current' in r['command'] or 'read_laser_power' in r['command']]
        if status_commands:
            total_status_time = sum(r['total_duration_ms'] for r in status_commands)
            avg_status_time = sum(r['avg_duration_ms'] for r in status_commands) / len(status_commands)
            print(f"\nStatus Update Loop Impact:")
            print(f"  Average time per status update cycle: {avg_status_time:.1f}ms")
            print(f"  Total time for 20 status updates: {total_status_time:.1f}ms ({total_status_time/1000:.2f}s)")
            print(f"  At 1 second interval: {avg_status_time:.1f}ms overhead per second")
            print(f"  At 2 second interval: {avg_status_time/2:.1f}ms overhead per second")
        
        if self.summary['errors']:
            print(f"\nErrors:")
            for error in self.summary['errors']:
                print(f"  - {error}")
    
    def save_results(self, filename: str = None):
        """Save test results to file"""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"arroyo_timeout_test_{timestamp}.json"
        
        output_dir = os.path.join(_project_root, 'test_results')
        os.makedirs(output_dir, exist_ok=True)
        filepath = os.path.join(output_dir, filename)
        
        report = {
            'instrument': 'Arroyo',
            'test_type': 'timeout_critical_commands',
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
    
    parser = argparse.ArgumentParser(description='Test timeout-critical Arroyo commands')
    parser.add_argument('--port', type=str, help='Serial port (e.g., COM3)')
    parser.add_argument('--simulation', action='store_true', help='Use simulation mode')
    parser.add_argument('--output', type=str, help='Output filename')
    parser.add_argument('--list-ports', action='store_true', help='List available COM ports and exit')
    
    args = parser.parse_args()
    
    # List ports if requested
    if args.list_ports:
        tester = ArroyoTimeoutTester()
        tester.list_available_ports()
        return
    
    tester = ArroyoTimeoutTester(
        port=args.port,
        simulation_mode=args.simulation
    )
    
    try:
        if tester.connect():
            tester.run_timeout_tests()
            tester.save_results(args.output)
        else:
            print("\nFailed to connect. Exiting.")
            print("\nTip: Use --list-ports to see available COM ports")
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


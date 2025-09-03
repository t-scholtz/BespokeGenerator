#!/usr/bin/env python3
"""
Hardware Core Tester Script
This script runs comprehensive tests on hardware cores by:
1. Loading test programs and input data
2. Running RTL and netlist simulations
3. Comparing outputs with expected results
"""

import os
import sys
import shutil
import subprocess
import glob
from pathlib import Path
import argparse

class Colors:
    """ANSI color codes for terminal output"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

class TestResult:
    def __init__(self, test_name, test_case, passed, rtl_passed, net_passed, error_msg=""):
        self.test_name = test_name
        self.test_case = test_case
        self.passed = passed
        self.rtl_passed = rtl_passed
        self.net_passed = net_passed
        self.error_msg = error_msg

class HardwareTester:
    def __init__(self, core_vvp, net_vvp, bit_size, arch="msp430", core="openMSP430"):
        self.core_vvp = core_vvp
        self.net_vvp = net_vvp
        self.bit_size = int(bit_size)
        self.arch = arch
        self.core = core
        
        # Directory paths
        self.testbench_dir = Path("hw/testbench")
        self.testfiles_dir = Path("testFiles")
        self.output_dir = Path("output")
        self.test_data_dir = Path("testFiles/test_data")
        
        # File paths
        self.code_hex = self.testbench_dir / "code.hex"
        self.input_hex = self.testbench_dir / "input.hex"
        self.rtl_output_hex = self.output_dir / "rtl_output.hex"
        self.netlist_output_hex = self.output_dir / "netlist_output.hex"
        self.result_file = self.output_dir / "test_result.txt"
        
        self.results = []
        
    def print_header(self):
        """Print test session header"""
        print(f"\n{Colors.CYAN}{'='*60}{Colors.RESET}")
        print(f"{Colors.CYAN}{Colors.BOLD}Hardware Core Testing Framework{Colors.RESET}")
        print(f"{Colors.CYAN}{'='*60}{Colors.RESET}")
        print(f"Architecture: {Colors.YELLOW}{self.arch}{Colors.RESET}")
        print(f"Core: {Colors.YELLOW}{self.core}{Colors.RESET}")
        print(f"Bit Size: {Colors.YELLOW}{self.bit_size}-bit{Colors.RESET}")
        print(f"RTL Simulation: {Colors.BLUE}{self.core_vvp}{Colors.RESET}")
        print(f"Netlist Simulation: {Colors.BLUE}{self.net_vvp}{Colors.RESET}")
        print(f"{Colors.CYAN}{'='*60}{Colors.RESET}\n")
    
    def get_available_tests(self):
        """Get list of available test programs for the architecture"""
        comp_dir = self.testfiles_dir / self.arch / "comp"
        if not comp_dir.exists():
            print(f"{Colors.RED}Error: Compiled files directory not found: {comp_dir}{Colors.RESET}")
            return []
        
        hex_files = list(comp_dir.glob("*.hex"))
        test_names = [f.stem for f in hex_files]
        
        print(f"{Colors.MAGENTA}Available test programs:{Colors.RESET}")
        for test_name in test_names:
            print(f"  • {test_name}")
        print()
        
        return test_names
    
    def get_test_cases(self, test_name):
        """Get list of test cases for a specific test program"""
        test_dir = self.test_data_dir / f"tests_{self.bit_size}bit" / test_name
        if not test_dir.exists():
            return []
        
        test_cases = [d.name for d in test_dir.iterdir() if d.is_dir()]
        return sorted(test_cases)
    
    def copy_test_program(self, test_name):
        """Copy test program hex file to testbench directory"""
        source_hex = self.testfiles_dir / self.arch / "comp" / f"{test_name}.hex"
        
        if not source_hex.exists():
            raise FileNotFoundError(f"Test program not found: {source_hex}")
        
        shutil.copy2(source_hex, self.code_hex)
        print(f"  Loaded program: {Colors.BLUE}{test_name}.hex{Colors.RESET}")
    
    def copy_test_input(self, test_name, test_case):
        """Copy test input data to testbench directory"""
        input_file = self.test_data_dir / f"tests_{self.bit_size}bit" / test_name / test_case / "input.txt"
        
        if not input_file.exists():
            raise FileNotFoundError(f"Input file not found: {input_file}")
        
        # Convert input.txt to input.hex format if needed
        shutil.copy2(input_file, self.input_hex)
        print(f"  Loaded input: {Colors.BLUE}{test_case}/input.txt{Colors.RESET}")
    
    def run_simulation(self, sim_type, vvp_file, final_output_file):
        """Run a single simulation and rename output to final location"""
        print(f"  Running {Colors.YELLOW}{sim_type}{Colors.RESET} simulation...", end=" ")
        
        try:
            # Ensure output directory exists
            self.output_dir.mkdir(exist_ok=True)
            
            # Standard output file that both simulations produce
            standard_output = self.output_dir / "test_output.hex"
            
            # Remove previous output files if they exist
            if standard_output.exists():
                standard_output.unlink()
            if final_output_file.exists():
                final_output_file.unlink()
            
            # Run simulation
            result = subprocess.run(
                ["vvp", str(vvp_file)],
                cwd=".",
                capture_output=True,
                text=True,
                timeout=120
            )
            
            if result.returncode == 0:
                # Check if standard output file was created
                if standard_output.exists():
                    # Rename to the specific output file for this simulation type
                    shutil.move(str(standard_output), str(final_output_file))
                    print(f"{Colors.GREEN}✓{Colors.RESET}")
                    return True, ""
                else:
                    error_msg = f"Simulation completed but no output file created: {standard_output}"
                    print(f"{Colors.RED}✗{Colors.RESET}")
                    print(f"    {Colors.RED}{error_msg}{Colors.RESET}")
                    return False, error_msg
            else:
                error_msg = f"Simulation failed: {result.stderr.strip()}"
                print(f"{Colors.RED}✗{Colors.RESET}")
                print(f"    {Colors.RED}{error_msg}{Colors.RESET}")
                return False, error_msg
                
        except subprocess.TimeoutExpired:
            error_msg = "Simulation timed out (30s limit)"
            print(f"{Colors.RED}✗ TIMEOUT{Colors.RESET}")
            return False, error_msg
        except Exception as e:
            error_msg = f"Simulation error: {str(e)}"
            print(f"{Colors.RED}✗ ERROR{Colors.RESET}")
            return False, error_msg
    
    def compare_files(self, file1, file2, comparison_name):
        """Compare two files and return detailed difference information"""
        if not file1.exists():
            return False, f"{comparison_name} - First file not found: {file1}"
        
        if not file2.exists():
            return False, f"{comparison_name} - Second file not found: {file2}"
        
        try:
            # Read both files
            with open(file1, 'r') as f:
                content1 = f.read().strip()
            
            with open(file2, 'r') as f:
                content2 = f.read().strip()
            
            # Compare contents (case-insensitive)
            if content1.lower() == content2.lower():
                return True, ""
            else:
                # Line-by-line comparison for detailed error reporting
                lines1 = content1.splitlines()
                lines2 = content2.splitlines()
                max_lines = max(len(lines1), len(lines2))
                
                differences = []
                for i in range(max_lines):
                    line1 = lines1[i] if i < len(lines1) else "<missing>"
                    line2 = lines2[i] if i < len(lines2) else "<missing>"
                    
                    if line1.lower() != line2.lower():
                        differences.append(f"Line {i+1}: '{line1}' vs '{line2}'")
                
                # Limit to first 5 differences to avoid overwhelming output
                if len(differences) > 5:
                    diff_msg = "\n".join(differences[:5]) + f"\n... and {len(differences)-5} more differences"
                else:
                    diff_msg = "\n".join(differences)
                
                return False, f"{comparison_name} - {len(differences)} line(s) differ:\n{diff_msg}"
                
        except Exception as e:
            return False, f"{comparison_name} - Error comparing files: {str(e)}"

    def compare_output(self, test_name, test_case):
        """Compare RTL vs Expected and RTL vs Netlist (equivalence check)"""
        expected_file = self.test_data_dir / f"tests_{self.bit_size}bit" / test_name / test_case / "output.txt"
        
        # Test 1: Compare RTL output with expected (functional correctness)
        rtl_vs_expected, rtl_error = self.compare_files(self.rtl_output_hex, expected_file, "RTL vs Expected")
        
        # Test 2: Compare RTL output with Netlist output (synthesis equivalence)
        rtl_vs_net, equiv_error = self.compare_files(self.rtl_output_hex, self.netlist_output_hex, "RTL vs Netlist")
        
        return rtl_vs_expected, rtl_error, rtl_vs_net, equiv_error
    
    def run_test_case(self, test_name, test_case):
        """Run a complete test case (RTL + Netlist + Dual Comparison)"""
        print(f"\n{Colors.BOLD}Testing {test_name}/{test_case}:{Colors.RESET}")
        
        try:
            # Copy test input
            self.copy_test_input(test_name, test_case)
            
            # Run RTL simulation (output to rtl_output.hex)
            rtl_passed, rtl_error = self.run_simulation("RTL", self.core_vvp, self.rtl_output_hex)
            
            # Run Netlist simulation (output to netlist_output.hex)  
            net_passed, net_error = self.run_simulation("Netlist", self.net_vvp, self.netlist_output_hex)
            
            # Perform dual comparison if both simulations passed
            if rtl_passed and net_passed:
                rtl_correct, rtl_error_msg, rtl_net_equiv, equiv_error_msg = self.compare_output(test_name, test_case)
                
                # Report Test 1: RTL vs Expected (Functional Correctness)
                if rtl_correct:
                    print(f"  🎯 RTL Correctness: {Colors.GREEN}✓ PASS{Colors.RESET} - RTL matches expected behavior")
                else:
                    print(f"  🎯 RTL Correctness: {Colors.RED}✗ FAIL{Colors.RESET} - RTL differs from expected")
                    # Print detailed differences
                    for line in rtl_error_msg.split('\n')[1:]:  # Skip the header line
                        if line.strip():
                            print(f"      {Colors.RED}{line.strip()}{Colors.RESET}")
                
                # Report Test 2: RTL vs Netlist (Synthesis Equivalence)
                if rtl_net_equiv:
                    print(f"  ⚖️  RTL-Netlist Equiv: {Colors.GREEN}✓ PASS{Colors.RESET} - RTL and netlist are equivalent")
                else:
                    print(f"  ⚖️  RTL-Netlist Equiv: {Colors.YELLOW}⚠ FAIL{Colors.RESET} - Synthesis introduced differences")
                    # Print detailed differences
                    for line in equiv_error_msg.split('\n')[1:]:  # Skip the header line
                        if line.strip():
                            print(f"      {Colors.YELLOW}{line.strip()}{Colors.RESET}")
                
                # Overall test result
                overall_passed = rtl_correct and rtl_net_equiv
                
                if overall_passed:
                    print(f"  🏆 Overall Result: {Colors.GREEN}{Colors.BOLD}✓ COMPLETE PASS{Colors.RESET}")
                    error_msg = ""
                elif rtl_correct and not rtl_net_equiv:
                    print(f"  🏆 Overall Result: {Colors.YELLOW}{Colors.BOLD}⚠ PARTIAL PASS{Colors.RESET} - RTL correct but synthesis issue")
                    error_msg = f"Synthesis equivalence failed: {equiv_error_msg}"
                elif not rtl_correct and rtl_net_equiv:
                    print(f"  🏆 Overall Result: {Colors.RED}{Colors.BOLD}✗ FUNCTIONAL FAIL{Colors.RESET} - RTL incorrect but synthesis OK")
                    error_msg = f"RTL functional error: {rtl_error_msg}"
                else:
                    print(f"  🏆 Overall Result: {Colors.RED}{Colors.BOLD}✗ COMPLETE FAIL{Colors.RESET} - Both tests failed")
                    error_msg = f"RTL: {rtl_error_msg}; Synthesis: {equiv_error_msg}"
            else:
                overall_passed = False
                error_msg = f"Simulation failures - RTL: {rtl_error}, Netlist: {net_error}"
                print(f"  {Colors.RED}Cannot compare outputs due to simulation failures{Colors.RESET}")
                if not rtl_passed:
                    print(f"    {Colors.RED}RTL simulation failed: {rtl_error}{Colors.RESET}")
                if not net_passed:
                    print(f"    {Colors.RED}Netlist simulation failed: {net_error}{Colors.RESET}")
            
            # Store result
            result = TestResult(test_name, test_case, overall_passed, rtl_passed, net_passed, error_msg)
            self.results.append(result)
            
            return overall_passed
            
        except Exception as e:
            error_msg = f"Test setup error: {str(e)}"
            print(f"  {Colors.RED}Setup Error: {error_msg}{Colors.RESET}")
            result = TestResult(test_name, test_case, False, False, False, error_msg)
            self.results.append(result)
            return False
    
    def run_test_program(self, test_name):
        """Run all test cases for a specific test program"""
        print(f"\n{Colors.MAGENTA}{'─'*50}{Colors.RESET}")
        print(f"{Colors.MAGENTA}{Colors.BOLD}Testing Program: {test_name}{Colors.RESET}")
        print(f"{Colors.MAGENTA}{'─'*50}{Colors.RESET}")
        
        try:
            # Copy test program
            self.copy_test_program(test_name)
            
            # Get test cases
            test_cases = self.get_test_cases(test_name)
            
            if not test_cases:
                print(f"  {Colors.YELLOW}No test cases found for {test_name} ({self.bit_size}-bit){Colors.RESET}")
                return 0, 0
            
            print(f"  Found {len(test_cases)} test case(s): {', '.join(test_cases)}")
            
            passed_count = 0
            for test_case in test_cases:
                if self.run_test_case(test_name, test_case):
                    passed_count += 1
            
            return passed_count, len(test_cases)
            
        except Exception as e:
            print(f"  {Colors.RED}Program setup error: {str(e)}{Colors.RESET}")
            return 0, 0
    
    def print_summary(self):
        """Print test results summary"""
        print(f"\n{Colors.CYAN}{'='*60}{Colors.RESET}")
        print(f"{Colors.CYAN}{Colors.BOLD}TEST RESULTS SUMMARY{Colors.RESET}")
        print(f"{Colors.CYAN}{'='*60}{Colors.RESET}")
        
        total_tests = len(self.results)
        passed_tests = sum(1 for r in self.results if r.passed)
        failed_tests = total_tests - passed_tests
        
        print(f"Total Tests: {Colors.BOLD}{total_tests}{Colors.RESET}")
        print(f"Passed: {Colors.GREEN}{Colors.BOLD}{passed_tests}{Colors.RESET}")
        print(f"Failed: {Colors.RED}{Colors.BOLD}{failed_tests}{Colors.RESET}")
        
        if failed_tests > 0:
            print(f"\n{Colors.RED}{Colors.BOLD}FAILED TESTS:{Colors.RESET}")
            for result in self.results:
                if not result.passed:
                    rtl_status = "✓" if result.rtl_passed else "✗"
                    net_status = "✓" if result.net_passed else "✗"
                    print(f"  {Colors.RED}✗{Colors.RESET} {result.test_name}/{result.test_case} "
                          f"(RTL:{rtl_status} NET:{net_status})")
                    if result.error_msg:
                        print(f"    {Colors.RED}{result.error_msg[:80]}...{Colors.RESET}")
        
        success_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
        color = Colors.GREEN if success_rate == 100 else Colors.YELLOW if success_rate >= 80 else Colors.RED
        print(f"\nSuccess Rate: {color}{Colors.BOLD}{success_rate:.1f}%{Colors.RESET}")
        
        return failed_tests == 0
    
    def run_all_tests(self, test_filter=None):
        """Run all available tests"""
        self.print_header()
        
        # Get available test programs
        test_programs = self.get_available_tests()
        
        if not test_programs:
            print(f"{Colors.RED}No test programs found for {self.arch}{Colors.RESET}")
            return False
        
        # Filter test programs if specified
        if test_filter:
            test_programs = [t for t in test_programs if test_filter.lower() in t.lower()]
            if not test_programs:
                print(f"{Colors.RED}No test programs match filter: {test_filter}{Colors.RESET}")
                return False
        
        total_passed = 0
        total_tests = 0
        
        # Run each test program
        for test_program in test_programs:
            passed, count = self.run_test_program(test_program)
            total_passed += passed
            total_tests += count
        
        # Print summary
        success = self.print_summary()
        
        return success

def main():
    parser = argparse.ArgumentParser(description='Hardware Core Test Runner')
    parser.add_argument('core_vvp', help='Path to RTL simulation executable')
    parser.add_argument('net_vvp', help='Path to netlist simulation executable')
    parser.add_argument('bit_size', type=int, choices=[16, 32], help='Processor bit size')
    parser.add_argument('--arch', default='msp430', help='Architecture (default: msp430)')
    parser.add_argument('--core', default='openMSP430', help='Core name (default: openMSP430)')
    parser.add_argument('--filter', help='Filter test programs by name')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')
    
    args = parser.parse_args()
    
    # Validate input files
    if not Path(args.core_vvp).exists():
        print(f"{Colors.RED}Error: RTL simulation file not found: {args.core_vvp}{Colors.RESET}")
        sys.exit(1)
    
    if not Path(args.net_vvp).exists():
        print(f"{Colors.RED}Error: Netlist simulation file not found: {args.net_vvp}{Colors.RESET}")
        sys.exit(1)
    
    # Create tester and run tests
    tester = HardwareTester(args.core_vvp, args.net_vvp, args.bit_size, args.arch, args.core)
    
    try:
        success = tester.run_all_tests(args.filter)
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}Testing interrupted by user{Colors.RESET}")
        sys.exit(1)
    except Exception as e:
        print(f"\n{Colors.RED}Fatal error: {str(e)}{Colors.RESET}")
        sys.exit(1)

if __name__ == "__main__":
    main()
import os
import time
import sys
import csv
import shutil
from pathlib import Path

# Configuration
DIR = os.path.abspath("testFiles")
RESULTS_DIR = os.path.abspath("results")
GATE_COUNT_SCRIPT = "scripts/gate_count.py"
ORG_V = "hw/gateNetList/darkRisc_gate_netlist.v"
BASE_V = "hw/gateNetList/base.v"
BESPOKE_V = "hw/gateNetList/bespoke.v"

# Global variables
original_gate_count = 20046
failed_tests = {}
test_results = []

def setup_environment():
    # Clean
    os.system("make clean")
    
    # Make sure net list exists
    if not os.path.isfile(ORG_V):
        os.system("make hardware")
    
    # Clean results directory
    if os.path.exists(RESULTS_DIR):
        shutil.rmtree(RESULTS_DIR)
    os.makedirs(RESULTS_DIR)
    
    # Ensure output/data directory exists
    os.makedirs("output/data", exist_ok=True)
    
    # Get original gate count
    os.system(f"python3 {GATE_COUNT_SCRIPT} {ORG_V} > output/data/org_gate_count.txt")
    global original_gate_count
    original_gate_count = read_gate_count("output/data/org_gate_count.txt")
    print(f"Original gate count: {original_gate_count}")

def check_test_finished():
    result_file = "output/test_result.txt"
    if not os.path.exists(result_file):
        return False
    
    try:
        with open(result_file, 'r') as f:
            result = f.readline().strip()
            return "Finished" in result
    except:
        return False

def read_gate_count(path):
    try:
        with open(path, 'r') as f:
            line = f.readline().strip()
            if ':' in line:
                return int(line.split(":")[1].strip())
            else:
                return int(line.strip())
    except (FileNotFoundError, ValueError, IndexError) as e:
        print(f"Error reading gate count from {path}: {e}")
        return 0

def compare_outputs(cpu_output, bespoke_output):
    try:
        with open(cpu_output, 'r') as f1, open(bespoke_output, 'r') as f2:
            cpu_content = f1.read().strip()
            bespoke_content = f2.read().strip()
            return cpu_content == bespoke_content
    except FileNotFoundError:
        return False

def copy_output_files(result_dir, case_name, processor_type):
    """Copy output files (output.hex, memory_dump.hex, test_result.txt) to result directory."""
    files_to_copy = [
        ("output/output.hex", f"{case_name}_{processor_type}.txt"),
        ("output/memory_dump.hex", f"{case_name}_{processor_type}_memory_dump.hex"),
        ("output/test_result.txt", f"{case_name}_{processor_type}_test_result.txt")
    ]
    
    copied_files = {}
    for src, dst in files_to_copy:
        if os.path.exists(src):
            dst_path = os.path.join(result_dir, dst)
            shutil.copy2(src, dst_path)
            copied_files[src] = dst_path
    
    return copied_files

def run_single_test(test_name, test_dir):
    """Run a single test case."""
    base_name = test_name.split(".")[0]
    result_dir = os.path.join(RESULTS_DIR, base_name)
    os.system("rm -rf output/*")
    os.system("mkdir output/data")
    os.makedirs(result_dir, exist_ok=True)
    
    print(f"Running test: {test_name} | {time.ctime()}")
    
    # Copy original to base
    shutil.copy2(ORG_V, BASE_V)
    
    # Compile test source
    exit_code = os.system(f"make test SRC={test_dir}")
    if exit_code == 1:
        print(f"ERROR: Compilation failed: '{base_name}'.")
        failed_tests[base_name] = "Failed to compile"
        return None
    
    # Run code on netlist to generate waveform for gate activity
    os.system("make run_netlist")
    
    # Check if test finished
    if not check_test_finished():
        print(f"ERROR: Test '{base_name}' failed to finish running test.")
        failed_tests[base_name] = "Failed to finish execution"
        return None
    
    # Gen bespoke
    os.system("make bespoke")
    
    os.system(f"cp hw/gateNetList/bespoke.v {result_dir}/bespoke.v ")
    # Count gates in bespoke processor
    gate_count_file = os.path.join(result_dir, 'gatecount_v.txt')
    os.system(f"python3 {GATE_COUNT_SCRIPT} {BESPOKE_V} > {gate_count_file}")
    bespoke_gate_count = read_gate_count(gate_count_file)
    
    if bespoke_gate_count == 0:
        print(f"ERROR: Could not read bespoke gate count for {base_name}")
        failed_tests[base_name] = "Failed to count gates"
        return None
    
    # Calculate gate reduction percentage
    gate_reduction = ((original_gate_count - bespoke_gate_count) / original_gate_count) * 100
    
    # Run test cases
    tests_dir = os.path.join(test_dir, "tests")
    test_cases_passed = 0
    test_cases_total = 0
    
    if os.path.exists(tests_dir):
        test_cases = [f for f in os.listdir(tests_dir) if f.endswith('.txt')]
        test_cases_total = len(test_cases)
        
        for case in test_cases:
            case_path = os.path.join(tests_dir, case)
            # Remove .txt extension from case name for cleaner file naming
            case_name = case.replace('.txt', '')
            
            # Copy test input
            shutil.copy2(case_path, "hw/processor/input.hex")
            
            # Run on original CPU
            os.system("make run_netlist")
            cpu_files = copy_output_files(result_dir, case_name, "cpu")

             # Copy test input
            shutil.copy2(case_path, "hw/processor/input.hex")
            
            # Run on bespoke processor
            os.system("make run_bespoke")
            bespoke_files = copy_output_files(result_dir, case_name, "bespoke")
            
            # Compare outputs (using the main output files)
            cpu_output = cpu_files.get("output/output.hex")
            bespoke_output = bespoke_files.get("output/output.hex")
            
            if cpu_output and bespoke_output and compare_outputs(cpu_output, bespoke_output):
                test_cases_passed += 1
                print(f"  Test case {case_name}: PASSED")
            else:
                print(f"  Test case {case_name}: FAILED")
    
    # Clean intermediate files
    cleanup_files = [
        "output/source.hex", "output/source.o", "output/memory_dump.hex", 
        BESPOKE_V, "output/source.elf", "output/test_result.txt", "output/output.hex"
    ]
    for f in cleanup_files:
        if os.path.exists(f):
            os.remove(f)
    
    # Save test results
    result_data = {
        'test_name': base_name,
        'original_gates': original_gate_count,
        'bespoke_gates': bespoke_gate_count,
        'gate_reduction_percent': round(gate_reduction, 2),
        'test_cases_passed': test_cases_passed,
        'test_cases_total': test_cases_total,
        'all_tests_passed': test_cases_passed == test_cases_total
    }
    
    # Save individual test result
    result_file = os.path.join(result_dir, 'test_summary.txt')
    with open(result_file, 'w') as f:
        f.write(f"Test: {base_name}\n")
        f.write(f"Original gate count: {original_gate_count}\n")
        f.write(f"Bespoke gate count: {bespoke_gate_count}\n")
        f.write(f"Gate reduction: {gate_reduction:.2f}%\n")
        f.write(f"Test cases passed: {test_cases_passed}/{test_cases_total}\n")
        f.write(f"All tests passed: {test_cases_passed == test_cases_total}\n")
    
    return result_data

def run_tests():
    """Run all tests in the test directory."""
    if not os.path.exists(DIR):
        print(f"Test directory not found: {DIR}")
        return
    
    test_list = [d for d in os.listdir(DIR) if os.path.isdir(os.path.join(DIR, d))]
    print("#"*30)
    print(f"Running {len(test_list)} tests | {time.ctime()}")
    print("#"*30)
    for test in test_list:
        test_dir = os.path.join(DIR, test)
        result = run_single_test(test, test_dir)
        
        if result:
            test_results.append(result)
            print(f"Completed test: {test} - Gate reduction: {result['gate_reduction_percent']:.2f}%")
        else:
            print(f"Test {test} failed to complete")
    
    # Generate summary report
    generate_summary_report()

def generate_summary_report():
    """Generate a comprehensive summary report."""
    print(f"\n{'='*60}")
    print("TEST SUMMARY REPORT")
    print(f"{'='*60}")
    
    if not test_results:
        print("No tests completed successfully.")
        return
    
    # Console summary
    total_tests = len(test_results)
    passed_tests = sum(1 for r in test_results if r['all_tests_passed'])
    avg_reduction = sum(r['gate_reduction_percent'] for r in test_results) / total_tests
    
    print(f"Total tests run: {total_tests}")
    print(f"Tests with all cases passed: {passed_tests}/{total_tests}")
    print(f"Average gate reduction: {avg_reduction:.2f}%")
    
    # CSV report
    csv_file = os.path.join(RESULTS_DIR, 'summary_report.csv')
    with open(csv_file, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([
            'Test Name', 'Original Gates', 'Bespoke Gates', 'Gate Reduction %', 
            'Test Cases Passed', 'Test Cases Total', 'All Tests Passed'
        ])
        
        for result in test_results:
            writer.writerow([
                result['test_name'],
                result['original_gates'],
                result['bespoke_gates'],
                result['gate_reduction_percent'],
                result['test_cases_passed'],
                result['test_cases_total'],
                result['all_tests_passed']
            ])
    
    print(f"\nDetailed results saved to: {csv_file}")
    
    # Failed tests summary
    if failed_tests:
        print(f"\nFailed tests:")
        for test, reason in failed_tests.items():
            print(f"  {test}: {reason}")

def main():
    try:
        setup_environment()
        run_tests()
    except KeyboardInterrupt:
        print("\nTest execution interrupted by user.")
    except Exception as e:
        print(f"Error during test execution: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
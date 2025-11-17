import os
import time
import sys
import shutil
import snip
import traceback
import fuzzer

# Configuration
RESULTS_DIR = "bespoke_gen/results"
TEMP_DIR = "bespoke_gen/temp"
GATE_COUNT_SCRIPT = "scripts/gate_count.py"
INPUT_HEX_PATH = "hw/testbench/input.hex"
INPUT_FILE = "hw/testbench/input.hex"
BESPOKE_PROCESSORS_DIR = "hw/processors"
WAVEFORM = "output/waveform.vcd"

# Global variables
arch = "msp430"
core = "openMSP430"
net = f"hw/cores/{arch}/{core}/netlist/netlist.v"
base = f"hw/cores/{arch}/{core}/netlist/base.v"
saved = f"hw/cores/{arch}/{core}/netlist/saved.v"
bespoke = f"hw/cores/{arch}/{core}/netlist/bespoke.v"

original_gate_count = 15795
failed_tests = {}
test_results = []

def setup_environment():
    # Clean
    os.system("make clean")
    
    os.system(f"make core ARCH={arch} CORE={core}")
    os.system(f"make net ARCH={arch} CORE={core}")
    os.system(f"cp {net} {base}")
    
    # Clean results directory
    if os.path.exists(RESULTS_DIR):
        shutil.rmtree(RESULTS_DIR)
    os.makedirs(RESULTS_DIR)
    
    # Clean and create temp directory for waveforms
    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR)
    os.makedirs(TEMP_DIR)
    
    # Ensure output/data directory exists
    os.makedirs("output/data", exist_ok=True)
    
    # Delete input file, all input to be symbolic (xxxx)
    os.system(f"rm -rf {INPUT_FILE}")

def run_single_test(test, test_dir, split_files, source_dir):
    base_name = test.split(".")[0]
    result_dir = os.path.join(RESULTS_DIR, base_name)
    os.system("rm -rf output/*")
    os.system(f"rm -f {bespoke}")
    os.makedirs("output/data", exist_ok=True)
    os.makedirs(result_dir, exist_ok=True)
    
    print("#" * 30)
    print(f"Generating Bespoke for {test} | {len(split_files)} test to run | {time.ctime()}")
    print("#" * 30)
    
    count = 0
    # For each test we run on the original netlist to generate a vcd.
    for code in split_files:
        # Copy Test code into test bench
        print(f"Executing test: {code}")
        os.system(f"cp {code} hw/testbench/code.hex")
        # Run code on netlist to generate waveform for gate activity
        os.system(f"make netlist ARCH={arch} CORE={core}")
        count += 1
        # Copy waveform to temp directory
        os.system(f"cp {WAVEFORM} {TEMP_DIR}/{base_name}_{count}.vcd")
    
    # Combine the set of VCD files into a bespoke processor
    print(f"\nGenerating bespoke processor from {count} VCD files...")
    os.system(f"cp {net} {base}")
    processor = snip.NetlistProcessor()
    processor.core = core
    processor.arch = arch
    print(f"Core: {processor.core}")
    processor.parse_netlist(base)
    processor.parse_all_vcds(TEMP_DIR)
    processor.generate_optimized_netlist(base, bespoke)
    os.system(f"make clean_bespoke ARCH={arch} CORE={core}")
    
    # Save bespoke processor to results
    os.system(f"cp {bespoke} {result_dir}/{base_name}.v")
    print(f"Bespoke processor saved to: {result_dir}/{base_name}.v")
    
    # Get the source code file (original hex file)
    source_files = [f for f in os.listdir(source_dir) if f.endswith('.hex')]
    if not source_files:
        print(f"ERROR: No .hex source file found in {source_dir}")
        return None
    
    # Use the first source file (or you can specify which one)
    source_hex = os.path.join(source_dir, source_files[0])
    print(f"\nUsing source file for verification: {source_hex}")
    
    # Copy source code into testbench for testing
    os.system(f"cp {source_hex} hw/testbench/code.hex")
    
    print(f"\n{'='*60}")
    print(f"Running Fuzzer Comparison for {test}")
    print(f"{'='*60}")
    
    # Run fuzzer comparison using source to check if generated bespoke behaves as expected
    try:
        fuzz = fuzzer.FuzzerComparison(arch, core)
        fuzz.setup_directories()
        # Run comparison test on the source code
        result = fuzz.run_comparison(test_name=base_name, test_hex_path=source_hex)
        fuzz.generate_report(base_name)
        
        if result:
            # Check if the comparison was successful
            success_rate = result.get('match_rate', 0)
            matches = result.get('matches', 0)
            mismatches = result.get('mismatches', 0)
            
            print(f"\nComparison Results for {test}:")
            print(f"  Matches: {matches}")
            print(f"  Mismatches: {mismatches}")
            print(f"  Match Rate: {success_rate:.2f}%")
            
            # Consider test successful if match rate is 100%
            if success_rate == 100.0:
                print(f"✓ Test {test} PASSED - Bespoke processor is functionally correct")
                return {
                    'test_name': base_name,
                    'status': 'PASSED',
                    'match_rate': success_rate,
                    'matches': matches,
                    'mismatches': mismatches
                }
            else:
                print(f"✗ Test {test} FAILED - Bespoke processor has mismatches")
                failed_tests[base_name] = f"Match rate: {success_rate:.2f}%"
                return {
                    'test_name': base_name,
                    'status': 'FAILED',
                    'match_rate': success_rate,
                    'matches': matches,
                    'mismatches': mismatches
                }
        else:
            print(f"✗ Test {test} FAILED - Comparison did not complete")
            failed_tests[base_name] = "Comparison failed to complete"
            return None
            
    except Exception as e:
        print(f"ERROR during fuzzer comparison: {e}")
        traceback.print_exc()
        failed_tests[base_name] = f"Exception: {str(e)}"
        return None

def run_tests():
    """For each program dir we generate a bespoke processor"""
    DIR = f"bespoke_gen/testFiles/{arch}/"
    if not os.path.isdir(DIR):
        print(f"Error: Testfiles directory not found: {arch}")
        sys.exit(1)
    
    # Gather test directories
    test_list = [d for d in os.listdir(DIR) if os.path.isdir(os.path.join(DIR, d))]
    
    print("#" * 60)
    print(f"Running {len(test_list)} tests with multi run approach | {time.ctime()}")
    print("#" * 60)
    
    for test in test_list:
        test_dir = os.path.join(DIR, test)
        source_dir = os.path.join(test_dir, "source")
        split_dir = os.path.join(test_dir, "split")
        
        # Verify expected structure
        if not os.path.isdir(source_dir) or not os.path.isdir(split_dir):
            print(f"Skipping {test}: missing 'source' or 'split' directory")
            continue
        
        # Ensure there's at least one source file
        source_files = [f for f in os.listdir(source_dir) if os.path.isfile(os.path.join(source_dir, f))]
        if not source_files:
            print(f"Skipping {test}: no source files found")
            continue
        
        # Collect split files
        split_files = [os.path.join(split_dir, f) for f in os.listdir(split_dir) if f.endswith(".hex")]
        if not split_files:
            print(f"Skipping {test}: no split files found")
            continue
        
        # Run the single test
        result = run_single_test(test, test_dir, split_files, source_dir)
        
        if result:
            test_results.append(result)
        else:
            print(f"Test {test} failed")
    
    # Generate final summary
    generate_summary_report()

def generate_summary_report():
    """Generate a comprehensive summary report."""
    print(f"\n{'='*60}")
    print("BESPOKE GENERATION SUMMARY REPORT")
    print(f"{'='*60}")
    
    if not test_results:
        print("No tests completed successfully.")
        return
    
    # Console summary
    total_tests = len(test_results)
    passed_tests = sum(1 for r in test_results if r.get('status') == 'PASSED')
    failed_tests_count = sum(1 for r in test_results if r.get('status') == 'FAILED')
    avg_match_rate = sum(r.get('match_rate', 0) for r in test_results) / total_tests if total_tests > 0 else 0
    
    print(f"Architecture: {arch}")
    print(f"Core: {core}")
    print(f"\nTotal tests: {total_tests}")
    print(f"Passed: {passed_tests}")
    print(f"Failed: {failed_tests_count}")
    print(f"Average match rate: {avg_match_rate:.2f}%")
    
    # Per-test summary
    print(f"\nPer-test results:")
    for result in test_results:
        status_symbol = "✓" if result.get('status') == 'PASSED' else "✗"
        print(f"  {status_symbol} {result['test_name']}: {result.get('match_rate', 0):.2f}% match rate")
    
    # Failed tests summary
    if failed_tests:
        print(f"\nFailed tests details:")
        for test, reason in failed_tests.items():
            print(f"  {test}: {reason}")
    
    # Save summary to file
    summary_file = os.path.join(RESULTS_DIR, "overall_summary.txt")
    with open(summary_file, 'w') as f:
        f.write(f"Bespoke Generation Summary\n")
        f.write(f"{'='*60}\n")
        f.write(f"Timestamp: {time.ctime()}\n")
        f.write(f"Architecture: {arch}\n")
        f.write(f"Core: {core}\n\n")
        f.write(f"Total tests: {total_tests}\n")
        f.write(f"Passed: {passed_tests}\n")
        f.write(f"Failed: {failed_tests_count}\n")
        f.write(f"Average match rate: {avg_match_rate:.2f}%\n\n")
        
        f.write(f"Per-test results:\n")
        for result in test_results:
            f.write(f"  {result['test_name']}: {result.get('status', 'UNKNOWN')} ({result.get('match_rate', 0):.2f}%)\n")
        
        if failed_tests:
            f.write(f"\nFailed tests:\n")
            for test, reason in failed_tests.items():
                f.write(f"  {test}: {reason}\n")
    
    print(f"\nSummary saved to: {summary_file}")

def main():
    try:
        # Expect exactly 2 args: arch and CORE
        if len(sys.argv) < 3:
            print("Usage: python bespoke_gen.py <ARCH> <CORE>")
            sys.exit(1)
        
        global arch, core, net, base, saved, bespoke
        arch = sys.argv[1]
        core = sys.argv[2]
        net = f"hw/cores/{arch}/{core}/netlist/netlist.v"
        base = f"hw/cores/{arch}/{core}/netlist/base.v"
        saved = f"hw/cores/{arch}/{core}/netlist/saved.v"
        bespoke = f"hw/cores/{arch}/{core}/netlist/bespoke.v"
        
        # Validate that arch and CORE directories exist
        if not os.path.isdir(f"hw/cores/{arch}"):
            print(f"Error: ARCH directory not found: {arch}")
            sys.exit(1)
        
        if not os.path.isdir(f"hw/cores/{arch}/{core}"):
            print(f"Error: CORE directory not found: {core}")
            sys.exit(1)
        
        # If valid, proceed with environment setup and tests
        setup_environment()
        run_tests()
        
    except KeyboardInterrupt:
        print("\nTest execution interrupted by user.")
    except Exception as e:
        print(f"Error during test execution: {e}")
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
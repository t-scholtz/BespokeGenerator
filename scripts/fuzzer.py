import os
import sys
import csv
import shutil
import time
from pathlib import Path
import subprocess

# Configuration
FUZZER_DIR = "fuzzer"
INPUTS_DIR = os.path.join(FUZZER_DIR, "inputs")
OUTPUT_DIR = os.path.join(FUZZER_DIR, "output")
CORE_OUTPUT_DIR = os.path.join(OUTPUT_DIR, "core")
BESPOKE_OUTPUT_DIR = os.path.join(OUTPUT_DIR, "bespoke")
RESULTS_DIR = os.path.join(FUZZER_DIR, "results")
TEMP_DIR = os.path.join(FUZZER_DIR, "temp")
TEST_FILES_DIR = os.path.join(FUZZER_DIR, "testFiles")

# Hardware paths - will be set based on arch/core
INPUT_HEX_PATH = "hw/testbench/input.hex"
CODE_HEX_PATH = "hw/testbench/code.hex"
OUTPUT_HEX_PATH = "output/output.hex"
TEST_RESULT_PATH = "output/test_result.txt"

BITS = 32

class FuzzerComparison:
    def __init__(self, arch, core):
        self.arch = arch
        self.core = core
        self.net = f"hw/cores/{arch}/{core}/netlist/netlist.v"
        self.bespoke = f"hw/cores/{arch}/{core}/netlist/bespoke.v"
        self.results = {
            'matches': 0,
            'mismatches': 0,
            'core_failures': 0,
            'bespoke_failures': 0,
            'details': []
        }
        
    def setup_directories(self):
        """Create necessary directories."""
        for directory in [INPUTS_DIR, CORE_OUTPUT_DIR, BESPOKE_OUTPUT_DIR, 
                         RESULTS_DIR, TEMP_DIR]:
            os.makedirs(directory, exist_ok=True)
        print(f"Directories initialized in {FUZZER_DIR}")
    
    def generate_input_files(self, num_files=50):
        """Generate random input files for fuzzing."""
        import random
        
        print(f"Generating {num_files} input files...")
        for i in range(num_files):
            filepath = os.path.join(INPUTS_DIR, f"input_{i}.txt")
            with open(filepath, "w") as f:
                # Generate 400 random hex values
                for _ in range(300):
                    max_val = (1 << BITS) - 1
                    rand_float = random.random()
                    # Weight towards lower values
                    weighted_float = rand_float ** 4
                    weighted_value = int(weighted_float * max_val)
                    f.write(f"{weighted_value:0{BITS//4}X}\n")
        print(f"Generated {num_files} input files in {INPUTS_DIR}")
    
    def get_input_files(self):
        """Get all input files from inputs directory."""
        if not os.path.exists(INPUTS_DIR):
            return []
        return sorted([f for f in os.listdir(INPUTS_DIR) if f.endswith('.txt')])
    
    def check_test_finished(self):
        """Check if test execution completed successfully."""
        if not os.path.exists(TEST_RESULT_PATH):
            return False
        try:
            with open(TEST_RESULT_PATH, 'r') as f:
                result = f.readline().strip()
                return "trapped" in result.lower()
        except:
            return False
    
    def read_output_hex(self):
        """Read the output hex file."""
        if not os.path.exists(OUTPUT_HEX_PATH):
            return None
        try:
            with open(OUTPUT_HEX_PATH, 'r') as f:
                return f.read().strip()
        except:
            return None
    
    def run_on_implementation(self, test_hex, input_hex, is_bespoke=False):
        """Run test on either core netlist or bespoke processor."""
        impl_type = "bespoke" if is_bespoke else "core"
        
        # Clean output directory
        os.system("rm -rf output/*")
        os.makedirs("output/data", exist_ok=True)
        
        # Copy test code to testbench
        shutil.copy2(test_hex, CODE_HEX_PATH)
        
        # Copy input file
        shutil.copy2(input_hex, INPUT_HEX_PATH)
        
        # If bespoke, temporarily swap netlist
        original_net = None
        if is_bespoke:
            if not os.path.exists(self.bespoke):
                return None, "Bespoke processor not found"
            # Backup original netlist
            original_net = self.net + ".backup"
            shutil.copy2(self.net, original_net)
            shutil.copy2(self.bespoke, self.net)
        
        try:
            # Run netlist simulation
            result = subprocess.run(
                ["make", "netlist", f"ARCH={self.arch}", f"CORE={self.core}"],
                capture_output=True,
                text=True,
                timeout=60
            )
            
            # Restore original netlist if bespoke
            if is_bespoke and original_net:
                shutil.copy2(original_net, self.net)
                os.remove(original_net)
            
            # Check if test finished successfully
            if not self.check_test_finished():
                return None, f"{impl_type} test did not complete"
            
            # Read output
            output = self.read_output_hex()
            if output is None:
                return None, f"{impl_type} output file not found"
            
            return output, None
            
        except subprocess.TimeoutExpired:
            if is_bespoke and original_net:
                shutil.copy2(original_net, self.net)
                os.remove(original_net)
            return None, f"{impl_type} test timeout"
        except Exception as e:
            if is_bespoke and original_net:
                shutil.copy2(original_net, self.net)
                os.remove(original_net)
            return None, f"{impl_type} error: {str(e)}"
    
    def compare_outputs(self, core_output, bespoke_output):
        """Compare two output strings."""
        if core_output is None or bespoke_output is None:
            return False
        return core_output == bespoke_output
    
    def run_comparison(self, test_name, test_hex_path):
        """Run comparison test between core and bespoke implementations."""
        print(f"\n{'='*60}")
        print(f"Running comparison test: {test_name}")
        print(f"{'='*60}")
        
        # Get or generate input files
        input_files = self.get_input_files()
        if not input_files:
            print("No input files found. Generating...")
            self.generate_input_files()
            input_files = self.get_input_files()
        
        print(f"Found {len(input_files)} input files for fuzzing")
        
        # Run tests with each input
        for idx, input_file in enumerate(input_files):
            input_path = os.path.join(INPUTS_DIR, input_file)
            print(f"\n[{idx+1}/{len(input_files)}] Testing with {input_file}...")
            
            # Run on core netlist
            core_output, core_error = self.run_on_implementation(
                test_hex_path, input_path, is_bespoke=False
            )
            
            if core_error:
                print(f"  Core: FAILED - {core_error}")
                self.results['core_failures'] += 1
                self.results['details'].append({
                    'input': input_file,
                    'core_status': 'FAILED',
                    'core_error': core_error,
                    'bespoke_status': 'SKIPPED',
                    'match': False
                })
                continue
            
            # Save core output
            core_output_file = os.path.join(CORE_OUTPUT_DIR, f"{input_file.replace('.txt', '')}_output.hex")
            with open(core_output_file, 'w') as f:
                f.write(core_output)
            
            # Run on bespoke processor
            bespoke_output, bespoke_error = self.run_on_implementation(
                test_hex_path, input_path, is_bespoke=True
            )
            
            if bespoke_error:
                print(f"  Bespoke: FAILED - {bespoke_error}")
                self.results['bespoke_failures'] += 1
                self.results['details'].append({
                    'input': input_file,
                    'core_status': 'SUCCESS',
                    'core_output': core_output_file,
                    'bespoke_status': 'FAILED',
                    'bespoke_error': bespoke_error,
                    'match': False
                })
                continue
            
            # Save bespoke output
            bespoke_output_file = os.path.join(BESPOKE_OUTPUT_DIR, f"{input_file.replace('.txt', '')}_output.hex")
            with open(bespoke_output_file, 'w') as f:
                f.write(bespoke_output)
            
            # Compare outputs
            match = self.compare_outputs(core_output, bespoke_output)
            
            if match:
                print(f"  ✓ MATCH - Outputs identical")
                self.results['matches'] += 1
            else:
                print(f"  ✗ MISMATCH - Outputs differ!")
                self.results['mismatches'] += 1
            
            self.results['details'].append({
                'input': input_file,
                'core_status': 'SUCCESS',
                'core_output': core_output_file,
                'bespoke_status': 'SUCCESS',
                'bespoke_output': bespoke_output_file,
                'match': match
            })
    
    def generate_report(self, test_name):
        """Generate comparison report."""
        print(f"\n{'='*60}")
        print("COMPARISON REPORT")
        print(f"{'='*60}")
        
        total_tests = len(self.results['details'])
        successful_comparisons = self.results['matches'] + self.results['mismatches']
        
        print(f"Test: {test_name}")
        print(f"Total runs: {total_tests}")
        print(f"Successful comparisons: {successful_comparisons}")
        print(f"Core failures: {self.results['core_failures']}")
        print(f"Bespoke failures: {self.results['bespoke_failures']}")
        print(f"\nMatches: {self.results['matches']}")
        print(f"Mismatches: {self.results['mismatches']}")
        
        if successful_comparisons > 0:
            match_rate = (self.results['matches'] / successful_comparisons) * 100
            print(f"Match rate: {match_rate:.2f}%")
        
        # Save detailed CSV report
        csv_path = os.path.join(RESULTS_DIR, f"{test_name}_comparison.csv")
        with open(csv_path, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Input', 'Core Status', 'Bespoke Status', 'Match', 'Core Output', 'Bespoke Output', 'Error'])
            
            for detail in self.results['details']:
                writer.writerow([
                    detail['input'],
                    detail['core_status'],
                    detail['bespoke_status'],
                    'YES' if detail.get('match', False) else 'NO',
                    detail.get('core_output', ''),
                    detail.get('bespoke_output', ''),
                    detail.get('core_error', '') or detail.get('bespoke_error', '')
                ])
        
        print(f"\nDetailed report saved to: {csv_path}")
        
        # Save summary
        summary_path = os.path.join(RESULTS_DIR, f"{test_name}_summary.txt")
        with open(summary_path, 'w') as f:
            f.write(f"Comparison Test: {test_name}\n")
            f.write(f"Timestamp: {time.ctime()}\n\n")
            f.write(f"Total runs: {total_tests}\n")
            f.write(f"Successful comparisons: {successful_comparisons}\n")
            f.write(f"Core failures: {self.results['core_failures']}\n")
            f.write(f"Bespoke failures: {self.results['bespoke_failures']}\n\n")
            f.write(f"Matches: {self.results['matches']}\n")
            f.write(f"Mismatches: {self.results['mismatches']}\n")
            if successful_comparisons > 0:
                f.write(f"Match rate: {match_rate:.2f}%\n")


def main():
    if len(sys.argv) < 4:
        print("Usage: python fuzzer.py <ARCH> <CORE> <TEST>")
        print("Example: python fuzzer.py riscvim picorv32 test_source.hex")
        sys.exit(1)
    
    arch = sys.argv[1]
    core = sys.argv[2]
    test_hex = sys.argv[3]
    
    # Validate paths
    if not os.path.exists(test_hex):
        print(f"Error: Test file not found: {test_hex}")
        sys.exit(1)
    
    if not os.path.isdir(f"hw/cores/{arch}"):
        print(f"Error: Architecture directory not found: {arch}")
        sys.exit(1)
    
    if not os.path.isdir(f"hw/cores/{arch}/{core}"):
        print(f"Error: Core directory not found: {core}")
        sys.exit(1)
    
    # Extract test name
    test_name = Path(test_hex).stem
    
    # Run comparison
    fuzzer = FuzzerComparison(arch, core)
    fuzzer.setup_directories()
    fuzzer.run_comparison(test_name, test_hex)
    fuzzer.generate_report(test_name)

if __name__ == "__main__":
    main()
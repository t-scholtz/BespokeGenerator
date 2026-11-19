import os
import sys
import csv
import shutil
import time
import tempfile
import concurrent.futures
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

TIMEOUT = int(os.environ.get("FUZZER_TIMEOUT", 1800))  # seconds per sim; was 10000 (2.8 h per hung case)

# Number of (input file) comparisons to run concurrently.
# Override with the FUZZER_WORKERS env var if needed.
MAX_WORKERS = int(os.environ.get("FUZZER_WORKERS", os.cpu_count() or 8))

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
        os.system(f"rm -rf {CORE_OUTPUT_DIR} {BESPOKE_OUTPUT_DIR} {TEMP_DIR}")

        for directory in [INPUTS_DIR, CORE_OUTPUT_DIR, BESPOKE_OUTPUT_DIR,
                         RESULTS_DIR, TEMP_DIR]:
            os.makedirs(directory, exist_ok=True)
        print(f"Directories initialized in {FUZZER_DIR}")
    
    def generate_input_files(self, num_files=100):
        """Generate random input files for fuzzing."""
        import random
        
        print(f"Generating {num_files} input files...")
        for i in range(num_files):
            filepath = os.path.join(INPUTS_DIR, f"input_{i}.txt")
            with open(filepath, "w") as f:
                # Generate 400 random hex values
                for _ in range(500):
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
    
    def _ensure_binaries(self):
        """Compile the netlist and bespoke vvp binaries once so parallel
        comparison runs can invoke them directly instead of going through
        `make`, which would race on shared output/ paths."""
        subprocess.run(["make", "net", f"ARCH={self.arch}", f"CORE={self.core}"], check=False)
        subprocess.run(
            ["make", f"output/{self.core}_bespoke.vvp", f"ARCH={self.arch}", f"CORE={self.core}"],
            check=False,
        )
        self.net_vvp_abs = os.path.abspath(f"output/{self.core}_netlist.vvp")
        self.bespoke_vvp_abs = os.path.abspath(f"output/{self.core}_bespoke.vvp")

    def _run_case(self, vvp_abs, test_hex, input_hex, cmd_label):
        """Run one (test, input) case against a compiled vvp binary in an
        isolated scratch dir so it can safely run concurrently with other
        cases."""
        work_dir = tempfile.mkdtemp(prefix=f"{cmd_label}_", dir=TEMP_DIR)
        try:
            os.makedirs(os.path.join(work_dir, "hw", "testbench"), exist_ok=True)
            os.makedirs(os.path.join(work_dir, "output", "data"), exist_ok=True)
            shutil.copy2(test_hex, os.path.join(work_dir, "hw", "testbench", "code.hex"))
            shutil.copy2(input_hex, os.path.join(work_dir, "hw", "testbench", "input.hex"))

            # The compiled testbench always $dumpfile's to output/waveform.vcd
            # (see hw/testbench/testbench.v). The fuzzer only cares about
            # test_output.hex, and on large runs the vcd can balloon into the
            # tens of GB before this work_dir gets cleaned up. Symlink the
            # target to /dev/null so the dump is discarded as it's written
            # instead of filling disk and then being deleted.
            os.symlink("/dev/null", os.path.join(work_dir, "output", "waveform.vcd"))

            try:
                subprocess.run(
                    ["vvp", vvp_abs],
                    cwd=work_dir,
                    # Output is never read; testbench VERBOSE=2 prints ~100 MB/min,
                    # so capturing it let one hung sim eat tens of GB of RAM.
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=TIMEOUT,
                )
            except subprocess.TimeoutExpired:
                return None, f"{cmd_label} test timeout"

            result_path = os.path.join(work_dir, "output", "test_result.txt")
            if not os.path.exists(result_path):
                return None, f"{cmd_label} test did not complete"
            with open(result_path, 'r') as f:
                if "trapped" not in f.readline().strip().lower():
                    return None, f"{cmd_label} test did not complete"

            with open(os.path.join(work_dir, "output", "test_output.hex"), 'r') as f:
                output = f.readlines()
            return output, None

        except Exception as e:
            return None, f"{cmd_label} error: {str(e)}"
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    def _compare_one(self, test_hex_path, input_file):
        """Run core + bespoke for a single input file and compare. Runs in a
        worker thread; only returns data, no shared-state mutation."""
        input_path = os.path.join(INPUTS_DIR, input_file)
        base_name = input_file.replace('.txt', '')

        core_output, core_error = self._run_case(self.net_vvp_abs, test_hex_path, input_path, "netlist")
        if core_error:
            return {
                'input': input_file,
                'core_status': 'FAILED',
                'core_error': core_error,
                'bespoke_status': 'SKIPPED',
                'match': False,
            }

        core_output_file = os.path.join(CORE_OUTPUT_DIR, f"{base_name}_output.hex")
        with open(core_output_file, 'w') as f:
            f.write("".join(core_output))

        bespoke_output, bespoke_error = self._run_case(self.bespoke_vvp_abs, test_hex_path, input_path, "bespoke")
        if bespoke_error:
            return {
                'input': input_file,
                'core_status': 'SUCCESS',
                'core_output': core_output_file,
                'bespoke_status': 'FAILED',
                'bespoke_error': bespoke_error,
                'match': False,
            }

        bespoke_output_file = os.path.join(BESPOKE_OUTPUT_DIR, f"{base_name}_output.hex")
        with open(bespoke_output_file, 'w') as f:
            f.write("".join(bespoke_output))

        match = self.compare_outputs(core_output, bespoke_output)
        return {
            'input': input_file,
            'core_status': 'SUCCESS',
            'core_output': core_output_file,
            'bespoke_status': 'SUCCESS',
            'bespoke_output': bespoke_output_file,
            'match': match,
        }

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

        self._ensure_binaries()
        print(f"Running comparisons with {MAX_WORKERS} parallel workers")

        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {
                pool.submit(self._compare_one, test_hex_path, input_file): input_file
                for input_file in input_files
            }
            for done, future in enumerate(concurrent.futures.as_completed(futures), start=1):
                input_file = futures[future]
                detail = future.result()
                self.results['details'].append(detail)

                if detail['core_status'] == 'FAILED':
                    print(f"[{done}/{len(input_files)}] {input_file}: Core FAILED - {detail['core_error']}")
                    self.results['core_failures'] += 1
                elif detail['bespoke_status'] == 'FAILED':
                    print(f"[{done}/{len(input_files)}] {input_file}: Bespoke FAILED - {detail['bespoke_error']}")
                    self.results['bespoke_failures'] += 1
                elif detail['match']:
                    print(f"[{done}/{len(input_files)}] {input_file}: MATCH")
                    self.results['matches'] += 1
                else:
                    print(f"[{done}/{len(input_files)}] {input_file}: MISMATCH")
                    self.results['mismatches'] += 1

        # Keep report ordering stable/readable despite parallel completion order
        self.results['details'].sort(key=lambda d: d['input'])
    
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
        
        if total_tests > 0:
            match_rate = (self.results['matches'] / total_tests) * 100
            print(f"Match rate: {match_rate:.2f}%")
        else:
            match_rate = 0.0
            print("No runs to calculate match rate.")
        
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

        return match_rate


def main():
    if len(sys.argv) < 4:
        print("Usage: python fuzzer.py <ARCH> <CORE> <TEST>")
        print("Example: python fuzzer.py riscvim picorv32 fuzzer/testFiles/test_source.hex")
        sys.exit(1)
    
    arch = sys.argv[1]
    core = sys.argv[2]
    test_hex = sys.argv[3]
    
    # Validate paths
    if not os.path.isdir(f"hw/cores/{arch}/{core}"):
        print(f"Error: Core directory not found: {core}")
        sys.exit(1)
    
    if not os.path.isdir(f"hw/cores/{arch}"):
        print(f"Error: Architecture directory not found: {arch}")
        sys.exit(1)
    
    if not os.path.isdir(f"hw/cores/{arch}/{core}"):
        print(f"Error: Core directory not found: {core}")
        sys.exit(1)
    
    if not os.path.exists(f"hw/cores/{arch}/{core}/netlist/bespoke.v"):
        print(f"Error: bespoke netlist not found")
        sys.exit(1)

    # Extract test name
    test_name = Path(test_hex).stem
    # Run comparison
    fuzzer = FuzzerComparison(arch, core)
    fuzzer.setup_directories()
    #Problem located here 
    fuzzer.run_comparison(test_name, test_hex)
    ##############################################
    fuzzer.generate_report(test_name)

if __name__ == "__main__":
    main()
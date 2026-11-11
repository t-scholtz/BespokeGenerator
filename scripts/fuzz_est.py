import os
import time
import sys
import csv
import shutil
import re
import tempfile
import concurrent.futures
from pathlib import Path
import snip
import glob
import traceback
import subprocess
import random


# Configuration
DIR = "fuzz_bespoke_gen/tests"
RESULTS_DIR = "fuzz_bespoke_gen/results"
TEMP_DIR = "fuzz_bespoke_gen/temp"
GATE_COUNT_SCRIPT = "scripts/gate_count.py"
BESPOKE_V = "hw/gateNetList/bespoke.v"
INPUT_FILES = "fuzz_bespoke_gen/input"
BESPOKE_PROCESSORS_DIR = "hw/processors"
BITS = 32
TEST_NUM = 1000
PROGRESSION = True  # Choose if want intermediate steps produced into netlists
PROGRESSION_RATE = 50  # Generate bespoke every N inputs (1 = every input, 5 = every 5th input)

TIMEOUT = 10000  # Per-run vvp timeout, in seconds

# Number of fuzzing cases to run concurrently.
# Override with the FUZZ_EST_WORKERS env var if needed.
MAX_WORKERS = max(1, int(os.environ.get("FUZZ_EST_WORKERS", os.cpu_count() or 8)))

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
    
    # Get original gate count
    os.system(f"python3 {GATE_COUNT_SCRIPT} {net} > fuzz_bespoke_gen/temp/org_gate_count.txt")
    global original_gate_count
    original_gate_count = read_gate_count("fuzz_bespoke_gen/temp/org_gate_count.txt")
    print(f"Starting gate count: {original_gate_count}")
    print(f"Progression mode: {'Enabled' if PROGRESSION else 'Disabled'}")
    if PROGRESSION:
        print(f"Progression rate: Generate bespoke every {PROGRESSION_RATE} input(s)")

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

def get_bespoke_files():
    """Get all bespoke_*_vcds.v files in increasing order."""
    if not os.path.exists(BESPOKE_PROCESSORS_DIR):
        return []
    
    bespoke_files = []
    pattern = re.compile(r'bespoke_(\d+)_vcds\.v')
    
    for filename in os.listdir(BESPOKE_PROCESSORS_DIR):
        match = pattern.match(filename)
        if match:
            number = int(match.group(1))
            bespoke_files.append((number, filename))
    
    # Sort by the number in filename
    bespoke_files.sort(key=lambda x: x[0])
    return [filename for _, filename in bespoke_files]

def count_bespoke_gates():
    """Count gates for all bespoke_*_vcds.v files and save to CSV."""
    bespoke_files = get_bespoke_files()
    
    if not bespoke_files:
        print(f"No bespoke_*_vcds.v files found in {BESPOKE_PROCESSORS_DIR}")
        return []
    
    print(f"Found {len(bespoke_files)} bespoke processor files")
    
    bespoke_results = []
    
    for filename in bespoke_files:
        file_path = os.path.join(BESPOKE_PROCESSORS_DIR, filename)
        
        # Extract the number from filename for identification
        match = re.search(r'bespoke_(\d+)_vcds\.v', filename)
        if match:
            file_number = int(match.group(1))
        else:
            file_number = 0
        
        # Count gates in this bespoke file
        temp_gate_count_file = f"output/data/bespoke_{file_number}_gate_count.txt"
        os.system(f"python3 {GATE_COUNT_SCRIPT} {file_path} > {temp_gate_count_file}")
        
        gate_count = read_gate_count(temp_gate_count_file)
        
        if gate_count > 0:
            gate_reduction = ((original_gate_count - gate_count) / original_gate_count) * 100
            
            result = {
                'file_number': file_number,
                'filename': filename,
                'gate_count': gate_count,
                'original_gate_count': original_gate_count,
                'gate_reduction_percent': round(gate_reduction, 2)
            }
            
            bespoke_results.append(result)
            print(f"  {filename}: {gate_count} gates ({gate_reduction:.2f}% reduction)")
        else:
            print(f"  Error counting gates for {filename}")
        
        # Clean up temp file
        if os.path.exists(temp_gate_count_file):
            os.remove(temp_gate_count_file)
    
    # Save results to CSV
    if bespoke_results:
        csv_file = os.path.join(RESULTS_DIR, 'bespoke_gate_counts.csv')
        with open(csv_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'File Number', 'Filename', 'Gate Count', 'Original Gate Count', 'Gate Reduction %'
            ])
            
            for result in bespoke_results:
                writer.writerow([
                    result['file_number'],
                    result['filename'],
                    result['gate_count'],
                    result['original_gate_count'],
                    result['gate_reduction_percent']
                ])
        
        print(f"\nBespoke gate count results saved to: {csv_file}")
    
    return bespoke_results

def get_input_files(tests_dir):
    """Get all input files from the tests directory."""
    if not os.path.exists(tests_dir):
        return []
    
    input_files = [f for f in os.listdir(tests_dir) if f.endswith('.hex')]
    return input_files

def run_fuzz_case(vvp_abs, code_hex_path, input_path, test_base_name, input_file):
    """Run one input file against the compiled netlist vvp in an isolated
    scratch dir so it can run concurrently with other cases without racing
    on the shared hw/testbench/ and output/ paths."""
    work_dir = tempfile.mkdtemp(prefix="fuzz_", dir=TEMP_DIR)
    try:
        os.makedirs(os.path.join(work_dir, "hw", "testbench"), exist_ok=True)
        os.makedirs(os.path.join(work_dir, "output"), exist_ok=True)
        shutil.copy2(code_hex_path, os.path.join(work_dir, "hw", "testbench", "code.hex"))
        shutil.copy2(input_path, os.path.join(work_dir, "hw", "testbench", "input.hex"))

        try:
            subprocess.run(["vvp", vvp_abs], cwd=work_dir, capture_output=True,
                            text=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            return {"input_file": input_file, "success": False, "waveform_saved": False,
                    "error": "timeout"}

        result_path = os.path.join(work_dir, "output", "test_result.txt")
        finished = False
        if os.path.exists(result_path):
            with open(result_path, 'r') as f:
                finished = "trapped" in f.readline().strip()

        if not finished:
            return {"input_file": input_file, "success": False, "waveform_saved": False}

        waveform_saved = False
        waveform_src = os.path.join(work_dir, "output", "waveform.vcd")
        if os.path.exists(waveform_src):
            waveform_dst = os.path.join(
                TEMP_DIR, f"{test_base_name}_{input_file.replace('.txt', '')}.vcd")
            shutil.copy2(waveform_src, waveform_dst)
            waveform_saved = True

        return {"input_file": input_file, "success": True, "waveform_saved": waveform_saved}
    except Exception as e:
        return {"input_file": input_file, "success": False, "waveform_saved": False, "error": str(e)}
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

def run_single_test(test_name, test_dir):
    """Run a single test case with fuzzing approach."""
    base_name = test_name.split(".")[0]
    result_dir = os.path.join(RESULTS_DIR, base_name)
    bespoke_dir = os.path.join(result_dir, "bespokes")
    os.system("rm -rf output/*")
    os.makedirs("output/data", exist_ok=True)
    os.makedirs(result_dir, exist_ok=True)
    os.makedirs(bespoke_dir, exist_ok=True)
    
    print(f"Running test: {test_name} | {time.ctime()}")

    # Get input files for fuzzing
    input_files = get_input_files(INPUT_FILES)
    
    if not input_files:
        print(f"WARNING: No input files found in {INPUT_FILES}")
        print(f"Generating input")
        os.makedirs(INPUT_FILES, exist_ok=True)
        # Generate test files
        for i in range(TEST_NUM):
            filepath = os.path.join(INPUT_FILES, f"Test_{i}.hex")
            with open(filepath, "w") as f:
                for _ in range(500):
                    max_val = (1 << BITS) - 1
                    rand_float = random.random()
                    weighted_float = rand_float ** 4  # increase weighting for lower values
                    weighted_value = int(weighted_float * max_val)
                    f.write(f"{weighted_value:0{BITS//4}X}\n")
        input_files = get_input_files(INPUT_FILES)
        
    num_runs = len(input_files)
    print(f"  Found {num_runs} input files for fuzzing")

    # Compile the netlist vvp binary once so parallel runs can invoke it
    # directly instead of going through `make`, which would race on the
    # shared hw/testbench/ and output/ paths.
    subprocess.run(["make", "net", f"ARCH={arch}", f"CORE={core}"], check=True)
    net_vvp_abs = os.path.abspath(f"output/{core}_netlist.vvp")

    # `make clean_bespoke` (invoked later) lists output/waveform.vcd as a
    # prerequisite; each run now happens in its own isolated work dir, so
    # touch a placeholder here to satisfy that check.
    Path("output/waveform.vcd").touch()

    successful_runs = 0
    waveforms_saved = 0

    print(f"  Running fuzzing cases with {MAX_WORKERS} parallel workers")
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {
            pool.submit(run_fuzz_case, net_vvp_abs, test_dir,
                        os.path.join(INPUT_FILES, input_file), base_name, input_file): input_file
            for input_file in input_files
        }
        for done, future in enumerate(concurrent.futures.as_completed(futures), start=1):
            input_file = futures[future]
            result = future.result()
            if result["success"]:
                successful_runs += 1
                if result["waveform_saved"]:
                    waveforms_saved += 1
                print(f"    [{done}/{num_runs}] {input_file}: trapped")
            else:
                reason = result.get("error", "did not finish")
                print(f"    [{done}/{num_runs}] {input_file}: Warning: run failed ({reason})")
    
    if successful_runs == 0:
        print(f"ERROR: All runs failed for test '{base_name}'")
        failed_tests[base_name] = "All fuzzing runs failed"
        return None
    
    # Gen bespoke (only need to do this once since it's based on all the waveforms)
    print("Generating bespoke processors...")

    os.system(f"cp {net} {base}")
    os.system(f"cp {net} {saved}")
    print(f"cp {net} {base}")
    print(f"cp {net} {saved}")
    processor = snip.NetlistProcessor()
    processor.core = core
    processor.arch = arch
    print(processor.core)
    processor.parse_netlist(base)
    vcd_pattern = os.path.join("fuzz_bespoke_gen/temp", "*.vcd")
    vcd_files = glob.glob(vcd_pattern)
    if not vcd_files:
            raise FileNotFoundError(f"Could Not Find VCD Data")
    vcd_files.sort()

    processor.change_list = None

    gate_count = [["Version", "Gate Count"]] 
    gate_count.append(["0", original_gate_count])

    bespokes_generated = 0
    
    for i, vcd_file in enumerate(vcd_files):
        print(f"\n--- Processing VCD file {i+1}/{len(vcd_files)}: {os.path.basename(vcd_file)} ---")
        
        processor.reset_vcd_data()
        processor.parse_vcd(vcd_file)

        # Analyze wires for this VCD file
        change_list_for_this_vcd = processor.analyze_wires_single_vcd()
        processor.all_change_lists.append(change_list_for_this_vcd.copy())

        # Delete VCD file now that its data has been extracted
        os.remove(vcd_file)

        processor.change_list = processor.merge_change_lists(processor.change_list, change_list_for_this_vcd)
        
        # Determine if we should generate intermediate bespoke
        should_generate = False
        is_last_vcd = (i == len(vcd_files) - 1)
        
        if not PROGRESSION:
            # Only generate on the last VCD
            should_generate = is_last_vcd
        else:
            # Generate based on progression rate or if it's the last one
            should_generate = ((i + 1) % PROGRESSION_RATE == 0) or is_last_vcd
        
        if should_generate:
            print(f"  Generating bespoke processor (progression step {i+1})...")
            processor.generate_optimized_netlist(base, bespoke)
            
            # Generate optimized netlist using cumulative intersection results
            output_bespoke = os.path.join(bespoke_dir, f"bespoke_{i+1}.v")
            output_gateNum = os.path.join(bespoke_dir, f"gatecount_{i+1}.txt")
         
            subprocess.run(["make", "clean_bespoke", f"ARCH={arch}", f"CORE={core}"], check=True)
            subprocess.run(["mv", bespoke, output_bespoke], check=True)
            subprocess.run(["python3", "scripts/gate_count.py", output_bespoke], 
                          stdout=open(output_gateNum, "w"), check=True)

            try:
                with open(output_gateNum, 'r') as f:
                    first_line = f.readline().strip()
                    if "Total gates found:" in first_line:
                        gate_count_value = first_line.split(":")[1].strip()
                    else:
                        gate_count_value = "-1"
            except Exception as e:
                print(f"Failed to read {output_gateNum}: {e}")
                gate_count_value = "-1"

            gate_count.append([str(i+1), gate_count_value])
            bespokes_generated += 1
        else:
            print(f"  Skipping bespoke generation (progression rate: every {PROGRESSION_RATE} inputs)")

    # Write to CSV
    output_csv = os.path.join(result_dir, "gate_count.csv")
    with open(output_csv, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerows(gate_count)
        
    os.system("rm -rf fuzz_bespoke_gen/temp/*")
    # Clean intermediate files
    cleanup_files = [
        "output/source.hex", "output/memory_dump.hex", 
        BESPOKE_V, "output/source.elf", "output/test_result.txt", "output/output.hex",
        "output/waveform.vcd"
    ]
    for f in cleanup_files:
        if os.path.exists(f):
            os.remove(f)
    
    # Save test results
    result_data = {
        'test_name': base_name,
        'original_gates': original_gate_count,
        'fuzzing_runs_total': num_runs,
        'fuzzing_runs_successful': successful_runs,
        'waveforms_saved': waveforms_saved,
        'bespokes_generated': bespokes_generated,
        'success_rate': round((successful_runs / num_runs) * 100, 2),
    }
    
    # Save individual test result
    result_file = os.path.join(result_dir, 'test_summary.txt')
    with open(result_file, 'w') as f:
        f.write(f"Test: {base_name}\n")
        f.write(f"Original gate count: {original_gate_count}\n")
        f.write(f"Fuzzing runs: {successful_runs}/{num_runs} successful\n")
        f.write(f"Success rate: {result_data['success_rate']:.2f}%\n")
        f.write(f"Waveforms saved: {waveforms_saved}\n")
        f.write(f"Bespoke processors generated: {bespokes_generated}\n")
        f.write(f"Progression mode: {'Enabled' if PROGRESSION else 'Disabled'}\n")
        if PROGRESSION:
            f.write(f"Progression rate: Every {PROGRESSION_RATE} input(s)\n")
    
    return result_data

def run_tests():
    """Run all tests in the test directory."""
    if not os.path.exists(DIR):
        print(f"Test directory not found: {DIR}")
        return
    
    test_list = [d for d in os.listdir(DIR)]
    print("#"*30)
    print(f"Running {len(test_list)} tests with fuzzing approach | {time.ctime()}")
    print("#"*30)
    
    for test in test_list:
        test_dir = os.path.join(DIR, test)
        result = run_single_test(test, test_dir)
        
        if result:
            test_results.append(result)
        else:
            print(f"Test {test} failed to complete")
    
    # Generate summary report
    generate_summary_report()

def generate_summary_report():
    """Generate a comprehensive summary report."""
    print(f"\n{'='*60}")
    print("FUZZING TEST SUMMARY REPORT")
    print(f"{'='*60}")
    
    if not test_results:
        print("No tests completed successfully.")
        return
    
    # Console summary
    total_tests = len(test_results)
    total_runs = sum(r['fuzzing_runs_total'] for r in test_results)
    total_successful = sum(r['fuzzing_runs_successful'] for r in test_results)
    total_waveforms = sum(r['waveforms_saved'] for r in test_results)
    total_bespoke_processors = sum(r.get('bespokes_generated', 0) for r in test_results)
    avg_success_rate = sum(r['success_rate'] for r in test_results) / total_tests
    
    print(f"Total tests run: {total_tests}")
    print(f"Total fuzzing runs: {total_successful}/{total_runs} successful")
    print(f"Overall success rate: {(total_successful/total_runs)*100:.2f}%")
    print(f"Average test success rate: {avg_success_rate:.2f}%")
    print(f"Total waveforms saved: {total_waveforms}")
    print(f"Total bespoke processors generated: {total_bespoke_processors}")
    print(f"Progression mode: {'Enabled' if PROGRESSION else 'Disabled'}")
    if PROGRESSION:
        print(f"Progression rate: Every {PROGRESSION_RATE} input(s)")
    
    print(f"Waveforms saved to: {TEMP_DIR}")
    
    # Failed tests summary
    if failed_tests:
        print(f"\nFailed tests:")
        for test, reason in failed_tests.items():
            print(f"  {test}: {reason}")

def main():
    try:
        # Expect exactly 2 args: arch and CORE
        if len(sys.argv) < 3:
            print("Usage: python fuzz_test.py <ARCH> <CORE>")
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

        # Follow up Fuzz check for correctness


    except KeyboardInterrupt:
        print("\nTest execution interrupted by user.")
    except Exception as e:
        print(f"Error during test execution: {e}")
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
import os
import time
import sys
import csv
import shutil
import re
from pathlib import Path
import snip
import glob
import traceback
import subprocess
import random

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
    # Delete input file, all input to be simbolic (xxxx)
    os.system(f"rm -rf {INPUT_FILE}")

def run_single_test(test, test_dir, split_files):
    base_name = test.split(".")[0]
    result_dir = os.path.join(RESULTS_DIR, base_name)
    os.system("rm -rf output/*")
    os.makedirs("output/data", exist_ok=True)
    os.makedirs(result_dir, exist_ok=True)

    print("#" * 30)
    print(f"Generating Bespoke for {test} | {len(split_files)} test to run {time.ctime()}")
    print("#" * 30)

    count = 0
    # For each test we run on the orginal netlist to generate a vcd.
    for code in split_files:
        # Copy Test code into test bench
        os.system(f"cp {code} hw/testbench/code.hex")

        # Run code on netlist to generate waveform for gate activity
        os.system(f"make netlist ARCH={arch} CORE={core}")
        count+=1

        # Copy waveform to temp directory
        os.system(f"cp {WAVEFORM} {TEMP_DIR}/{base_name}_{count}.vcd")
    
    # Combine the set of VCD files into a bespoke processor

    os.system(f"cp {net} {base}")
    os.system(f"cp {net} {saved}")
    print(f"cp {net} {base}")
    print(f"cp {net} {saved}")
    processor = snip.NetlistProcessor()
    processor.core = core
    processor.arch = arch
    print(processor.core)
    processor.parse_netlist(base)
    processor.parse_all_vcds(TEMP_DIR)
    processor.generate_optimized_netlist(base,bespoke)

    os.system(f"make clean_bespoke ARCH={arch} CORE={core}")
    os.system(f"cp {bespoke} {result_dir}/{base_name}.v")
        
    # # Gen bespoke (only need to do this once since it's based on all the waveforms)
    # print("Generating bespoke processors...")

    

    # processor.change_list = None

    # gate_count = [["Version", "Gate Count"]] 
    # gate_count.append(["0", original_gate_count])

    # for i, vcd_file in enumerate(vcd_files):
    #     print(f"\n--- Processing VCD file {i+1}/{len(vcd_files)}: {os.path.basename(vcd_file)} ---")
        
    #     processor.reset_vcd_data()
    #     processor.parse_vcd(vcd_file)
        
    #     # Analyze wires for this VCD file
    #     change_list_for_this_vcd = processor.analyze_wires_single_vcd()
    #     processor.all_change_lists.append(change_list_for_this_vcd.copy())
        
    #     processor.change_list = processor.merge_change_lists(processor.change_list, change_list_for_this_vcd)
    #     processor.generate_optimized_netlist(base,bespoke)
        
    #     # Generate optimized netlist using cumulative intersection results
    #     output_bespoke = bespoke_dir + f"/bespoke_{i+1}.v"
    #     output_gateNum = bespoke_dir +f"/gatecount_{i+1}.txt"
     
    #     subprocess.run(["make", "clean_bespoke",f"ARCH={arch}", f"CORE={core}" ], check=True)
    #     subprocess.run(["mv", bespoke, output_bespoke], check=True)
    #     subprocess.run(["python3", "scripts/gate_count.py", output_bespoke], stdout=open(output_gateNum, "w"), check=True)

    #     try:
    #         with open(output_gateNum, 'r') as f:
    #             first_line = f.readline().strip()
    #             if "Total gates found:" in first_line:
    #                 gate_count_value = first_line.split(":")[1].strip()
    #             else:
    #                 gate_count_value = "-1"
    #     except Exception as e:
    #         print(f"Failed to read {output_gateNum}: {e}")
    #         gate_count_value = "-1"

    #     gate_count.append([str(i+1), gate_count_value])

    # # Write to CSV
    # output_csv = os.path.join(result_dir, "gate_count.csv")
    # with open(output_csv, 'w', newline='') as f:
    #     writer = csv.writer(f)
    #     writer.writerows(gate_count)
        
    # os.system("rm -rf fuzz_bespoke_gen/temp/*")
    # # Clean intermediate files
    # cleanup_files = [
    #     "output/source.hex", "output/source.o", "output/memory_dump.hex", 
    #     BESPOKE_V, "output/source.elf", "output/test_result.txt", "output/output.hex",
    #     "output/waveform.vcd"
    # ]
    # for f in cleanup_files:
    #     if os.path.exists(f):
    #         os.remove(f)
    
    # # Save test results
    # result_data = {
    #     'test_name': base_name,
    #     'original_gates': original_gate_count,
    #     'fuzzing_runs_total': num_runs,
    #     'fuzzing_runs_successful': successful_runs,
    #     'waveforms_saved': waveforms_saved,
    #     'success_rate': round((successful_runs / num_runs) * 100, 2),
    # }
    
    # # Save individual test result
    # result_file = os.path.join(result_dir, 'test_summary.txt')
    # with open(result_file, 'w') as f:
    #     f.write(f"Test: {base_name}\n")
    #     f.write(f"Original gate count: {original_gate_count}\n")
    #     f.write(f"Fuzzing runs: {successful_runs}/{num_runs} successful\n")
    #     f.write(f"Success rate: {result_data['success_rate']:.2f}%\n")
    #     f.write(f"Waveforms saved: {waveforms_saved}\n")
    # return result_data
    return "done"


def run_tests():
    """For each program dir we generate a bespoke process"""
    DIR = f"bespoke_gen/testFiles/{arch}/"

    if not os.path.isdir(DIR):
        print(f"Error: Testfiles directory not found: {arch}")
        sys.exit(1)

    # Gather test directories
    test_list = [d for d in os.listdir(DIR) if os.path.isdir(os.path.join(DIR, d))]
    print("#" * 30)
    print(f"Running {len(test_list)} tests with multi run approach | {time.ctime()}")
    print("#" * 30)

    test_results = []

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
        result = run_single_test(test, test_dir, split_files)
        if result:
            test_results.append(result)
        else:
            print(f"Test {test} failed to complete")


def main():
    try:
        # Expect exactly 2 args: arch and CORE
        if len(sys.argv) < 3:
            print("Usage: python fuzz_est.py <ARCH> <CORE>")
            sys.exit(1)
        global arch, core,net ,base, saved, bespoke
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


import os
import time
import sys
import shutil
import snip
import traceback
import fuzzer
import subprocess
import tempfile
import concurrent.futures
import glob
import json

# Configuration
RESULTS_DIR = os.environ.get("BESPOKE_RESULTS", "bespoke_gen/results")
TEMP_DIR = "bespoke_gen/temp"
GATE_COUNT_SCRIPT = "scripts/gate_count.py"
CLEAN_NETLIST_SCRIPT = "scripts/clean_netList.sh"
INPUT_HEX_PATH = "hw/testbench/input.hex"
INPUT_FILE = "hw/testbench/input.hex"
BESPOKE_PROCESSORS_DIR = "hw/processors"

# Number of split-file cases to run concurrently when generating waveforms.
# Override with the BESPOKE_WORKERS env var if needed.
MAX_WORKERS = int(os.environ.get("BESPOKE_WORKERS", os.cpu_count() or 4))

# Wall-clock limit (seconds) for one vector simulation. A vector whose patched
# code never reaches the trap (e.g. a forced branch that turns a loop endless)
# would otherwise run forever. Override with BESPOKE_SIM_TIMEOUT.
SIM_TIMEOUT = int(os.environ.get("BESPOKE_SIM_TIMEOUT", 1800))

# Global variables
arch = "msp430"
core = "openMSP430"
net = f"hw/cores/{arch}/{core}/netlist/netlist.v"
base = f"hw/cores/{arch}/{core}/netlist/base.v"
saved = f"hw/cores/{arch}/{core}/netlist/saved.v"
bespoke = f"hw/cores/{arch}/{core}/netlist/bespoke.v"
net_vvp = f"output/{core}_netlist.vvp"
target = "split" #name of folder of training tests

original_gate_count = 15795
failed_tests = {}
test_results = []

def get_gate_count(netlist_path):
    """Sanitize a netlist with clean_netList.sh and count its gates with
    gate_count.py. clean_netList.sh edits the file in place (strips escaped
    identifiers and $print debug blocks left by yosys' write_verilog), so
    callers should pass a throwaway copy rather than a live build file."""
    subprocess.run(["bash", CLEAN_NETLIST_SCRIPT, netlist_path], check=False)
    result = subprocess.run(
        ["python3", GATE_COUNT_SCRIPT, netlist_path],
        capture_output=True, text=True, check=False,
    )
    for line in result.stdout.splitlines():
        if line.startswith("Total gates found:"):
            try:
                return int(line.split(":", 1)[1].strip())
            except ValueError:
                break
    return 0

def resynthesize_bespoke(arch, core, bespoke_path):
    """Run the core's clean_netlist.ys yosys script to actually strip the
    dead gates that generate_optimized_netlist() only tied off/disconnected,
    then re-sanitize the yosys output with clean_netList.sh.

    This replicates the `make clean_bespoke` target directly instead of
    going through make, because that target depends on output/waveform.vcd
    (Makefile:99) which the parallel per-case runner in run_netlist_case()
    no longer produces at that path - make would fail with "No rule to
    make target", but since callers used to invoke it via os.system() with
    no return-code check, that failure was silently swallowed and the
    bespoke netlist never actually got resynthesized.
    """
    clean_netlist_ys = f"hw/cores/{arch}/{core}/buildFiles/clean_netlist.ys"
    clean_bespoke_path = f"hw/cores/{arch}/{core}/netlist/clean_bespoke.v"

    if os.path.exists(clean_bespoke_path):
        os.remove(clean_bespoke_path)

    yosys_result = subprocess.run(
        ["yosys", "-s", clean_netlist_ys],
        capture_output=True, text=True, check=False,
    )
    if yosys_result.returncode != 0 or not os.path.exists(clean_bespoke_path):
        print(f"ERROR: yosys resynthesis failed for {bespoke_path}")
        print(yosys_result.stdout[-2000:])
        print(yosys_result.stderr[-2000:])
        return False

    shutil.move(clean_bespoke_path, bespoke_path)
    subprocess.run(["bash", CLEAN_NETLIST_SCRIPT, bespoke_path], check=False)
    return True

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

    # Gate count of the unmodified netlist, used as the baseline for
    # per-test gate reduction percentages in the summary report.
    global original_gate_count
    original_netlist_copy = os.path.join(RESULTS_DIR, "original_netlist.v")
    shutil.copy(base, original_netlist_copy)
    original_gate_count = get_gate_count(original_netlist_copy)
    print(f"Original netlist gate count: {original_gate_count}")

    # Clean and create temp directory for waveforms
    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR)
    os.makedirs(TEMP_DIR)
    
    # Ensure output/data directory exists
    os.makedirs("output/data", exist_ok=True)
    
    # Delete input file, all input to be symbolic (xxxx)
    os.system(f"rm -rf {INPUT_FILE}")

def set_env_for_test():
    # Clean and create temp directory for waveforms
    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR)
    os.makedirs(TEMP_DIR)
    
    os.system("rm -rf output/*")

def run_netlist_case(code, base_name, count, net_vvp_abs):
    """Run one split-file case against the compiled netlist vvp and drop the
    resulting waveform into TEMP_DIR. Runs in its own scratch directory so it
    can safely execute concurrently with other cases (each vvp run reads
    hw/testbench/code.hex and writes output/waveform.vcd relative to its own
    working directory)."""
    work_dir = tempfile.mkdtemp(prefix=f"{base_name}_{count}_", dir=TEMP_DIR)
    try:
        os.makedirs(os.path.join(work_dir, "hw", "testbench"), exist_ok=True)
        os.makedirs(os.path.join(work_dir, "output"), exist_ok=True)
        shutil.copy(code, os.path.join(work_dir, "hw", "testbench", "code.hex"))

        # Send the (very verbose, VERBOSE=2) sim output to a file, not a pipe:
        # holding it in memory let one endless vector grow to tens of GB.
        sim_log = os.path.join(work_dir, "sim.log")
        try:
            with open(sim_log, "w") as log:
                subprocess.run(
                    ["vvp", net_vvp_abs],
                    cwd=work_dir,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=False,
                    timeout=SIM_TIMEOUT,
                )
        except subprocess.TimeoutExpired:
            print(f"WARNING: vector did not finish within {SIM_TIMEOUT}s, "
                  f"skipping its waveform: {code}")
            return False

        # Don't assume where VCD_FILE points (it's a hardcoded path in
        # testbench.v and can live anywhere under the sim cwd) - just find
        # whatever .vcd the run produced inside this case's work dir.
        vcd_matches = glob.glob(os.path.join(work_dir, "**", "*.vcd"), recursive=True)
        vcd_dst = os.path.join(TEMP_DIR, f"{base_name}_{count}.vcd")
        if vcd_matches:
            shutil.copy(vcd_matches[0], vcd_dst)
            return True
        print(f"WARNING: no waveform produced for {code}")
        with open(sim_log, "rb") as log:
            log.seek(0, os.SEEK_END)
            log.seek(max(0, log.tell() - 1500))
            print(log.read().decode(errors="replace"))
        return False
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

def run_single_test(test, test_dir, split_files, source_dir):
    base_name = test.split(".")[0]
    result_dir = os.path.join(RESULTS_DIR, base_name)
    set_env_for_test()
   
    os.system(f"rm -f {bespoke}")
    os.makedirs("output/data", exist_ok=True)
    os.makedirs(result_dir, exist_ok=True)
    os.system(f"rm -rf {INPUT_FILE}")
    
    print("#" * 30)
    print(f"Generating Bespoke for {test} | {len(split_files)} test to run | {time.ctime()}")
    print(f"Running cases with {MAX_WORKERS} parallel workers")
    print("#" * 30)

    # set_env_for_test() wipes output/*, which also removes the compiled
    # netlist vvp built in setup_environment(). Rebuild it before running
    # cases directly against it (this mirrors what `make netlist` used to
    # do implicitly on the first iteration of the old sequential loop).
    os.system(f"make net ARCH={arch} CORE={core}")
    net_vvp_abs = os.path.abspath(net_vvp)
    generation_start = time.time()

    # For each test we run on the original netlist to generate a vcd.
    # Each case runs in its own scratch dir so cases can execute in parallel.
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {
            pool.submit(run_netlist_case, code, base_name, i, net_vvp_abs): code
            for i, code in enumerate(split_files, start=1)
        }
        skipped_vectors = []
        for done, future in enumerate(concurrent.futures.as_completed(futures), start=1):
            code = futures[future]
            if not future.result():  # also re-raises any exception from the worker
                skipped_vectors.append(os.path.basename(code))
            print(f"Executed test {done}/{len(split_files)}: {code}")
    count = len(split_files) - len(skipped_vectors)
    if skipped_vectors:
        print(f"WARNING: {len(skipped_vectors)} vector(s) gave no waveform and were left out: "
              f"{', '.join(sorted(skipped_vectors))}")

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

    # Save the raw bespoke processor (dead gates tied off/disconnected but
    # still physically present) before the resynthesis step below
    # overwrites `bespoke` with the optimized version.
    raw_bespoke_path = os.path.join(result_dir, f"{base_name}_raw.v")
    os.system(f"cp {bespoke} {raw_bespoke_path}")

    resynth_ok = resynthesize_bespoke(arch, core, bespoke)

    generation_time = time.time() - generation_start
    print(f"Bespoke generation for {test} took {generation_time:.2f}s "
          f"({count} cases, {MAX_WORKERS} workers)")

    # Save the finalized bespoke processor (resynthesized by yosys, with
    # dead gates actually removed rather than just tied off).
    final_bespoke_path = os.path.join(result_dir, f"{base_name}.v")
    os.system(f"cp {bespoke} {final_bespoke_path}")
    print(f"Bespoke processor saved to: {final_bespoke_path}")
    print(f"Raw (pre-resynthesis) bespoke processor saved to: {raw_bespoke_path}")
    if not resynth_ok:
        print(f"WARNING: yosys resynthesis failed for {test} - "
              f"'{final_bespoke_path}' is actually the raw, non-optimized netlist")

    # Gate counts for both versions. clean_netList.sh + gate_count.py are
    # run on the results-dir copies so the live build files are untouched.
    raw_gate_count = get_gate_count(raw_bespoke_path)
    final_gate_count = get_gate_count(final_bespoke_path)
    gate_reduction_percent = (
        ((original_gate_count - final_gate_count) / original_gate_count) * 100
        if original_gate_count else 0.0
    )
    print(f"Raw bespoke gate count: {raw_gate_count}")
    print(f"Final bespoke gate count: {final_gate_count} "
          f"({gate_reduction_percent:.2f}% reduction vs original {original_gate_count})")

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
        fuzz.run_comparison(test_name=base_name, test_hex_path=source_hex)
        success_rate = fuzz.generate_report(base_name)
      
        # Consider test successful if match rate is 100%
        if success_rate == 100.0:
            print(f"✓ Test {test} PASSED - Bespoke processor is functionally correct")
            return {
                'test_name': base_name,
                'status': 'PASSED',
                'match_rate': success_rate,
                'generation_time_sec': generation_time,
                'raw_gate_count': raw_gate_count,
                'final_gate_count': final_gate_count,
                'gate_reduction_percent': gate_reduction_percent,
                'resynth_ok': resynth_ok,
                'skipped_vectors': sorted(skipped_vectors),
            }
        else:
            r = fuzz.results
            if r['core_failures']:
                why = f"original core did not finish {r['core_failures']} input(s)"
            elif r['bespoke_failures']:
                why = f"bespoke core did not finish {r['bespoke_failures']} input(s)"
            else:
                why = f"outputs differ on {r['mismatches']} input(s)"
            print(f"✗ Test {test} FAILED - {why}")
            failed_tests[base_name] = f"Match rate: {success_rate:.2f}%; {why}"
            return {
                'test_name': base_name,
                'status': 'FAILED',
                'reason': why,
                'match_rate': success_rate,
                'generation_time_sec': generation_time,
                'raw_gate_count': raw_gate_count,
                'final_gate_count': final_gate_count,
                'gate_reduction_percent': gate_reduction_percent,
                'resynth_ok': resynth_ok,
                'skipped_vectors': sorted(skipped_vectors),
            }

    except Exception as e:
        print(f"ERROR during fuzzer comparison: {e}")
        traceback.print_exc()
        failed_tests[base_name] = f"Exception: {str(e)}"
        return None

def run_tests():
    """For each program dir we generate a bespoke processor"""
    # BESPOKE_TESTFILES and BESPOKE_TARGETS let the top-level recast.py use the
    # vectors from BSG_Project directly and restrict a run to chosen targets.
    DIR = os.environ.get("BESPOKE_TESTFILES", f"bespoke_gen/testFiles/{arch}/")
    if not os.path.isdir(DIR):
        print(f"Error: Testfiles directory not found: {arch}")
        sys.exit(1)
    
    # Gather test directories
    test_list = sorted(d for d in os.listdir(DIR) if os.path.isdir(os.path.join(DIR, d)))
    only = [t for t in os.environ.get("BESPOKE_TARGETS", "").split(",") if t]
    if only:
        test_list = [t for t in test_list if t in only]
    
    print("#" * 60)
    print(f"Running {len(test_list)} tests with multi run approach | {time.ctime()}")
    print("#" * 60)
    
    for test in test_list:
        test_dir = os.path.join(DIR, test)
        source_dir = os.path.join(test_dir, "source")
        split_dir = os.path.join(test_dir, target)
        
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
            # Lets monitor.py show this verdict before the end-of-run summary exists.
            with open(os.path.join(RESULTS_DIR, result['test_name'], "result.json"), "w") as f:
                json.dump(result, f)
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
    avg_generation_time = sum(r.get('generation_time_sec', 0) for r in test_results) / total_tests if total_tests > 0 else 0
    avg_final_gate_count = sum(r.get('final_gate_count', 0) for r in test_results) / total_tests if total_tests > 0 else 0
    avg_gate_reduction = sum(r.get('gate_reduction_percent', 0) for r in test_results) / total_tests if total_tests > 0 else 0

    print(f"Architecture: {arch}")
    print(f"Core: {core}")
    print(f"\nTotal tests: {total_tests}")
    print(f"Passed: {passed_tests}")
    print(f"Failed: {failed_tests_count}")
    print(f"Average match rate: {avg_match_rate:.2f}%")
    print(f"Average generation time: {avg_generation_time:.2f}s")
    print(f"Original gate count: {original_gate_count}")
    print(f"Average final bespoke gate count: {avg_final_gate_count:.1f}")
    print(f"Average gate reduction: {avg_gate_reduction:.2f}%")

    # Per-test summary
    print(f"\nPer-test results:")
    for result in test_results:
        status_symbol = "✓" if result.get('status') == 'PASSED' else "✗"
        resynth_warning = "" if result.get('resynth_ok', True) else " [RESYNTH FAILED - final == raw]"
        print(f"  {status_symbol} {result['test_name']}: {result.get('match_rate', 0):.2f}% match rate, "
              f"generated in {result.get('generation_time_sec', 0):.2f}s, "
              f"gates raw/final: {result.get('raw_gate_count', 0)}/{result.get('final_gate_count', 0)} "
              f"({result.get('gate_reduction_percent', 0):.2f}% reduction){resynth_warning}")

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
        f.write(f"Average match rate: {avg_match_rate:.2f}%\n")
        f.write(f"Average generation time: {avg_generation_time:.2f}s\n")
        f.write(f"Original gate count: {original_gate_count}\n")
        f.write(f"Average final bespoke gate count: {avg_final_gate_count:.1f}\n")
        f.write(f"Average gate reduction: {avg_gate_reduction:.2f}%\n\n")

        f.write(f"Per-test results:\n")
        f.write("test_name,status,match_rate_percent,generation_time_sec,raw_gate_count,"
                 "final_gate_count,gate_reduction_percent,resynth_ok\n")
        for result in test_results:
            f.write(f"{result['test_name']},"
                     f"{result.get('status', 'UNKNOWN')},"
                     f"{result.get('match_rate', 0):.2f},"
                     f"{result.get('generation_time_sec', 0):.2f},"
                     f"{result.get('raw_gate_count', 0)},"
                     f"{result.get('final_gate_count', 0)},"
                     f"{result.get('gate_reduction_percent', 0):.2f},"
                     f"{result.get('resynth_ok', True)}\n")

        if failed_tests:
            f.write(f"\nFailed tests:\n")
            for test, reason in failed_tests.items():
                f.write(f"  {test}: {reason}\n")
    
    print(f"\nSummary saved to: {summary_file}")

def main():
    try:
        if len(sys.argv) < 3 :
            print("Usage: python bespoke_gen.py <ARCH> <CORE> <TARGET>")
            sys.exit(1)
        
        global arch, core, net, base, saved, bespoke, net_vvp, target
        arch = sys.argv[1]
        core = sys.argv[2]
        if sys.argv[3]:
            target = sys.argv[3]
        net = f"hw/cores/{arch}/{core}/netlist/netlist.v"
        base = f"hw/cores/{arch}/{core}/netlist/base.v"
        saved = f"hw/cores/{arch}/{core}/netlist/saved.v"
        bespoke = f"hw/cores/{arch}/{core}/netlist/bespoke.v"
        net_vvp = f"output/{core}_netlist.vvp"
        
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
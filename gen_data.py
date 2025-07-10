import os
import time
import sys

DIR = os.path.abspath("testFiles/test")
RESULTS_DIR = os.path.abspath("results")
GATE_COUNT_SCRIPT ="scripts/gate_count.py"
ORG_V = "hw/gateNetList/original.v"
BASE_V = "hw/gateNetList/base.v"
BESPOKE_V = "hw/gateNetList/bespoke.v"

original_gate_count = 20046
failed_tests = {}

os.environ["PATH"] = f"/root/.local/xPacks/@xpack-dev-tools/riscv-none-elf-gcc/14.2.0-3.1/.content/bin:{os.environ['PATH']}"

def setup_environment():
    os.system("make clean_results")
    os.system("make hardware")
    if os.path.exists(RESULTS_DIR):
        os.system(f"rm -rf {RESULTS_DIR}")
    os.makedirs(RESULTS_DIR)
    os.system(f"python3 {GATE_COUNT_SCRIPT} hw/gateNetList/original.v > output/data/org_gate_count.txt")
    global original_gate_count
    original_gate_count = read_gate_count("output/data/org_gate_count.txt")

def check_test_fin():
    result_file = "output/test_result.txt"
    if not os.path.exists(result_file):
        return False
    with open(result_file) as f:
        result = f.readline().strip()
        return "Finished" in result

def run_tests(iteration_num):
    test_list = os.listdir(DIR)
    print(f"Running {len(test_list)} tests | {time.ctime()}")
    for test in test_list:
        base_name = test.split(".")[0]
        result_dir = os.path.join(RESULTS_DIR, base_name)
        os.makedirs(result_dir, exist_ok=True)

        print(f"Running test: {test} | {time.ctime()}")
        os.system(f"cp {ORG_V} {BASE_V}")
        test_complete = True

        for i in range(iteration_num):
            os.system(f"make test SRC={os.path.join(DIR, test)}")
            os.system("make run")
            test_complete = check_test_fin()
            if not test_complete:
                print(f"ERROR: Test '{base_name}' failed to complete on run {i}, skipping.")
                failed_tests[base_name] = i
                break
            os.system("make snip")
            os.system(f"cp output/memory_dump.hex {result_dir}/memDump_v{i}.hex")
            os.system(f"cp output/observed_outputs.hex {result_dir}/output_v{i}.hex")
            os.system(f"cp {BESPOKE_V} {result_dir}/bespoke_v{i+1}.v")
            
            os.system(f"mv {BESPOKE_V} {BASE_V}")
            os.system(f"rm -f output/memory_dump.hex {BESPOKE_V}")

        if test_complete:
            os.system("make run")
            os.system(f"cp output/memory_dump.hex {result_dir}/memDump_v{iteration_num}.hex")
            os.system(f"cp output/observed_outputs.hex {result_dir}/output_v{iteration_num}.hex")

        # Clean intermediate
        for f in ["output/source.hex", "output/source.o", "output/memory_dump.hex", BESPOKE_V, "output/source.elf"]:
            if os.path.exists(f):
                os.remove(f)

def count_gates():
    for test in os.listdir(RESULTS_DIR):
        result_dir = os.path.join(RESULTS_DIR, test)
        if not os.path.isdir(result_dir):
            continue

        try:
            for file in sorted(os.listdir(result_dir)):
                if file.startswith("bespoke_v") and file.endswith(".v"):
                    ver = file.replace("bespoke_v", "").replace(".v", "")
                    os.system(f"python3 {GATE_COUNT_SCRIPT} {os.path.join(result_dir, file)} > {os.path.join(result_dir, f'gatecount_v{ver}.txt')}")
        except Exception as e:
            print(f"Gate count failed for {test}: {e}")

def read_gate_count(path):
    with open(path) as f:
        line = f.readline()
        return int(line.strip().split(":")[1])

def generate_summary(iteration_num):
    test_cases = [d for d in os.listdir(RESULTS_DIR) if os.path.isdir(os.path.join(RESULTS_DIR, d))]

    summary_path = os.path.join(RESULTS_DIR, "summary.csv")
    with open(summary_path, "w") as f:
        # Write header
        header = "TestName"
        for i in range(1, iteration_num + 1):
            header += f",v{i}_GateCount,v{i}_GateReduction,v{i}_OutputMatch,v{i}_MemoryMatch"
        f.write(f"{header}\n")

        # Write each test result
        for test in test_cases:
            result_dir = os.path.join(RESULTS_DIR, test)
            if test not in failed_tests:
                try:
                    ref_output = os.path.join(result_dir, "output_v0.hex")
                    ref_memdump = os.path.join(result_dir, "memDump_v0.hex")
                    row = test

                    for v in range(1, iteration_num + 1):
                        gate_path = os.path.join(result_dir, f"gatecount_v{v}.txt")
                        output_path = os.path.join(result_dir, f"output_v{v}.hex")
                        memdump_path = os.path.join(result_dir, f"memDump_v{v}.hex")

                        gate_v = read_gate_count(gate_path)
                        reduction = (1 - gate_v / original_gate_count) * 100 if original_gate_count else 0

                        output_match = os.system(f"diff {ref_output} {output_path} > /dev/null") == 0
                        memory_match = os.system(f"diff {ref_memdump} {memdump_path} > /dev/null") == 0

                        row += f",{gate_v},{reduction:.2f}%,{output_match},{memory_match}"

                    f.write(f"{row}\n")

                except Exception as e:
                    print(f"Error in summary for {test}: {e}")
            else:
                f.write(f"{test}, failed in interation {failed_tests[test]}\n")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python script.py <iteration_num>")
        sys.exit(1)

    try:
        iteration_num = int(sys.argv[1])
        if iteration_num < 1:
            raise ValueError
    except ValueError:
        print("Iteration number must be a positive integer.")
        sys.exit(1)

    setup_environment()
    run_tests(iteration_num)
    count_gates()
    generate_summary(iteration_num)

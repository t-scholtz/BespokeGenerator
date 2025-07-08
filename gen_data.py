import os
import time
import subprocess

DIR = "testFiles/usrInput/"
RESULTS_DIR = "results"
GATE_COUNT_SCRIPT = "scripts/gate_count.py"

# Ensure environment path
os.environ["PATH"] = f"/root/.local/xPacks/@xpack-dev-tools/riscv-none-elf-gcc/14.2.0-3.1/.content/bin:{os.environ['PATH']}"

def setup_environment():
    os.system("make clean")
    os.system("make hardware")
    if os.path.exists(RESULTS_DIR):
        os.system(f"rm -rf {RESULTS_DIR}")
    os.makedirs(RESULTS_DIR)

def run_tests():
    test_list = os.listdir(DIR)
    print(f"Running {len(test_list)} tests| {time.ctime()}")
    for test in test_list:
        base_name = test.split(".")[0]
        result_dir = os.path.join(RESULTS_DIR, base_name)
        os.makedirs(result_dir, exist_ok=True)

        print(f"Running test: {test} | {time.ctime()}")

        os.system(f"make test SRC={os.path.join(DIR, test)}")
        os.system("cp processor/picorv32_gatelevel.v processor/base.v")
        os.system("make bespoke")
        os.system(f"cp output/memory_dump.hex {result_dir}/memDump_orginal.hex")
        os.system(f"cp processor/bespoke.v {result_dir}/bespoke_v1.v")

        os.system("mv processor/bespoke.v processor/base.v")
        os.system("rm -f output/memory_dump.hex")
        os.system("rm -f processor/bespoke.v")
        os.system("make bespoke")
        os.system(f"cp output/memory_dump.hex {result_dir}/memDump_v1.hex")
        os.system(f"cp processor/bespoke.v {result_dir}/bespoke_v2.v")

        os.system("mv processor/bespoke.v processor/base.v")
        os.system("rm -f output/memory_dump.hex")
        os.system("rm -f processor/bespoke.v")
        os.system("make run")
        os.system(f"cp output/memory_dump.hex {result_dir}/memDump_v2.hex")

        # Clean up test-specific intermediate files
        os.system("rm -f output/source.hex")
        os.system("rm -f output/source.o")
        os.system("rm -f output/{base_name}.elf")

def count_gates():
    for test in os.listdir(RESULTS_DIR):
        result_dir = os.path.join(RESULTS_DIR, test)
        if not os.path.isdir(result_dir):
            continue

        try:
            os.system(f"python3 {GATE_COUNT_SCRIPT} processor/picorv32_gatelevel.v > {result_dir}/gatecount_orginal.txt")
            os.system(f"python3 {GATE_COUNT_SCRIPT} {result_dir}/bespoke_v1.v > {result_dir}/gatecount_v1.txt")
            os.system(f"python3 {GATE_COUNT_SCRIPT} {result_dir}/bespoke_v2.v > {result_dir}/gatecount_v2.txt")
        except Exception as e:
            print(f"Gate count failed for {test}: {e}")

def generate_summary():
    test_cases = [d for d in os.listdir(RESULTS_DIR) if os.path.isdir(os.path.join(RESULTS_DIR, d))]

    def read_gate_count(path):
        with open(path) as f:
            line = f.readline()
            return int(line.strip().split(":")[1])

    with open(os.path.join(RESULTS_DIR, "summary.csv"), "w") as f:
        f.write("TestName,v1 gate num,v1 gate reduction,v2 gate num,v2 gate reduction,v1 eqv behaviour,v2 eqv behaviour,\n")

        for test in test_cases:
            result_dir = os.path.join(RESULTS_DIR, test)
            try:
                gate_original = read_gate_count(os.path.join(result_dir, "gatecount_orginal.txt"))
                gate_v1 = read_gate_count(os.path.join(result_dir, "gatecount_v1.txt"))
                gate_v2 = read_gate_count(os.path.join(result_dir, "gatecount_v2.txt"))

                v1_pass = subprocess.run(
                    ['diff', os.path.join(result_dir, "memDump_orginal.hex"), os.path.join(result_dir, "memDump_v1.hex")],
                    stdout=subprocess.PIPE
                ).returncode == 0

                v2_pass = subprocess.run(
                    ['diff', os.path.join(result_dir, "memDump_orginal.hex"), os.path.join(result_dir, "memDump_v2.hex")],
                    stdout=subprocess.PIPE
                ).returncode == 0

                reduction_v1 = (1 - gate_v1 / gate_original) * 100 if gate_original else 0
                reduction_v2 = (1 - gate_v2 / gate_original) * 100 if gate_original else 0


                f.write(f"{test},{gate_v1},{reduction_v1:.2f}%,{gate_v2},{reduction_v2:.2f}%,{v1_pass},{v2_pass}\n")
            except Exception as e:
                print(f"Error in summary for {test}: {e}")

if __name__ == "__main__":
    setup_environment()
    run_tests()
    count_gates()
    generate_summary()

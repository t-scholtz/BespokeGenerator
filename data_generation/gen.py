import os
import subprocess

BASE_DIRS = ["tests_16bit", "tests_32bit"]
ROOT_LIB = "lib.c"  # single shared lib.c in project root

def clean_output(output_file, bits):
    """Normalize output.txt values to fixed width hex (no 0x)."""
    if not os.path.exists(output_file):
        return
    cleaned = []
    with open(output_file, "r") as f:
        for line in f:
            token = line.strip()
            if not token:
                continue
            if token.lower().startswith("0x"):
                token = token[2:]
            try:
                value = int(token, 16)
            except ValueError:
                continue
            mask = (1 << bits) - 1
            value &= mask
            fmt = f"{{:0{bits // 4}X}}"
            cleaned.append(fmt.format(value))
    with open(output_file, "w") as f:
        for val in cleaned:
            f.write(val + "\n")

def trim_input_with_log(case_dir):
    """Trim input.txt to only the number of inputs actually read."""
    log_file = os.path.join(case_dir, "input_count.log")
    input_file = os.path.join(case_dir, "input.txt")
    if not os.path.exists(log_file) or not os.path.exists(input_file):
        return 

    # Count how many reads happened = number of lines in log
    with open(log_file, "r") as f:
        used = sum(1 for _ in f)

    with open(input_file, "r") as f:
        lines = f.readlines()

    if len(lines) > used:
        with open(input_file, "w") as f:
            f.writelines(lines[:used])

    # cleanup log
    os.remove(log_file)

def build_and_run():
    for base in BASE_DIRS:
        bits = 16 if "16bit" in base else 32
        for test in os.listdir(base):
            test_path = os.path.join(base, test)
            if not os.path.isdir(test_path):
                continue

            for case in os.listdir(test_path):
                case_dir = os.path.join(test_path, case)
                if not os.path.isdir(case_dir):
                    continue

                print(f"==> Running {case_dir}")
                exe_path = os.path.join(case_dir, "test_prog")

                # Collect source files: root lib.c + *.c inside original test dir
                srcs = [ROOT_LIB]
                srcs += [
                    os.path.join(test, f)
                    for f in os.listdir(test)
                    if f.endswith(".c")
                ]

                # Prepare compile command with conditional defines
                compile_cmd = ["gcc", "-o", exe_path]
                
                # Add preprocessor definitions based on bit width
                if bits == 16:
                    compile_cmd.extend(["-DBITS_16", "-DBIT_WIDTH=16"])
                else:
                    compile_cmd.extend(["-DBITS_32", "-DBIT_WIDTH=32"])
                
                compile_cmd.extend(srcs)

                # Compile
                try:
                    subprocess.run(compile_cmd, check=True)
                except subprocess.CalledProcessError as e:
                    print(f"Compile failed in {test_path}: {e}")
                    continue

                # Run inside case dir
                try:
                    subprocess.run(["./test_prog"], cwd=case_dir, check=True)
                except subprocess.CalledProcessError as e:
                    print(f"Run failed in {case_dir}: {e}")
                    continue

                # Post-process output.txt
                out_file = os.path.join(case_dir, "output.txt")
                clean_output(out_file, bits)

                # Trim unused inputs based on log
                trim_input_with_log(case_dir)

                # Delete test_prog binary
                if os.path.exists(exe_path):
                    os.remove(exe_path)

if __name__ == "__main__":
    build_and_run()
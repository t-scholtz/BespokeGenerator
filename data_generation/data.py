import os
import random

# Directories with source code (tests)
TEST_DIRS = [
    "ALU", "BinSearch", "Div", "InSort", "intAVG",
    "Mult", "rle", "sha256", "Tea8", "tHold"
]

# Base paths for 16-bit and 32-bit tests
BASE_16 = "tests_16bit"
BASE_32 = "tests_32bit"

# Number of test cases and inputs per test
NUM_TESTS = 5
NUM_INPUTS = 1000

# Which test number should use incremental values (1, 2, or 3)
INCREMENTAL_TEST_NUM = 1  # Change this to whichever test number you want to use incremental values

# Make sure base dirs exist
for base in [BASE_16, BASE_32]:
    os.makedirs(base, exist_ok=True)

# Function to generate weighted random hex values (favors lower values) - now using cubic by default
def gen_hex_weighted(bits):
    max_val = (1 << bits) - 1
    # Generate random float 0-1, cube it to weight heavily toward 0, then scale
    rand_float = random.random()
    weighted_float = rand_float ** 3  # Cube it for strong weighting toward lower values
    weighted_value = int(weighted_float * max_val)
    return f"{weighted_value:0{bits//4}X}"

# Function to generate regular random hex values (for comparison)
def gen_hex(bits):
    max_val = (1 << bits) - 1
    return f"{random.randint(0, max_val):0{bits//4}X}"

# Function to generate incremental hex values
def gen_hex_incremental(bits, start_value):
    max_val = (1 << bits) - 1
    # Wrap around if we exceed max value
    value = start_value % (max_val + 1)
    return f"{value:0{bits//4}X}"

# Function to generate different weighted distributions
def gen_hex_ultra_weighted(bits):
    """Extremely heavily weighted toward lower values using 5th power"""
    max_val = (1 << bits) - 1
    rand_float = random.random()
    weighted_float = rand_float ** 5  # 5th power for extreme weighting
    weighted_value = int(weighted_float * max_val)
    return f"{weighted_value:0{bits//4}X}"

def gen_hex_first_half_only(bits):
    """Only generate values in the first half of the range (guarantees leading zeros for most values)"""
    max_val = (1 << bits) - 1
    half_max = max_val // 2
    # Use uniform distribution within the first half
    weighted_value = random.randint(0, half_max)
    return f"{weighted_value:0{bits//4}X}"

def gen_hex_cubic_weighted(bits):
    """Even more heavily weighted toward lower values using cubic function"""
    max_val = (1 << bits) - 1
    rand_float = random.random()
    weighted_float = rand_float ** 3  # Cube it for stronger weighting
    weighted_value = int(weighted_float * max_val)
    return f"{weighted_value:0{bits//4}X}"

def gen_hex_sqrt_weighted(bits):
    """Less heavily weighted toward lower values using square root"""
    max_val = (1 << bits) - 1
    rand_float = random.random()
    weighted_float = rand_float ** 0.5  # Square root for gentler weighting
    weighted_value = int(weighted_float * max_val)
    return f"{weighted_value:0{bits//4}X}"

# Function to populate test directories
def make_tests(base, bits):
    for test in TEST_DIRS:
        test_base = os.path.join(base, test)
        os.makedirs(test_base, exist_ok=True)

        for t in range(1, NUM_TESTS + 1):
            case_dir = os.path.join(test_base, f"test{t}")
            os.makedirs(case_dir, exist_ok=True)

            input_path = os.path.join(case_dir, "input.txt")
            output_path = os.path.join(case_dir, "output.txt")

            with open(input_path, "w") as f:
                if t == INCREMENTAL_TEST_NUM:
                    # Use incremental values starting from 1
                    for i in range(NUM_INPUTS):
                        f.write(gen_hex_incremental(bits, i + 1) + "\n")
                elif t == 2:
                    # Use first-half-only values (guarantees leading zeros)
                    for _ in range(NUM_INPUTS):
                        f.write(gen_hex_first_half_only(bits) + "\n")
                elif t == 3:
                    # Use weighted random values (cubed weighting - strong bias)
                    for _ in range(NUM_INPUTS):
                        f.write(gen_hex_weighted(bits) + "\n")
                elif t == 4:
                    # Use ultra-weighted random values (5th power - extreme bias)
                    for _ in range(NUM_INPUTS):
                        f.write(gen_hex_ultra_weighted(bits) + "\n")
                else:
                    # Use regular random values for remaining tests
                    for _ in range(NUM_INPUTS):
                        f.write(gen_hex(bits) + "\n")

            # Create empty output file (to be filled later)
            open(output_path, "w").close()

# Generate 16-bit and 32-bit test sets
make_tests(BASE_16, 16)
make_tests(BASE_32, 32)

print("Test directories populated!")
print("Test distribution:")
print(f"  test{INCREMENTAL_TEST_NUM}: Incremental values (1, 2, 3, ...)")
print("  test2: First-half-only random (guarantees leading zeros for most values)")
print("  test3: Weighted random (cubed - strong bias toward lower values)")
print("  test4: Ultra-weighted random (5th power - extreme bias toward lower values)")
print("  test5: Regular uniform random")
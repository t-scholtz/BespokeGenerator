import re

def parse_branch_targets(file_path):
    with open(file_path, 'r') as f:
        lines = f.readlines()

    # Dictionary to store branch info
    branches = {}

    # Regex patterns
    label_pattern = re.compile(r'<main>:')
    instr_pattern = re.compile(r'^\s*([0-9a-f]+):\s+.*?\s+([a-z]+)\s+.*')
    branch_ops = {'beq', 'bne', 'blt', 'bge', 'bltu', 'bgeu'}

    in_main = False

    for line in lines:
        if not in_main:
            if label_pattern.search(line):
                in_main = True
            continue

        match = instr_pattern.match(line)
        if not match:
            continue

        address_str, opcode = match.groups()
        address = int(address_str, 16)

        if opcode in branch_ops:
            # Look for branch target label in the line (e.g., "e4 <main+0x40>")
            target_match = re.search(r'([0-9a-f]+)\s+<', line)
            if target_match:
                target_address = int(target_match.group(1), 16)
                branches[address] = [target_address, address + 4]  # branch taken or fallthrough

    return branches

# Usage example
file_path = 'output/asm2.s'  # Replace with your actual file path
branch_info = parse_branch_targets(file_path)

# Print the results
print("Conditional Branch Map:\n")
for addr, targets in branch_info.items():
    print(f"0x{addr:08x} -> {[f'0x{t:08x}' for t in targets]}")

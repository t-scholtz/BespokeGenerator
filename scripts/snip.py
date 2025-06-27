from dataclasses import dataclass
import re

@dataclass
class Wire:
    id: str       # Defined: $var wire 1 id info $end
    size: int
    src: str = "" 
    end: str = "" 
    val: list = None
    info: str = "" 

    def __post_init__(self):
        if self.val is None:
            self.val = []

@dataclass
class Gate:
    id: str
    type: str
    input: list
    out: str

def main():
    wire_map = {}  # dict[str, Wire]
    gate_map = {}  # dict[str, Gate]

    with open("picorv32_gatelevel.v","r")

    with open("waveform.vcd", "r") as file:
        for line in file:
            line = line.strip()

            # Parse lines like: $var wire 1 ! trap $end
            if line.startswith("$var wire"):
                parts = line.split()
                if len(parts) >= 5:
                    bit_width, vcd_id, name = parts[2], parts[3], parts[4]
                    wire_map[vcd_id] = Wire(id=vcd_id, size=bit_width, info=name)
    
    # Debug print
    print("Wires Found:")
    for wire_id, wire in wire_map.items():
        print(f"{wire_id}: {wire}")

if __name__ == "__main__":
    main()

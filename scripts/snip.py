from dataclasses import dataclass
from typing import List, Dict, Set

# Wire object representing a signal in VCD
@dataclass
class Wire:
    id: str
    size: int
    src: str = ""
    end: str = ""
    val: List[str] = None
    names: List[str] = None

    def __post_init__(self):
        if self.val is None:
            self.val = []
        if self.names is None:
            self.names = []

# Gate object representing a logic gate
@dataclass
class Gate:
    id: str
    type: str
    input: List[str]
    output: str

def main():
    wire_map: Dict[str, Wire] = {}
    gate_map: Dict[str, Gate] = {}
    non_toggled_wire_set: Set[str] = set()
    wire_lookup: Dict[str, str] = {}

    parsing_values = False

    # Parse waveform.vcd
    with open("output/waveform.vcd", "r") as file:
        for line in file:
            line = line.strip()

            if not parsing_values:
                if line == "$dumpvars":
                    parsing_values = True
                    print(f"Declared {len(non_toggled_wire_set)} wires. Starting value capture...")
                    continue

                if line.startswith("$var wire"):
                    parts = line.split()
                    if len(parts) >= 5:
                        bit_width = int(parts[2])
                        vcd_id = parts[3]
                        name = parts[4]

                        wire_lookup[name] = vcd_id
                        if vcd_id not in wire_map:
                            wire_map[vcd_id] = Wire(id=vcd_id, size=bit_width, names=[name])
                        else:
                            wire_map[vcd_id].names.append(name)

                        non_toggled_wire_set.add(vcd_id)
                continue

            if parsing_values:
                if not line or line.startswith("$"):
                    continue

                if line.startswith('#'):
                    continue    #this is a time stamp value, ie #10 means its cycle 10 - not sure if this will be needed later
                elif line.startswith('b'):
                    try:
                        val, vcd_id = line[1:].split()
                        if vcd_id in wire_map:
                            wire_map[vcd_id].val.append(val)
                            non_toggled_wire_set.discard(vcd_id)
                    except ValueError:
                        print(f"Malformed vector line: {line}")
                else:
                    val = line[0]
                    vcd_id = line[1:]
                    if vcd_id in wire_map:
                        wire_map[vcd_id].val.append(val)
                        if len(wire_map[vcd_id].val) >= 2 and not any(x == 'x' for x in wire_map[vcd_id].val):
                            non_toggled_wire_set.discard(vcd_id)

    # Create reverse lookup from wire names to vcd ids
    name_to_vcd_id = {name: vcd_id for vcd_id, wire in wire_map.items() for name in wire.names}

    with open("output/data/wire_info.txt", "a") as f:
        for wid, wire in wire_map.items():
            print(f"{wid}: {wire.names}, number of changes: {len(wire.val)}, list of changes: {wire.val}",file=f)
    with open("output/data/untoggled.txt","a") as f:
        for id in  non_toggled_wire_set:
            print(f"ID: {id}",file=f)

    # Parse gate definitions
    current_gate = None
    # with open("../processor/picorv32_gatelevel.v", "r") as infile:
    #     for line in infile:
    #         stripped = line.strip()

    #         if not stripped or stripped.startswith("//"):
    #             continue

    #         if stripped.startswith(("NOT_","AND_","OR_","NOR_","ANDNOT_","NAND_","XNOR_","ORNOT_","DFFE_PP_","DFF_P_","SDFFCE_PN0P_","SDFFE_PN0P_")):
    #             parts = stripped.split()
    #             gate_type = parts[0].rstrip('_')
    #             gate_id = parts[1]
    #             current_gate = Gate(id=gate_id, type=gate_type, input={}, output="")
    #             continue

    #         if stripped.startswith("."):
    #             param = stripped[:stripped.find("(")].strip(".")
    #             signal = stripped[stripped.find("(")+1:stripped.find(")")].strip()

    #             # Handle wires with bit indices
    #             signal_clean = signal.split()[0] if "[" in signal else signal

    #             vcd_id = name_to_vcd_id.get(signal_clean, signal_clean)

    #             if param == "Y":
    #                 current_gate.output = vcd_id
    #             else:
    #                 current_gate.input[param] += vcd_id

    #         if stripped == ");" and current_gate:
    #             gate_map[current_gate.id] = current_gate
    #             current_gate = None

    print(f"Parsed {len(gate_map)} gates.")

    # Wires with constant values
    const_wire_map: Dict[str, str] = {}
    for vcd_id in non_toggled_wire_set:
        if wire_map[vcd_id].val:
            const_val = wire_map[vcd_id].val[-1]
            const_wire_map[vcd_id] = const_val

    # Output untoggled wires
    with open("untoggled.txt", "w") as f:
        for wid in const_wire_map:
            f.write(f"{wid} => {const_wire_map[wid]}\n")

    # Rewriting gate-level netlist
    with open("processor/picorv32_gatelevel.v", "r") as infile, \
         open("processor/picorv32_gatelevel_bespoke.v", "w") as outfile:

        inside_gate = False
        gate_buffer = []

        for line in infile:
            if any(line.strip().startswith(prefix) for prefix in ["AND_", "OR_", "NOT_", "NAND_", "NOR_", "XOR_", "BUF_"]):
                inside_gate = True
                gate_buffer = [line]
            elif inside_gate:
                gate_buffer.append(line)
                if line.strip() == ");":
                    # Process and modify gate
                    new_gate_lines = []
                    for l in gate_buffer:
                        if l.strip().startswith('.'):
                            param = l[:l.find('(')].strip('. ')
                            sig = l[l.find('(')+1:l.find(')')].strip()

                            sig_name = sig.split()[0] if "[" in sig else sig
                            vcd_id = name_to_vcd_id.get(sig_name, sig_name)

                            if vcd_id in const_wire_map and param != "Y":
                                const_val = const_wire_map[vcd_id]
                                new_sig = f"1'b{const_val}"
                                l = l.replace(sig, new_sig)
                        new_gate_lines.append(l)
                    outfile.writelines(new_gate_lines)
                    inside_gate = False
                continue
            else:
                outfile.write(line)

if __name__ == "__main__":
    main()

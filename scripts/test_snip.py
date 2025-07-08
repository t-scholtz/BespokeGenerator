import re
from dataclasses import dataclass
from typing import List, Dict, Set

@dataclass
class Wire:
    id: str
    size: int
    src: str = ""
    end: str = ""
    val: List[str] = None
    names: Set[str] = None

    def __post_init__(self):
        if self.val is None:
            self.val = []
        if self.names is None:
            self.names = set()

@dataclass
class Gate:
    id: str
    type: str
    input: Dict[str, str]
    output: str

def parse_set(s: str) -> Set[str]:
    # Match elements inside a {...} set
    return set(re.findall(r"'(.*?)'", s))

def parse_list(s: str) -> List[str]:
    # Match elements inside a [...] list
    return re.findall(r"'(.*?)'", s)

def main():
    wire_map: Dict[str, Wire] = {}
    gate_map: Dict[str, Gate] = {}
    non_toggled_wire_set: Set[str] = set()

    # Read wire info
    # Example format
    # O": {'instr_lb'}, list of changes(up to 5): ['x', '0']
    with open("output/data/wire_info.txt", "r") as f:
        for line in f:
            try:
                wire_id_part, val_part = line.split(", list of changes(up to 5): ")
                wid, name_list = wire_id_part.strip().rsplit(':', maxsplit=1)
                names = eval(name_list)
                val = eval(val_part)
                wire_map[wid] = Wire(id=wid.strip(),  size =1, names=names, val=val)
            except Exception as e:
                print(f"Failed to parse line: {line.strip()}")
                print(f"Error: {e}")

    # Create reverse lookup
    name_to_vcd_id = {name: wid for wid, wire in wire_map.items() for name in wire.names}

    # Read untoggled wires
    with open("output/data/untoggled.txt", "r") as f:
        for line in f:
            if line.startswith("ID: "):
                vcd_id = line.strip()[4:]
                non_toggled_wire_set.add(vcd_id)

    # Constant wires
    const_wire_map: Dict[str, str] = {}
    for vcd_id in non_toggled_wire_set:
        if vcd_id in wire_map and wire_map[vcd_id].val:
            const_val = wire_map[vcd_id].val[-1]
            const_wire_map[vcd_id] = const_val

    # Rewrite netlist
    with open("processor/picorv32_gatelevel.v", "r") as infile, \
         open("processor/picorv32_gatelevel_bespoke_min.v", "w") as outfile:

        inside_gate = False
        gate_buffer = []

        for line in infile:
            if any(line.strip().startswith(prefix) for prefix in [
                "AND_", "OR_", "NOT_", "NAND_", "NOR_", "XOR_", "ANDNOT_", "ORNOT_"
            ]):
                inside_gate = True
                gate_buffer = [line]
            elif inside_gate:
                gate_buffer.append(line)
                if line.strip() == ");":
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

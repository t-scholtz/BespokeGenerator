from dataclasses import dataclass
import os
from typing import List, Dict

@dataclass
class Module:
    gate_type: str
    parts: Dict[str,str] =None #input/param name to wire name, eg: .A => clk
    def __post_init__(self):
        if self.parts is None:
            self.parts = {}

def main():
    vcd_ID_values: Dict[str, List[str]] = {}
    wire_list: Dict[str, List[str]] = {}
    change_list: Dict[str,str] = {}
    modules: Dict[str,Module] = {}
    outputWires: Dict[str, List[str]] = {}

    gate_prefixes = ("AND_", "OR_", "NOT_", "NAND_", "NOR_", "XOR_", "ANDNOT_", "ORNOT_","XNOR_","DFFE_PP_","DFF_P_","SDFFCE_PN0P_","SDFF_PN0_","SDFFE_PN0P_","SDFFE_PP0P_","SDFFE_PP1P_","SDFFE_PN0N_","SDFF_PP0_","SDFFCE_PP0P_")

    with open("hw/gateNetList/base.v", "r") as file:
        file_iter = iter(file)

        for line in file_iter:
            stripped = line.strip()
            if stripped.startswith("output"):
                    parts = stripped.replace(';','').split()
                    if len(parts) == 2:
                        outputWires[parts[1]] = [parts[1]]
                    if len(parts) >= 3:
                        size = parts[1]
                        wire_name = parts[2]
                        outputWires[wire_name] = []
                        if "[" in size and ":" in size:
                            high, low = map(int, size.strip("[]").split(":"))
                            bit_width = abs(high - low) + 1
                            for i in range(bit_width):
                                outputWires[wire_name].append(f"{wire_name}[{i}]") #EG eio has 32 wires, so it will become: eoi => eoi[0],eoi[1]........

            elif stripped.startswith(gate_prefixes):
                parts = stripped.split()
                gate_type = parts[0]
                gate_id = parts[1]
                modules[gate_id] = Module(gate_type=gate_type, parts={})
                for module_line in file_iter:
                    module_line = module_line.strip()
                    if ");" in module_line:
                        break
                    param = module_line[:module_line.find('(')].replace(".","")
                    wire_name = module_line[module_line.find('(')+1:module_line.find(')')].replace(" ", "")
                    modules[gate_id].parts[param] = wire_name

    parsing_values = False
    value_changes = 0

    # Parse waveform.vcd
    with open("output/waveform.vcd", "r") as file:
        file_iter = iter(file)
        #Loop until we hit the main module - UUT!
        for line in file_iter:
            if line.startswith("$scope module uut $end"):
                break
        
        for line in file_iter:
            line = line.rstrip()

            #record all wire intilization and module connections before we get to change log
            if not parsing_values:
                if line == "$dumpvars":
                    parsing_values = True
                    print(f"Declared {len(wire_list)} wires and {len(vcd_ID_values)} VCD ID's. Starting value capture...")
                    continue

                if line.startswith("$var wire"):
                    parts = line.split()
                    if len(parts) >= 5:
                        bit_width = int(parts[2])
                        vcd_id = parts[3]
                        name = parts[4]

                        if bit_width == 1:
                            vcd_ID_values[vcd_id] = []
                            if name in wire_list:
                                wire_list[name].append(vcd_id)
                            else:
                                wire_list[name] = [vcd_id]
                        else:
                            for i in range(bit_width):
                                wire_list[f"{name}[{i}]"] = []
                    else: print(f"ERROR PARSEING WIRE: {line}")

                if line.startswith("$scope module"):
                    parts = line.split()
                    module_name = parts[2]
                    for module_line in file_iter:
                        module_line = module_line.strip()
                        if "$upscope $end" in module_line:
                            break
                        pts = module_line.split()
                        param = pts[4]
                        vcd_id = pts[3]
                        if module_name in modules:
                            wire_name = modules[module_name].parts[param] # for multi wire, each connection to a module gets a unique definition, which we then collect here
                            if wire_name != "1'h1" and wire_name  != "1'h0" :
                                vcd_ID_values[vcd_id] = []
                                if wire_name in wire_list:
                                    wire_list[wire_name].append(vcd_id)
                                else:
                                    wire_list[wire_name] = [vcd_id]
                        else:
                            print(f"Lookup error: {module_name} is not in modules for param: {param}")
                continue
            if parsing_values:
                value_changes+=1
                if not line or line.startswith("$"):
                    continue

                if line.startswith('#'):
                    continue    #this is a time stamp value, ie #10 means its cycle 10 - not sure if this will be needed later
                elif line.startswith('b'):
                    continue # we ignore vector values, as they aren;t gaurentted to conatian all values + all value changes
                else:
                    val = line[0]
                    vcd_id = line[1:]
                    ##store the values in VCD_List
                    if vcd_id in vcd_ID_values:
                        vcd_ID_values[vcd_id].append(val)

    print(f"Number of changes process:{value_changes}")

    change_list: Dict[str,str] = {}

    #May need to come back to this
    for wire in wire_list.keys():
        if len(wire_list[wire])>0:
            changes = vcd_ID_values[wire_list[wire][0]]
            if len(wire_list[wire])>1:
                for id in wire_list[wire]:
                    if changes != vcd_ID_values[id]:
                        print(f"ERROR - DISCREPCY IN WIRE VALUES FOR {wire}: {wire_list[wire]}")
            if len(changes)==1:
                if changes[0]=='x':
                    change_list[wire]=f"1'hx" #TODO - firgure what to do in this case
                else:
                    change_list[wire]=f"1'h{changes[0]}"
            elif len(changes) == 2 and 'x' in changes[0]: # if 0->1 or 1->0 or 1->x we don't care, but if x->1 that indicates that it at starttime, starting value doesn't matter but evertually it settles on constant
                change_list[wire] = f"1'h{changes[1]}"

    # #DEBUG INFO
    # with open("output/data/gate_data.txt", "w") as f:
    #     for gate_id in modules.keys():
    #         f.write(f"{gate_id}|{modules[gate_id].gate_type}:{modules[gate_id].parts}\n")

    # with open("output/data/wire_list.txt", "w") as f:
    #     for wire in wire_list.keys():
    #         f.write(f"{wire} : {wire_list[wire]}\n")

    # with open("output/data/vcd_change_log.txt", "w") as f:
    #     for vcd_ID in vcd_ID_values.keys():
    #         f.write(f"{vcd_ID} : {vcd_ID_values[vcd_ID]}\n")

    # with open("output/data/update_list.txt", "w") as f:
    #     for wire in change_list.keys():
    #         f.write(f"{wire} : {change_list[wire]}\n")

    # with open("output/data/output_list.txt", "w") as f:
    #     for wire in outputWires.keys():
    #         f.write(f"{wire} : {outputWires[wire]}\n")

    #Data log
    print(f"List of wire to update/snip: {len(change_list)}")
    change_count=0

    # Modify gate-level netlist updating with change_list values
    with open("hw/gateNetList/base.v", "r") as infile, \
         open("hw/gateNetList/bespoke.v", "w") as outfile:

        inside_gate = False
        gate_buffer = []

        for line in infile:
            if any(line.strip().startswith(prefix) for prefix in gate_prefixes):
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
                            wire_name = l[l.find('(')+1:l.find(')')].strip()
                            if wire_name in change_list:
                                change_count+=1
                                if "Y" in param:
                                    l = "\t.Y(),"
                                elif "Q" in param:
                                    l = "\t.Q(),"
                                else:
                                    l = l.replace(wire_name, change_list[wire_name])
                        new_gate_lines.append(l)
                    outfile.writelines(new_gate_lines)
                    inside_gate = False
                continue
            elif "assign" in line:
                #remove assigned value from list of output values
                parts = line.split()
                wireInfo = parts[1]
                if '[' in wireInfo:
                    if ':' in wireInfo:
                        startPoint =int(wireInfo[wireInfo.index(':')+1:wireInfo.index(']')])
                        endPoint = int(wireInfo[wireInfo.index('[')+1:wireInfo.index(':')])
                        wireName = wireInfo[0:wireInfo.index('[')]
                        if wireName in outputWires:
                            for i in range(startPoint,endPoint):
                                outputWires[wireName].remove(f"{wireName}[{i}]")
                    else:
                        wireNumber = int(wireInfo[wireInfo.index('[')+1:wireInfo.index(']')])
                        wireName = wireInfo[0:wireInfo.index('[')]
                        if wireName in outputWires:
                            outputWires[wireName].remove(f"{wireName}[{wireNumber}]")
                elif '{' in wireInfo:
                    for w in parts[2:]:
                        w = w.strip()
                        if w =='}':
                            continue
                        if '[' in w:
                            if ':' in w:
                                startPoint = int(w[w.index(':')+1:w.index(']')])
                                endPoint = int(w[w.index('[')+1:w.index(':')])
                                wireName = w[0:w.index('[')]
                                if wireName in outputWires:
                                    for i in range(startPoint, endPoint + 1):  # inclusive range
                                        bit = f"{wireName}[{i}]"
                                        if bit in outputWires[wireName]:
                                            outputWires[wireName].remove(bit)
                            else:
                                wireNumber = int(w[w.index('[')+1:w.index(']')])
                                wireName = w[0:w.index('[')]
                                if wireName in outputWires:
                                    bit = f"{wireName}[{wireNumber}]"
                                    if bit in outputWires[wireName]:
                                        outputWires[wireName].remove(bit)
                        else:
                            if w in outputWires:
                                outputWires.pop(w)
                else:
                    if wireInfo in outputWires:
                        outputWires.pop(wireInfo)   #remove wire/bus of wires from output

                outfile.write(line)
            elif "endmodule" in line:
                if os.path.isfile("output/data/output_list.txt"):
                    with open("output/data/output_list.txt", "a") as f:
                        f.write("===============================\n")
                        for wire in outputWires.keys():
                            f.write(f"{wire} : {outputWires[wire]}\n")


                for wires in outputWires.keys():
                    for wire in outputWires[wires]:
                        if wire in change_list:
                            outfile.write(f"\tassign {wire} = {change_list[wire]};\n")
                outfile.write(line)
            else:
                outfile.write(line)
    print(f"Number of changes made to circuit: {change_count}")

if __name__ == "__main__":
    main()
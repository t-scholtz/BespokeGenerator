from dataclasses import dataclass
import os
from typing import List, Dict, Set, Optional
from pathlib import Path
import re
import traceback
import glob
import sys


@dataclass
class Module:
    """Represents a gate module with its type and connections"""
    gate_type: str
    parts: Dict[str, str] = None  # input/param name to wire name, eg: .A => clk
    
    def __post_init__(self):
        if self.parts is None:
            self.parts = {}


class NetlistProcessor:
    """Processes gate netlists and multiple VCD files for optimization"""
    
    def __init__(self):
        self.vcd_id_values: Dict[str, List[str]] = {}
        self.wire_list: Dict[str, Set[str]] = {}
        self.change_list: Dict[str, str] = {}  # Cumulative change list (intersection)
        self.all_change_lists: List[Dict[str, str]] = []  # Store each VCD's change list
        self.modules: Dict[str, Module] = {}
        self.output_wires: Dict[str, List[str]] = {}
        self.floating_wires: Set[str] = set()
        self.module_parameters: Set[str] = set()  # Store module input/output parameters
        self.number_updates = 0

        self.gate_prefixes = (
            "AND_", "OR_", "NOT_", "NAND_", "NOR_", "MUX_", "XOR_", "ANDNOT_", "ORNOT_", "XNOR_",
            "DFFE_PP_", "DFF_P_", "SDFFCE_PN0P_", "SDFF_PN0_", "SDFFE_PN0P_", "SDFFE_PP0P_", 
            "SDFFE_PP1P_", "SDFFE_PN0N_", "SDFF_PP0_", "SDFFCE_PP0P_", "SDFF_PN1_", "SDFFCE_PP1P_", 
            "DFFE_PN_", "SDFFE_PN1N_", "DFF_N_", "SR_NN_", "SR_NP_", "SR_PN_", "SR_PP_", "DFF_PP0_"
        )

        self.core = "openMSP430"
        self.arch = "msp430"

    def is_generated_wire(self, wire_name: str) -> bool:
        """Check if a wire is a Yosys-generated internal wire (pattern: _number_)"""
        return bool(re.fullmatch(r'_\d+_', wire_name))

    def parse_netlist(self, netlist_path: str) -> None:
        """Parse the gate-level netlist file"""
        print(f"Parsing netlist: {netlist_path}")
        
        try:
            with open(netlist_path, "r") as file:
                file_iter = iter(file)
                
                # First, parse the module declaration to get input/output parameters
                self._parse_module_declaration(file_iter)
                print("Done")
                count = 0
                for line in file_iter:
                    stripped = line.strip()
                    
                    if stripped.startswith("input"):
                        self._parse_input_declaration(stripped)
                    elif stripped.startswith("output"):
                        self._parse_output_declaration(stripped)
                    elif stripped.startswith(self.gate_prefixes):
                        count+=1
                        self._parse_gate_module(stripped, file_iter)
                    elif not self._is_recognized_line(stripped):
                        print(f"Potentially unrecognized gate type: {stripped}")                
                        
        except FileNotFoundError:
            raise FileNotFoundError(f"Netlist file not found: {netlist_path}")

    def _parse_module_declaration(self, file_iter) -> None:
        """Parse the module declaration to extract input/output parameters"""
        for line in file_iter:
            stripped = line.strip()
            
            if stripped.startswith("module"):
                # Parse module declaration line(s) until we find the parameter list
                param_line = stripped
                
                # Handle multi-line module declarations
                while not param_line.endswith(");"):
                    try:
                        next_line = next(file_iter).strip()
                        param_line += " " + next_line
                    except StopIteration:
                        break
                
                # Extract parameters from the module declaration
                if "(" in param_line and ")" in param_line:
                    params_str = param_line[param_line.find("(")+1:param_line.rfind(")")]
                    # Split by commas and clean up parameter names
                    params = [param.strip() for param in params_str.split(",")]
                    
                    for param in params:
                        if param:  # Skip empty parameters
                            self.module_parameters.add(param)
                    
                    #print(f"Found {len(self.module_parameters)} module parameters: {sorted(self.module_parameters)}")
                break

    def _parse_input_declaration(self, line: str) -> None:
        """Parse input wire declarations and add them to protected parameters"""
        parts = line.replace(';', '').split()
        
        if len(parts) >= 2:
            # Handle both "input wire_name" and "input [width] wire_name" formats
            wire_name = parts[-1].replace(' ', '').strip()
            self.module_parameters.add(wire_name)

    def _parse_output_declaration(self, line: str) -> None:
        """Parse output wire declarations"""
        parts = line.replace(';', '').split()
        
        if len(parts) == 2:
            wire_name = parts[1]
            self.output_wires[wire_name] = [wire_name]
            self.module_parameters.add(wire_name)  # Protect module output parameters
        elif len(parts) >= 3:
            size = parts[1]
            wire_name = parts[2].replace(' ', '').strip()
            self.output_wires[wire_name] = []
            self.module_parameters.add(wire_name)  # Protect module output parameters
            
            if "[" in size and ":" in size:
                try:
                    high, low = map(int, size.strip("[]").split(":"))
                    bit_width = abs(high - low) + 1
                    for i in range(bit_width):
                        self.output_wires[wire_name].append(f"{wire_name}[{i}]")
                except ValueError:
                    print(f"Warning: Could not parse bit width from {size}")

    def _parse_gate_module(self, line: str, file_iter) -> None:
        """Parse gate module definitions"""
        parts = line.split()
        gate_type = parts[0]
        gate_id = parts[1]
        
        self.modules[gate_id] = Module(gate_type=gate_type, parts={})
        
        for module_line in file_iter:
            module_line = module_line.strip()
            if ");" in module_line:
                break
                
            if '(' in module_line and ')' in module_line:
                param = module_line[:module_line.find('(')].replace(".", "")
                wire_name = module_line[module_line.find('(')+1:module_line.find(')')].replace(' ', '').strip()
                self.modules[gate_id].parts[param] = wire_name

    def _is_recognized_line(self, line: str) -> bool:
        """Check if a line contains recognized keywords"""
        keywords = ['assign', 'wire', 'input', 'output', 'endmodule', '=', 'Yosys', 'module', '//', 'reg']
        return any(keyword in line for keyword in keywords) or not line

    def reset_vcd_data(self) -> None:
        """Reset VCD-specific data structures for processing next file"""
        self.vcd_id_values.clear()
        # Note: we keep wire_list as it's built from the netlist, not VCD

    def merge_change_lists(self, change1: Dict[str, str], change2: Dict[str, str]) -> Dict[str, str]:
        """Merge two change lists, keeping only wires that are constant in both"""
        if not change1:
            return change2.copy() if change2 else {}
        if not change2:
            return change1.copy()
        
        output = {}
        all_wires = set(change1.keys()) | set(change2.keys())
        
        for wire in all_wires:
            # Only keep wires that are constant in both change lists with the same value
            if wire in change1 and wire in change2:
                if change1[wire] == change2[wire]:
                    output[wire] = change1[wire]
        return output

    def parse_all_vcds(self, vcd_folder: str) -> None:
        """Parse all VCD files in the specified folder and generate change lists"""
        print(f"Processing VCD files from folder: {vcd_folder}")
        
        # Find all VCD files in the folder
        vcd_pattern = os.path.join(vcd_folder, "*.vcd")
        vcd_files = glob.glob(vcd_pattern)
        
        if not vcd_files:
            raise FileNotFoundError(f"No VCD files found in folder: {vcd_folder}")
        
        # Sort VCD files for consistent processing order
        vcd_files.sort()
        print(f"Found {len(vcd_files)} VCD files to process")

        # Reset cumulative change list
        self.change_list = {}
        self.all_change_lists = []

        for i, vcd_file in enumerate(vcd_files):
            print(f"\n--- Processing VCD file {i+1}/{len(vcd_files)}: {os.path.basename(vcd_file)} ---")
            
            # Reset VCD data for each file
            self.reset_vcd_data()
            
            # Parse this VCD file
            self.parse_vcd(vcd_file)
            
            # Analyze wires for this VCD file
            change_list_for_this_vcd = self.analyze_wires_single_vcd()
            self.all_change_lists.append(change_list_for_this_vcd.copy())
            
            # Update cumulative change list (intersection of all VCDs processed so far)
            self.change_list = self.merge_change_lists(self.change_list, change_list_for_this_vcd)
            self.save_debug_info("output/data")
            print(f"VCD {i+1} constants: {len(change_list_for_this_vcd)}, "
                  f"Cumulative intersection: {len(self.change_list)}")
            
        self.generate_optimized_netlist(f"hw/cores/{self.arch}/{self.core}/netlist/base.v",f"hw/cores/{self.arch}/{self.core}/netlist/bespoke.v")
        print(f"Generated bespoke processor with {i+1} VCD(s)")
                
    def parse_vcd(self, vcd_path: str) -> None:
        """Parse VCD waveform file"""
        print(f"Parsing VCD file: {vcd_path}")
        
        try:
            with open(vcd_path, "r") as file:
                file_iter = iter(file)
                prev_line = None
                
                # Skip to main module
                for line in file_iter:
                    if line.startswith("$scope module cpu_core $end"):
                        break
                
                parsing_values = False
                value_changes = 0
                reading_core = True
                
                for line in file_iter:
                    line = line.rstrip()
                    
                    if not parsing_values:
                        if line == "$dumpvars":
                            parsing_values = True
                            print(f"Declared {len(self.wire_list)} wires and {len(self.vcd_id_values)} VCD IDs. Starting value capture...")
                            continue

                        # Find where the Core ends in the VCD file - bit of a hack assumes it wneds with double module which isn't gaurentedd
                        # Would be better if kept track of scopes and up scope and found when core scope ended
                        if prev_line == line == "$upscope $end" :
                            reading_core = False
                        
                        if reading_core:
                            if line.startswith("$var wire"):
                                self._parse_vcd_wire(line)
                            elif line.startswith("$scope module"):
                                self._parse_vcd_module(line, file_iter)
                    else:
                        value_changes += 1
                        self._parse_vcd_value_change(line)
                    prev_line = line
                
                print(f"Number of changes processed: {value_changes}")
                
        except FileNotFoundError:
            raise FileNotFoundError(f"VCD file not found: {vcd_path}")

    def _parse_vcd_wire(self, line: str) -> None:
        """Parse VCD wire declarations"""
        parts = line.split()
        if len(parts) >= 5:
            bit_width = int(parts[2])
            vcd_id = parts[3]
            name = parts[4]
            
            if bit_width == 1:
                self.vcd_id_values[vcd_id] = []
                if name in self.wire_list:
                    self.wire_list[name].add(vcd_id)
                else:
                    self.wire_list[name] = {vcd_id} 
            else:
                self.wire_list[name] = set() 
                for i in range(bit_width):
                    self.wire_list[f"{name}[{i}]"] = set() 

    def _parse_vcd_module(self, line: str, file_iter) -> None:
        """Parse VCD module scope"""
        parts = line.split()
        module_name = parts[2]
        
        for module_line in file_iter:
            module_line = module_line.strip()
            if "$upscope $end" in module_line:
                break
                
            pts = module_line.split()
            if len(pts) >= 5:
                param = pts[4]
                vcd_id = pts[3]
                
                if module_name in self.modules:
                    wire_name = self.modules[module_name].parts.get(param, "").replace(' ', '').strip()
                    
                    if wire_name and wire_name not in ["1'h1", "1'h0"]:
                        self.vcd_id_values[vcd_id] = []
                        if wire_name in self.wire_list:
                            self.wire_list[wire_name].add(vcd_id)
                        else:
                            self.wire_list[wire_name] = {vcd_id}

    def _parse_vcd_value_change(self, line: str) -> None:
        """Parse VCD value changes"""
        if not line or line.startswith(('$', '#', 'b')):
            return
            
        if len(line) >= 2:
            val = line[0]
            vcd_id = line[1:]
            
            if vcd_id in self.vcd_id_values:
                self.vcd_id_values[vcd_id].append(val)

    def analyze_wires_single_vcd(self) -> Dict[str, str]:
        """Analyze wires for a single VCD file and return change list"""
        print("Analyzing wire usage for current VCD...")
        
        # Clean data - remove unnecessary changes (e.g., 0 -> 0) | don't clean x - > x
        for vcd_id in self.vcd_id_values:
            values = self.vcd_id_values[vcd_id]
            if len(values) > 1:
                cleaned_values = [values[0]]
                for i in range(1, len(values)):
                    if values[i] != values[i-1] or values[i] == 'x':
                        cleaned_values.append(values[i])
                self.vcd_id_values[vcd_id] = cleaned_values
        
        # Identify constant wires for this VCD file
        change_list_this_vcd = {}
        constant_generated = 0
        constant_named = 0
        
        for wire in self.wire_list:
            # Skip module parameters - never optimize these away
            if wire in self.module_parameters:
                continue
                
            if len(self.wire_list[wire]) > 0:
                # Get an arbitrary vcd_id from the set to use as the reference
                first_vcd_id = next(iter(self.wire_list[wire]))
                
                # Skip if this vcd_id wasn't found in current VCD file
                if first_vcd_id not in self.vcd_id_values:
                    continue
                    
                changes = self.vcd_id_values[first_vcd_id]

                # Check for discrepancies in multi-ID wires
                if len(self.wire_list[wire]) > 1:
                    for vcd_id in self.wire_list[wire]:
                        if vcd_id in self.vcd_id_values and changes != self.vcd_id_values[vcd_id]:
                            print(f"ERROR - Discrepancy in wire values for {wire}: {self.wire_list[wire]}")
                            exit()

                # Identify constant wires
                if len(changes) == 1:
                    if changes[0] not in ['z', 'x']:
                        # Only update Yosys generated internal wires, not named wires
                        if self.is_generated_wire(wire):
                            change_list_this_vcd[wire] = f"1'h{changes[0]}"
                            constant_generated += 1
                        else:
                            constant_named += 1
        
        print(f"Found {constant_generated} constant generated wires in this VCD")
        print(f"Found {constant_named} constant named wires (preserving)")
        
        return change_list_this_vcd

    def generate_optimized_netlist(self, input_path: str, output_path: str) -> None:
        """Generate optimized netlist with constant wire replacement"""
        print(f"Generating optimized netlist: {output_path}")
        print(f"Number of changes to make {len(self.change_list)}")
        
        # Create output directory if it doesn't exist
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        change_count = 0
        
        print(f"Copy Source {input_path} And modify to produce {output_path}")

        try:
            with open(input_path, "r") as infile, open(output_path, "w") as outfile:
                inside_gate = False
                gate_buffer = []

                for line in infile:
                    # Check for any gate type, not just NAND
                    if any(line.strip().startswith(prefix) for prefix in self.gate_prefixes):
                        inside_gate = True
                        gate_buffer = [line]
                    elif inside_gate:
                        gate_buffer.append(line)
                        if line.strip() == ");":
                            new_gate_lines, changes = self._process_gate(gate_buffer)
                            outfile.writelines(new_gate_lines)
                            change_count += changes
                            inside_gate = False
                        continue
                    elif "assign" in line:
                        if self._should_keep_assign(line):
                            outfile.write(line)
                    elif "endmodule" in line:
                        self._write_output_assigns(outfile)
                        outfile.write(line)
                    else:
                        outfile.write(line)
                        
        except FileNotFoundError:
            raise FileNotFoundError(f"Input netlist not found: {input_path}")
            
        self.number_updates = change_count
        print(f"Number of constant replacements made: {change_count}")

        exit()

    def _process_gate(self, gate_buffer: List[str]) -> tuple[List[str], int]:
        """Process a gate module and replace constant connections"""
        new_gate_lines = []
        changes = 0
        
        for line in gate_buffer:
            original_line = line
            
            if line.strip().startswith('.'):
                param = line[:line.find('(')].strip('. ')
                wire_name = (line[line.find('(')+1:line.find(')')]).replace(' ', '').strip()
                
                # Only replace if it's a generated wire that we've identified as constant
                if wire_name in self.change_list and self.is_generated_wire(wire_name):
                    if not('Q' in param or 'Y' in param):
                        changes += 1
                        new_line = line.replace(wire_name, self.change_list[wire_name])
                        line = new_line
            
            new_gate_lines.append(line)
        
        return new_gate_lines, changes

    def _should_keep_assign(self, line: str) -> bool:
        """Determine if an assign statement should be kept"""
        parts = line.strip().split(' ')
        if len(parts) < 2:
            return True
            
        wire_info = parts[1]
        
        # Always keep assigns for module parameters
        if wire_info in self.module_parameters:
            return True
            
        # Remove assigns for floating wires (but only if they're generated wires)
        if wire_info in self.floating_wires:
            if self.is_generated_wire(wire_info):
                print(f"Removing floating generated wire assignment: {line.strip()}")
                return False
            else:
                print(f"Keeping floating named wire assignment: {line.strip()}")
        
        # Update output_wires based on assign statements
        self._update_output_wires_from_assign(parts)
        return True

    def _update_output_wires_from_assign(self, parts: List[str]) -> None:
        """Update output wire tracking based on assign statements"""
        wire_info = parts[1]
        
        if '[' in wire_info and ':' in wire_info:
            # Handle range assignments like wire[7:0]
            try:
                start_point = int(wire_info[wire_info.index(':')+1:wire_info.index(']')])
                end_point = int(wire_info[wire_info.index('[')+1:wire_info.index(':')])
                wire_name = wire_info[0:wire_info.index('[')]
                
                if wire_name in self.output_wires:
                    for i in range(start_point, end_point + 1):
                        bit_wire = f"{wire_name}[{i}]"
                        if bit_wire in self.output_wires[wire_name]:
                            self.output_wires[wire_name].remove(bit_wire)
            except (ValueError, IndexError):
                pass
        elif '[' in wire_info:
            # Handle single bit assignments like wire[3]
            try:
                wire_number = int(wire_info[wire_info.index('[')+1:wire_info.index(']')])
                wire_name = wire_info[0:wire_info.index('[')]
                
                if wire_name in self.output_wires:
                    bit_wire = f"{wire_name}[{wire_number}]"
                    if bit_wire in self.output_wires[wire_name]:
                        self.output_wires[wire_name].remove(bit_wire)
            except (ValueError, IndexError):
                pass
        elif '{' in wire_info:
            # Handle concatenation assignments
            for w in parts[2:]:
                w = w.strip(' },')
                if w and w in self.output_wires:
                    self.output_wires.pop(w)
        else:
            # Handle simple wire assignments
            if wire_info in self.output_wires:
                self.output_wires.pop(wire_info)

    def _write_output_assigns(self, outfile) -> None:
        """Write assign statements for remaining output wires"""
        for wire_group in self.output_wires:
            for wire in self.output_wires[wire_group]:
                if wire in self.change_list:
                    outfile.write(f"\tassign {wire} = {self.change_list[wire]};\n")

    def save_debug_info(self, output_dir: str) -> None:
        """Save debug information to files"""
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        # Gate data
        with open(f"{output_dir}/gate_data.txt", "w") as f:
            for gate_id, module in self.modules.items():
                f.write(f"{gate_id}|{module.gate_type}:{module.parts}\n")
        
        # Wire list
        with open(f"{output_dir}/wire_list.txt", "w") as f:
            for wire, vcd_ids in self.wire_list.items():
                f.write(f"{wire} : {vcd_ids}\n")
        
        # Save all individual VCD change lists
        for i, change_list in enumerate(self.all_change_lists):
            with open(f"{output_dir}/vcd_{i+1}_change_list.txt", "w") as f:
                for wire, value in change_list.items():
                    f.write(f"{wire} : {value}\n")
        
        # Final intersected change list
        with open(f"{output_dir}/final_change_list.txt", "w") as f:
            for wire, value in self.change_list.items():
                f.write(f"{wire} : {value}\n")
        
        # Output list
        with open(f"{output_dir}/output_list.txt", "w") as f:
            for wire, bits in self.output_wires.items():
                f.write(f"{wire} : {bits}\n")
               
        print(f"Debug information saved to {output_dir}/")

    def print_summary(self) -> None:
        """Print processing summary"""
        print("\n=== Processing Summary ===")
        print(f"VCD files processed: {len(self.all_change_lists)}")
        print(f"Module parameters preserved: {len(self.module_parameters)}")
        print(f"Total modules parsed: {len(self.modules)}")
        print(f"Total wires tracked: {len(self.wire_list)}")
        print(f"Final constant wires (intersection): {len(self.change_list)}")
        print(f"Floating wires found: {len(self.floating_wires)}")
        print(f"Constant replacements made: {self.number_updates}")
        print(f"Output wire groups: {len(self.output_wires)}")
        
        if self.module_parameters:
            print(f"Protected parameters: {sorted(list(self.module_parameters))[:10]}{'...' if len(self.module_parameters) > 10 else ''}")
        
        # Show intersection analysis
        if self.all_change_lists:
            print("\nPer-VCD constant wire counts:")
            for i, change_list in enumerate(self.all_change_lists):
                print(f"  VCD {i+1}: {len(change_list)} constant wires")
            
            # Show marginal gains analysis
            print("\nMarginal gains analysis (cumulative intersection):")
            cumulative_intersection = {}
            for i, change_list in enumerate(self.all_change_lists):
                if i == 0:
                    cumulative_intersection = change_list.copy()
                else:
                    new_intersection = {}
                    for wire in cumulative_intersection:
                        if wire in change_list and cumulative_intersection[wire] == change_list[wire]:
                            new_intersection[wire] = cumulative_intersection[wire]
                    cumulative_intersection = new_intersection
                
                print(f"  After VCD {i+1}: {len(cumulative_intersection)} constant wires")
        
        # Show some examples of what wires were optimized
        if self.change_list:
            print(f"Example optimized wires: {list(self.change_list.items())[:5]}")


def main():
    processor = NetlistProcessor()
    
    try:
        # Parse netlist
        processor.core = "openMSP430"
        processor.arch = "msp430"
        processor.parse_netlist("hw/cores/msp430/openMSP430/netlist/base.v")
        
        # Parse all VCD files and find intersection, generating bespoke processors incrementally
        processor.parse_all_vcds("temp")
        
        # Save debug information
        processor.save_debug_info("output/data")
        
        # Print final summary
        processor.print_summary()
        
    except Exception as e:
        tb = traceback.extract_tb(sys.exc_info()[2])[-1]  # get last traceback entry
        line_number = tb.lineno
        filename = tb.filename
        print(f"Error during processing at {filename}, line {line_number}: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
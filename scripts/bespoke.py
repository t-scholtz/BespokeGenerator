#!/usr/bin/env python3
"""
Gate Netlist Processor for Bespoke Processor Generation

This script processes a gate-level netlist and VCD waveform file to:
1. Identify unused/constant wires
2. Remove unused gates and wires
3. Replace constant wires with their values
4. Apply gate-level optimizations
5. Generate an optimized netlist for further processing with Yosys
"""

from dataclasses import dataclass
import os
from typing import List, Dict, Set, Optional, Tuple
from pathlib import Path
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@dataclass
class Module:
    """Represents a gate module with its type and connections"""
    gate_type: str
    parts: Dict[str, str] = None  # input/param name to wire name, eg: .A => clk
    
    def __post_init__(self):
        if self.parts is None:
            self.parts = {}


class NetlistProcessor:
    """Processes gate netlists and VCD files for optimization"""
    
    def __init__(self, gate_library):
        # Core data structures
        self.vcd_id_values: Dict[str, List[str]] = {}
        self.wire_list: Dict[str, Set[str]] = {}
        self.change_list: Dict[str, str] = {}
        self.modules: Dict[str, Module] = {}
        self.output_wires: Dict[str, List[str]] = {}
        self.floating_wires: Set[str] = set()
        self.module_parameters: Set[str] = set()
        
        # Statistics
        self.number_updates = 0
        self.gates_removed = 0
        self.gates_optimized = 0
        
        # Gate library for definitions and optimizations
        self.gate_library = gate_library
        
        logger.info(f"Initialized with {len(self.gate_library.supported_gates)} supported gate types")

    def is_generated_wire(self, wire_name: str) -> bool:
        """Check if a wire is a Yosys-generated internal wire (pattern: _number_)"""
        if len(wire_name) < 3 or wire_name[0] != '_' or wire_name[-1] != '_':
            return False
        return wire_name[1:-1].isdigit()

    def parse_netlist(self, netlist_path: str) -> None:
        """Parse the gate-level netlist file"""
        logger.info(f"Parsing netlist: {netlist_path}")
        
        if not Path(netlist_path).exists():
            raise FileNotFoundError(f"Netlist file not found: {netlist_path}")
        
        try:
            with open(netlist_path, "r") as file:
                file_iter = iter(file)
                
                # Parse the module declaration to get input/output parameters
                self._parse_module_declaration(file_iter)
                
                for line in file_iter:
                    stripped = line.strip()
                    
                    if stripped.startswith("input"):
                        self._parse_input_declaration(stripped)
                    elif stripped.startswith("output"):
                        self._parse_output_declaration(stripped)
                    elif self.gate_library.is_supported_gate(stripped):
                        self._parse_gate_module(stripped, file_iter)
                    elif not self._is_recognized_line(stripped):
                        logger.warning(f"Unrecognized line: {stripped}")
                        
        except Exception as e:
            logger.error(f"Error parsing netlist: {e}")
            raise

    def _parse_module_declaration(self, file_iter) -> None:
        """Parse the module declaration to extract input/output parameters"""
        for line in file_iter:
            stripped = line.strip()
            
            if stripped.startswith("module"):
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
                    params = [param.strip() for param in params_str.split(",") if param.strip()]
                    
                    self.module_parameters.update(params)
                    logger.info(f"Found {len(self.module_parameters)} module parameters")
                break

    def _parse_input_declaration(self, line: str) -> None:
        """Parse input wire declarations and add them to protected parameters"""
        parts = line.replace(';', '').split()
        if len(parts) >= 2:
            wire_name = parts[-1].strip()
            self.module_parameters.add(wire_name)

    def _parse_output_declaration(self, line: str) -> None:
        """Parse output wire declarations"""
        parts = line.replace(';', '').split()
        
        if len(parts) == 2:
            wire_name = parts[1]
            self.output_wires[wire_name] = [wire_name]
            self.module_parameters.add(wire_name)
        elif len(parts) >= 3:
            size = parts[1]
            wire_name = parts[2].strip()
            self.output_wires[wire_name] = []
            self.module_parameters.add(wire_name)
            
            if "[" in size and ":" in size:
                try:
                    high, low = map(int, size.strip("[]").split(":"))
                    bit_width = abs(high - low) + 1
                    for i in range(bit_width):
                        self.output_wires[wire_name].append(f"{wire_name}[{i}]")
                except ValueError:
                    logger.warning(f"Could not parse bit width from {size}")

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
                wire_name = module_line[module_line.find('(')+1:module_line.find(')')].strip()
                self.modules[gate_id].parts[param] = wire_name

    def _is_recognized_line(self, line: str) -> bool:
        """Check if a line contains recognized keywords"""
        keywords = ['assign', 'wire', 'input', 'output', 'endmodule', '=', 'Yosys', 'module', '//', 'reg']
        return any(keyword in line for keyword in keywords) or not line

    def parse_vcd(self, vcd_path: str) -> None:
        """Parse VCD waveform file"""
        logger.info(f"Parsing VCD file: {vcd_path}")
        
        if not Path(vcd_path).exists():
            raise FileNotFoundError(f"VCD file not found: {vcd_path}")
        
        try:
            with open(vcd_path, "r") as file:
                file_iter = iter(file)
                
                # Skip to main module
                for line in file_iter:
                    if line.startswith("$scope module cpu_inst $end"):
                        break
                
                parsing_values = False
                value_changes = 0

                # Local aliases: avoid repeated attribute lookups in the hot loop below.
                vcd_id_values = self.vcd_id_values
                last_values: Dict[str, str] = {}

                for line in file_iter:
                    if not parsing_values:
                        line = line.rstrip()
                        if line == "$dumpvars":
                            parsing_values = True
                            logger.info(f"Starting value capture for {len(self.wire_list)} wires")
                            continue

                        if line.startswith("$var wire"):
                            self._parse_vcd_wire(line)
                        elif line.startswith("$scope module"):
                            self._parse_vcd_module(line, file_iter)
                        continue

                    # Value-change line, e.g. "0!" (scalar) or "b1010 !" / "#123" / "$end"
                    # (the latter three are skipped, matching the previous behavior).
                    value_changes += 1

                    if not line:
                        continue
                    val = line[0]
                    if val == '$' or val == '#' or val == 'b':
                        continue

                    line = line.rstrip()
                    if len(line) < 2:
                        continue
                    vcd_id = line[1:]

                    values = vcd_id_values.get(vcd_id)
                    if values is None:
                        continue

                    # Inline equivalent of the old post-hoc cleaning pass: only keep a
                    # value if it differs from the previous one (or is 'x'), so we never
                    # store/grow lists with redundant consecutive duplicates.
                    prev = last_values.get(vcd_id)
                    if prev is None or val != prev or val == 'x':
                        values.append(val)
                    last_values[vcd_id] = val

                logger.info(f"Processed {value_changes} value changes")
                
        except Exception as e:
            logger.error(f"Error parsing VCD: {e}")
            raise

    def _parse_vcd_wire(self, line: str) -> None:
        """Parse VCD wire declarations"""
        parts = line.split()
        if len(parts) >= 5:
            bit_width = int(parts[2])
            vcd_id = parts[3]
            name = parts[4]
            
            if bit_width == 1:
                # Wires that are protected module parameters are never analyzed for
                # constant-ness, so skip recording their value-change history (this
                # matters most for signals like clk that toggle every cycle).
                if name not in self.module_parameters:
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
                    wire_name = self.modules[module_name].parts.get(param, "").strip()
                    
                    if wire_name and wire_name not in ["1'h1", "1'h0"]:
                        if wire_name not in self.module_parameters:
                            self.vcd_id_values[vcd_id] = []
                        if wire_name in self.wire_list:
                            self.wire_list[wire_name].add(vcd_id)
                        else:
                            self.wire_list[wire_name] = {vcd_id}

    def analyze_wires(self) -> None:
        """Analyze wires to identify constants and unused wires"""
        logger.info("Analyzing wire usage...")

        # Identify constant wires and floating wires
        constant_generated = 0
        constant_named = 0
        
        for wire in self.wire_list:
            # Skip module parameters - never optimize these away
            if wire in self.module_parameters:
                continue
                
            if len(self.wire_list[wire]) > 0:
                first_vcd_id = next(iter(self.wire_list[wire]))
                changes = self.vcd_id_values[first_vcd_id]

                # Check for discrepancies in multi-ID wires
                self._validate_wire_consistency(wire, changes)

                # Identify constant wires
                if len(changes) == 1 and changes[0] not in ['z', 'x']:
                    if self.is_generated_wire(wire):
                        self.change_list[wire] = f"1'h{changes[0]}"
                        constant_generated += 1
                    else:
                        constant_named += 1
                        logger.info(f"Constant named wire (preserving): {wire} = {changes[0]}")
            else:
                self.floating_wires.add(wire)
        
        logger.info(f"Found {constant_generated} constant generated wires to optimize")
        logger.info(f"Found {constant_named} constant named wires (preserving)")
        logger.info(f"Found {len(self.floating_wires)} floating wires")

    def _validate_wire_consistency(self, wire: str, expected_changes: List[str]) -> None:
        """Validate that all VCD IDs for a wire have consistent values"""
        if len(self.wire_list[wire]) > 1:
            for vcd_id in self.wire_list[wire]:
                if expected_changes != self.vcd_id_values[vcd_id]:
                    logger.error(f"Discrepancy in wire values for {wire}: {self.wire_list[wire]}")

    def optimize_gates(self) -> None:
        """Apply gate-level optimizations based on constant inputs"""
        logger.info("Applying gate optimizations...")
        
        gates_to_remove = set()
        gates_to_modify = {}
        
        for gate_id, module in self.modules.items():
            optimization = self.gate_library.optimize_gate(
                module.gate_type, 
                module.parts, 
                self.change_list
            )
            
            if optimization:
                if optimization['action'] == 'remove':
                    gates_to_remove.add(gate_id)
                    self.gates_removed += 1
                    logger.debug(f"Removing gate {gate_id}: {optimization['reason']}")
                elif optimization['action'] == 'simplify':
                    gates_to_modify[gate_id] = optimization
                    self.gates_optimized += 1
                    logger.debug(f"Optimizing gate {gate_id}: {optimization['reason']}")
        
        # Apply optimizations
        for gate_id in gates_to_remove:
            del self.modules[gate_id]
        
        for gate_id, optimization in gates_to_modify.items():
            if 'new_type' in optimization:
                self.modules[gate_id].gate_type = optimization['new_type']
            if 'new_parts' in optimization:
                self.modules[gate_id].parts = optimization['new_parts']
        
        logger.info(f"Removed {self.gates_removed} gates, optimized {self.gates_optimized} gates")

    def generate_optimized_netlist(self, input_path: str, output_path: str) -> None:
        """Generate optimized netlist with constant wire replacement"""
        logger.info(f"Generating optimized netlist: {output_path}")
        
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        change_count = 0
        
        try:
            with open(input_path, "r") as infile, open(output_path, "w") as outfile:
                inside_gate = False
                gate_buffer = []

                for line in infile:
                    if self.gate_library.is_supported_gate(line.strip()):
                        inside_gate = True
                        gate_buffer = [line]
                    elif inside_gate:
                        gate_buffer.append(line)
                        if line.strip() == ");":
                            new_gate_lines, changes = self._process_gate(gate_buffer)
                            if new_gate_lines:  # Only write if gate wasn't removed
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
                        
        except Exception as e:
            logger.error(f"Error generating optimized netlist: {e}")
            raise
            
        self.number_updates = change_count
        logger.info(f"Made {change_count} constant replacements")

    def _process_gate(self, gate_buffer: List[str]) -> Tuple[List[str], int]:
        """Process a gate module and replace constant connections"""
        # Extract gate ID from the first line
        gate_id = gate_buffer[0].split()[1] if len(gate_buffer[0].split()) > 1 else None
        
        # Check if this gate should be removed due to optimization
        if gate_id and gate_id not in self.modules:
            return [], 0  # Gate was removed during optimization
        
        new_gate_lines = []
        changes = 0
        
        for line in gate_buffer:
            if line.strip().startswith('.'):
                param = line[:line.find('(')].strip('. ')
                wire_name = line[line.find('(')+1:line.find(')')].strip()
                
                # Only replace if it's a generated wire that we've identified as constant
                if (wire_name in self.change_list and 
                    self.is_generated_wire(wire_name) and 
                    not('Q' in param or 'Y' in param)):
                    changes += 1
                    line = line.replace(wire_name, self.change_list[wire_name])
            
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
            
        # Remove assigns for floating generated wires only
        if wire_info in self.floating_wires and self.is_generated_wire(wire_info):
            logger.debug(f"Removing floating generated wire assignment: {line.strip()}")
            return False
        
        # Update output_wires based on assign statements
        self._update_output_wires_from_assign(parts)
        return True

    def _update_output_wires_from_assign(self, parts: List[str]) -> None:
        """Update output wire tracking based on assign statements"""
        wire_info = parts[1]
        
        if '[' in wire_info and ':' in wire_info:
            # Handle range assignments
            try:
                start_point = int(wire_info[wire_info.index(':')+1:wire_info.index(']')])
                end_point = int(wire_info[wire_info.index('[')+1:wire_info.index(':')])
                wire_name = wire_info[:wire_info.index('[')]
                
                if wire_name in self.output_wires:
                    for i in range(start_point, end_point + 1):
                        bit_wire = f"{wire_name}[{i}]"
                        if bit_wire in self.output_wires[wire_name]:
                            self.output_wires[wire_name].remove(bit_wire)
            except (ValueError, IndexError):
                logger.warning(f"Could not parse range assignment: {wire_info}")
        elif '[' in wire_info:
            # Handle single bit assignments
            try:
                wire_number = int(wire_info[wire_info.index('[')+1:wire_info.index(']')])
                wire_name = wire_info[:wire_info.index('[')]
                
                if wire_name in self.output_wires:
                    bit_wire = f"{wire_name}[{wire_number}]"
                    if bit_wire in self.output_wires[wire_name]:
                        self.output_wires[wire_name].remove(bit_wire)
            except (ValueError, IndexError):
                logger.warning(f"Could not parse bit assignment: {wire_info}")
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
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        debug_files = {
            "gate_data.txt": lambda f: self._write_gate_data(f),
            "wire_list.txt": lambda f: self._write_wire_list(f),
            "vcd_change_log.txt": lambda f: self._write_vcd_log(f),
            "update_list.txt": lambda f: self._write_update_list(f),
            "output_list.txt": lambda f: self._write_output_list(f),
            "optimization_summary.txt": lambda f: self._write_optimization_summary(f)
        }
        
        for filename, writer in debug_files.items():
            try:
                with open(output_path / filename, "w") as f:
                    writer(f)
            except Exception as e:
                logger.error(f"Error writing {filename}: {e}")
        
        logger.info(f"Debug information saved to {output_dir}/")

    def _write_gate_data(self, f) -> None:
        for gate_id, module in self.modules.items():
            f.write(f"{gate_id}|{module.gate_type}:{module.parts}\n")

    def _write_wire_list(self, f) -> None:
        for wire, vcd_ids in self.wire_list.items():
            f.write(f"{wire} : {vcd_ids}\n")

    def _write_vcd_log(self, f) -> None:
        for vcd_id, values in self.vcd_id_values.items():
            f.write(f"{vcd_id} : {values}\n")

    def _write_update_list(self, f) -> None:
        for wire, value in self.change_list.items():
            f.write(f"{wire} : {value}\n")

    def _write_output_list(self, f) -> None:
        for wire, bits in self.output_wires.items():
            f.write(f"{wire} : {bits}\n")

    def _write_optimization_summary(self, f) -> None:
        f.write("=== Optimization Summary ===\n")
        f.write(f"Gates removed: {self.gates_removed}\n")
        f.write(f"Gates optimized: {self.gates_optimized}\n")
        f.write(f"Constant wires: {len(self.change_list)}\n")
        f.write(f"Floating wires: {len(self.floating_wires)}\n")
        f.write(f"Total replacements: {self.number_updates}\n")

    def print_summary(self) -> None:
        """Print processing summary"""
        print("\n" + "="*50)
        print("PROCESSING SUMMARY")
        print("="*50)
        print(f"Module parameters preserved: {len(self.module_parameters)}")
        print(f"Total modules parsed: {len(self.modules)}")
        print(f"Total wires tracked: {len(self.wire_list)}")
        print(f"Constant wires identified: {len(self.change_list)}")
        print(f"Floating wires found: {len(self.floating_wires)}")
        print(f"Gates removed: {self.gates_removed}")
        print(f"Gates optimized: {self.gates_optimized}")
        print(f"Constant replacements made: {self.number_updates}")
        print(f"Output wire groups: {len(self.output_wires)}")
        
        if self.module_parameters:
            params_preview = sorted(list(self.module_parameters))[:10]
            suffix = "..." if len(self.module_parameters) > 10 else ""
            print(f"Protected parameters: {params_preview}{suffix}")
        
        if self.change_list:
            changes_preview = list(self.change_list.items())[:5]
            print(f"Example optimized wires: {changes_preview}")
        
        print("="*50)


def main():
    """Main execution function"""
    try:
        # Initialize gate library and processor
        gate_library = [
            "AND_", "OR_", "NOT_", "NAND_", "NOR_", "MUX_", "XOR_", "ANDNOT_", "ORNOT_", "XNOR_",
            "DFFE_PP_", "DFF_P_", "SDFFCE_PN0P_", "SDFF_PN0_", "SDFFE_PN0P_", "SDFFE_PP0P_", 
            "SDFFE_PP1P_", "SDFFE_PN0N_", "SDFF_PP0_", "SDFFCE_PP0P_", "SDFF_PN1_", "SDFFCE_PP1P_", 
            "DFFE_PN_", "SDFFE_PN1N_", "DFF_N_", "SR_NN_", "SR_NP_", "SR_PN_", "SR_PP_", "DFF_PP0_"
        ]
        processor = NetlistProcessor(gate_library)
        
        # Define file paths
        base_netlist = "hw/gateNetList/base.v"
        vcd_file = "output/waveform.vcd"
        optimized_netlist = "hw/gateNetList/bespoke.v"
        debug_dir = "output/data"
        
        # Process files
        processor.parse_netlist(base_netlist)
        processor.parse_vcd(vcd_file)
        processor.analyze_wires()
        processor.optimize_gates()
        
        processor.generate_optimized_netlist(base_netlist, optimized_netlist)
        processor.save_debug_info(debug_dir)
        processor.print_summary()
        
        logger.info("Processing completed successfully")
        return 0
        
    except FileNotFoundError as e:
        logger.error(f"File not found: {e}")
        return 1
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
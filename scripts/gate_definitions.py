#!/usr/bin/env python3
"""
Gate Definitions and Optimization Rules

This module defines supported gate types and their optimization rules.
Each gate has specific behavior patterns that can be optimized when 
certain input conditions are met.
"""

from typing import Dict, List, Set, Optional, Any
from dataclasses import dataclass
from enum import Enum


class OptimizationAction(Enum):
    """Types of optimizations that can be applied to gates"""
    REMOVE = "remove"
    SIMPLIFY = "simplify"
    REPLACE = "replace"
    NONE = "none"


@dataclass
class GateDefinition:
    """Definition of a gate type with its properties"""
    name: str
    inputs: List[str]
    outputs: List[str]
    function_type: str  # combinational, sequential, etc.
    can_optimize: bool = True
    description: str = ""


@dataclass
class OptimizationRule:
    """Rule for optimizing a gate under specific conditions"""
    condition: str  # Description of when this rule applies
    action: OptimizationAction
    reason: str
    new_type: Optional[str] = None
    output_value: Optional[str] = None


class GateLibrary:
    """Library of supported gates and their optimization rules"""
    
    def __init__(self):
        self.supported_gates: Dict[str, GateDefinition] = {}
        self.optimization_rules: Dict[str, List[OptimizationRule]] = {}
        self._initialize_gate_definitions()
        self._initialize_optimization_rules()

    def _initialize_gate_definitions(self) -> None:
        """Initialize all supported gate types"""
        
        # Basic logic gates
        basic_gates = [
            GateDefinition("AND_", ["A", "B"], ["Y"], "combinational", True, "2-input AND gate"),
            GateDefinition("OR_", ["A", "B"], ["Y"], "combinational", True, "2-input OR gate"),
            GateDefinition("NOT_", ["A"], ["Y"], "combinational", True, "NOT/Inverter gate"),
            GateDefinition("NAND_", ["A", "B"], ["Y"], "combinational", True, "2-input NAND gate"),
            GateDefinition("NOR_", ["A", "B"], ["Y"], "combinational", True, "2-input NOR gate"),
            GateDefinition("XOR_", ["A", "B"], ["Y"], "combinational", True, "2-input XOR gate"),
            GateDefinition("XNOR_", ["A", "B"], ["Y"], "combinational", True, "2-input XNOR gate"),
            GateDefinition("ANDNOT_", ["A", "B"], ["Y"], "combinational", True, "AND-NOT gate"),
            GateDefinition("ORNOT_", ["A", "B"], ["Y"], "combinational", True, "OR-NOT gate"),
        ]
        
        # Multiplexer gates
        mux_gates = [
            GateDefinition("MUX_", ["A", "B", "S"], ["Y"], "combinational", True, "2-to-1 multiplexer"),
        ]
        
        # Flip-flops and latches
        sequential_gates = [
            GateDefinition("DFF_P_", ["C", "D"], ["Q"], "sequential", False, "D flip-flop, positive edge"),
            GateDefinition("DFFE_PP_", ["C", "D", "E"], ["Q"], "sequential", False, "D flip-flop with enable, positive edge"),
            GateDefinition("DFFE_PN_", ["C", "D", "E"], ["Q"], "sequential", False, "D flip-flop with enable, negative enable"),
            GateDefinition("SDFFCE_PN0P_", ["C", "D", "E", "R"], ["Q"], "sequential", False, "Sync D FF with clock enable and reset"),
            GateDefinition("SDFF_PN0_", ["C", "D", "R"], ["Q"], "sequential", False, "Sync D FF with reset"),
            GateDefinition("SDFFE_PN0P_", ["C", "D", "E", "R"], ["Q"], "sequential", False, "Sync D FF with enable and reset"),
            GateDefinition("SDFFE_PP0P_", ["C", "D", "E", "R"], ["Q"], "sequential", False, "Sync D FF with enable and reset, positive reset"),
            GateDefinition("SDFFE_PP1P_", ["C", "D", "E", "R"], ["Q"], "sequential", False, "Sync D FF with enable and set"),
            GateDefinition("SDFFE_PN0N_", ["C", "D", "E", "R"], ["Q"], "sequential", False, "Sync D FF with enable and reset, negative enable"),
            GateDefinition("SDFF_PP0_", ["C", "D", "R"], ["Q"], "sequential", False, "Sync D FF with reset, positive reset"),
            GateDefinition("SDFFCE_PP0P_", ["C", "D", "E", "R"], ["Q"], "sequential", False, "Sync D FF with clock enable and reset, positive"),
            GateDefinition("SDFF_PN1_", ["C", "D", "R"], ["Q"], "sequential", False, "Sync D FF with set"),
            GateDefinition("SDFFCE_PP1P_", ["C", "D", "E", "R"], ["Q"], "sequential", False, "Sync D FF with clock enable and set"),
            GateDefinition("SDFFE_PN1N_", ["C", "D", "E", "R"], ["Q"], "sequential", False, "Sync D FF with enable and set, negative enable"),
        ]
        
        # Combine all gate definitions
        all_gates = basic_gates + mux_gates + sequential_gates
        
        for gate in all_gates:
            self.supported_gates[gate.name] = gate

    def _initialize_optimization_rules(self) -> None:
        """Initialize optimization rules for each gate type"""
        
        # AND gate optimizations
        self.optimization_rules["AND_"] = [
            OptimizationRule(
                condition="One input is constant 0",
                action=OptimizationAction.REPLACE,
                reason="AND with 0 always outputs 0",
                output_value="1'h0"
            ),
            OptimizationRule(
                condition="One input is constant 1",
                action=OptimizationAction.SIMPLIFY,
                reason="AND with 1 acts as buffer",
                new_type="BUFFER"
            ),
            OptimizationRule(
                condition="Both inputs are same wire",
                action=OptimizationAction.SIMPLIFY,
                reason="AND with same input acts as buffer",
                new_type="BUFFER"
            ),
        ]
        
        # OR gate optimizations
        self.optimization_rules["OR_"] = [
            OptimizationRule(
                condition="One input is constant 1",
                action=OptimizationAction.REPLACE,
                reason="OR with 1 always outputs 1",
                output_value="1'h1"
            ),
            OptimizationRule(
                condition="One input is constant 0",
                action=OptimizationAction.SIMPLIFY,
                reason="OR with 0 acts as buffer",
                new_type="BUFFER"
            ),
            OptimizationRule(
                condition="Both inputs are same wire",
                action=OptimizationAction.SIMPLIFY,
                reason="OR with same input acts as buffer",
                new_type="BUFFER"
            ),
        ]
        
        # NAND gate optimizations
        self.optimization_rules["NAND_"] = [
            OptimizationRule(
                condition="One input is constant 0",
                action=OptimizationAction.REPLACE,
                reason="NAND with 0 always outputs 1",
                output_value="1'h1"
            ),
            OptimizationRule(
                condition="One input is constant 1",
                action=OptimizationAction.SIMPLIFY,
                reason="NAND with 1 acts as inverter",
                new_type="NOT_"
            ),
            OptimizationRule(
                condition="Both inputs are same wire",
                action=OptimizationAction.SIMPLIFY,
                reason="NAND with same input acts as inverter",
                new_type="NOT_"
            ),
        ]
        
        # NOR gate optimizations
        self.optimization_rules["NOR_"] = [
            OptimizationRule(
                condition="One input is constant 1",
                action=OptimizationAction.REPLACE,
                reason="NOR with 1 always outputs 0",
                output_value="1'h0"
            ),
            OptimizationRule(
                condition="One input is constant 0",
                action=OptimizationAction.SIMPLIFY,
                reason="NOR with 0 acts as inverter",
                new_type="NOT_"
            ),
            OptimizationRule(
                condition="Both inputs are same wire",
                action=OptimizationAction.SIMPLIFY,
                reason="NOR with same input acts as inverter",
                new_type="NOT_"
            ),
        ]
        
        # XOR gate optimizations
        self.optimization_rules["XOR_"] = [
            OptimizationRule(
                condition="One input is constant 0",
                action=OptimizationAction.SIMPLIFY,
                reason="XOR with 0 acts as buffer",
                new_type="BUFFER"
            ),
            OptimizationRule(
                condition="One input is constant 1",
                action=OptimizationAction.SIMPLIFY,
                reason="XOR with 1 acts as inverter",
                new_type="NOT_"
            ),
            OptimizationRule(
                condition="Both inputs are same wire",
                action=OptimizationAction.REPLACE,
                reason="XOR with same input always outputs 0",
                output_value="1'h0"
            ),
        ]
        
        # XNOR gate optimizations
        self.optimization_rules["XNOR_"] = [
            OptimizationRule(
                condition="One input is constant 0",
                action=OptimizationAction.SIMPLIFY,
                reason="XNOR with 0 acts as inverter",
                new_type="NOT_"
            ),
            OptimizationRule(
                condition="One input is constant 1",
                action=OptimizationAction.SIMPLIFY,
                reason="XNOR with 1 acts as buffer",
                new_type="BUFFER"
            ),
            OptimizationRule(
                condition="Both inputs are same wire",
                action=OptimizationAction.REPLACE,
                reason="XNOR with same input always outputs 1",
                output_value="1'h1"
            ),
        ]
        
        # NOT gate optimizations
        self.optimization_rules["NOT_"] = [
            OptimizationRule(
                condition="Input is constant 0",
                action=OptimizationAction.REPLACE,
                reason="NOT of 0 is 1",
                output_value="1'h1"
            ),
            OptimizationRule(
                condition="Input is constant 1",
                action=OptimizationAction.REPLACE,
                reason="NOT of 1 is 0",
                output_value="1'h0"
            ),
        ]
        
        # MUX gate optimizations
        self.optimization_rules["MUX_"] = [
            OptimizationRule(
                condition="Select is constant 0",
                action=OptimizationAction.SIMPLIFY,
                reason="MUX with select=0 passes input A",
                new_type="BUFFER"
            ),
            OptimizationRule(
                condition="Select is constant 1",
                action=OptimizationAction.SIMPLIFY,
                reason="MUX with select=1 passes input B",
                new_type="BUFFER"
            ),
            OptimizationRule(
                condition="Both data inputs are same wire",
                action=OptimizationAction.SIMPLIFY,
                reason="MUX with same inputs acts as buffer",
                new_type="BUFFER"
            ),
            OptimizationRule(
                condition="Input A is constant 0 and input B is constant 1",
                action=OptimizationAction.SIMPLIFY,
                reason="MUX(0,1,S) = S, acts as buffer",
                new_type="BUFFER"
            ),
            OptimizationRule(
                condition="Input A is constant 1 and input B is constant 0",
                action=OptimizationAction.SIMPLIFY,
                reason="MUX(1,0,S) = !S, acts as inverter",
                new_type="NOT_"
            ),
        ]
        
        # ANDNOT and ORNOT optimizations
        self.optimization_rules["ANDNOT_"] = [
            OptimizationRule(
                condition="First input is constant 0",
                action=OptimizationAction.REPLACE,
                reason="ANDNOT with A=0 always outputs 0",
                output_value="1'h0"
            ),
            OptimizationRule(
                condition="Second input is constant 0",
                action=OptimizationAction.SIMPLIFY,
                reason="ANDNOT with B=0 acts as buffer",
                new_type="BUFFER"
            ),
            OptimizationRule(
                condition="Second input is constant 1",
                action=OptimizationAction.REPLACE,
                reason="ANDNOT with B=1 always outputs 0",
                output_value="1'h0"
            ),
        ]
        
        self.optimization_rules["ORNOT_"] = [
            OptimizationRule(
                condition="First input is constant 1",
                action=OptimizationAction.REPLACE,
                reason="ORNOT with A=1 always outputs 1",
                output_value="1'h1"
            ),
            OptimizationRule(
                condition="Second input is constant 1",
                action=OptimizationAction.SIMPLIFY,
                reason="ORNOT with B=1 acts as buffer",
                new_type="BUFFER"
            ),
            OptimizationRule(
                condition="Second input is constant 0",
                action=OptimizationAction.REPLACE,
                reason="ORNOT with B=0 always outputs 1",
                output_value="1'h1"
            ),
        ]

    def is_supported_gate(self, line: str) -> bool:
        """Check if a line contains a supported gate type"""
        line = line.strip()
        return any(line.startswith(gate_name) for gate_name in self.supported_gates.keys())

    def get_gate_type_from_line(self, line: str) -> Optional[str]:
        """Extract gate type from a netlist line"""
        line = line.strip()
        for gate_name in self.supported_gates.keys():
            if line.startswith(gate_name):
                return gate_name
        return None

    def optimize_gate(self, gate_type: str, gate_parts: Dict[str, str], 
                     constant_wires: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """
        Determine if a gate can be optimized based on its inputs
        
        Args:
            gate_type: The type of gate (e.g., "AND_", "OR_")
            gate_parts: Dictionary mapping input names to wire names
            constant_wires: Dictionary of wire names to their constant values
            
        Returns:
            Dictionary with optimization details or None if no optimization possible
        """
        if gate_type not in self.optimization_rules:
            return None
        
        if not self.supported_gates[gate_type].can_optimize:
            return None
        
        # Get the gate definition to understand inputs
        gate_def = self.supported_gates[gate_type]
        
        # Check each optimization rule
        for rule in self.optimization_rules[gate_type]:
            optimization = self._check_optimization_rule(gate_type, gate_parts, constant_wires, rule)
            if optimization:
                return optimization
        
        return None

    def _check_optimization_rule(self, gate_type: str, gate_parts: Dict[str, str], 
                                constant_wires: Dict[str, str], rule: OptimizationRule) -> Optional[Dict[str, Any]]:
        """Check if a specific optimization rule applies to a gate"""
        
        # Get constant input values
        input_values = {}
        for param, wire in gate_parts.items():
            if wire in constant_wires:
                input_values[param] = constant_wires[wire]
        
        # Apply gate-specific optimization logic
        if gate_type in ["AND_", "NAND_"]:
            return self._check_and_nand_optimization(gate_type, gate_parts, input_values, rule)
        elif gate_type in ["OR_", "NOR_"]:
            return self._check_or_nor_optimization(gate_type, gate_parts, input_values, rule)
        elif gate_type in ["XOR_", "XNOR_"]:
            return self._check_xor_xnor_optimization(gate_type, gate_parts, input_values, rule)
        elif gate_type == "NOT_":
            return self._check_not_optimization(gate_parts, input_values, rule)
        elif gate_type == "MUX_":
            return self._check_mux_optimization(gate_parts, input_values, rule)
        elif gate_type in ["ANDNOT_", "ORNOT_"]:
            return self._check_andnot_ornot_optimization(gate_type, gate_parts, input_values, rule)
        
        return None

    def _check_and_nand_optimization(self, gate_type: str, gate_parts: Dict[str, str], 
                                   input_values: Dict[str, str], rule: OptimizationRule) -> Optional[Dict[str, Any]]:
        """Check AND/NAND gate optimizations"""
        is_and = gate_type == "AND_"
        
        # Check for constant 0 input
        if any(val == "1'h0" for val in input_values.values()):
            if rule.condition == "One input is constant 0":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'output_value': "1'h0" if is_and else "1'h1"
                }
        
        # Check for constant 1 input
        if any(val == "1'h1" for val in input_values.values()) and len(input_values) == 1:
            if rule.condition == "One input is constant 1":
                # Get the non-constant input
                non_constant_input = None
                for param, wire in gate_parts.items():
                    if param not in input_values:
                        non_constant_input = wire
                        break
                
                if non_constant_input:
                    return {
                        'action': rule.action.value,
                        'reason': rule.reason,
                        'new_type': "NOT_" if not is_and else "BUFFER",
                        'new_parts': {'A': non_constant_input} if gate_type == "NAND_" else {'A': non_constant_input}
                    }
        
        # Check for same inputs
        input_wires = [wire for param, wire in gate_parts.items() if param in ['A', 'B']]
        if len(set(input_wires)) == 1 and len(input_wires) == 2:
            if rule.condition == "Both inputs are same wire":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'new_type': "NOT_" if not is_and else "BUFFER",
                    'new_parts': {'A': input_wires[0]}
                }
        
        return None

    def _check_or_nor_optimization(self, gate_type: str, gate_parts: Dict[str, str], 
                                 input_values: Dict[str, str], rule: OptimizationRule) -> Optional[Dict[str, Any]]:
        """Check OR/NOR gate optimizations"""
        is_or = gate_type == "OR_"
        
        # Check for constant 1 input
        if any(val == "1'h1" for val in input_values.values()):
            if rule.condition == "One input is constant 1":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'output_value': "1'h1" if is_or else "1'h0"
                }
        
        # Check for constant 0 input
        if any(val == "1'h0" for val in input_values.values()) and len(input_values) == 1:
            if rule.condition == "One input is constant 0":
                # Get the non-constant input
                non_constant_input = None
                for param, wire in gate_parts.items():
                    if param not in input_values:
                        non_constant_input = wire
                        break
                
                if non_constant_input:
                    return {
                        'action': rule.action.value,
                        'reason': rule.reason,
                        'new_type': "NOT_" if not is_or else "BUFFER",
                        'new_parts': {'A': non_constant_input}
                    }
        
        # Check for same inputs
        input_wires = [wire for param, wire in gate_parts.items() if param in ['A', 'B']]
        if len(set(input_wires)) == 1 and len(input_wires) == 2:
            if rule.condition == "Both inputs are same wire":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'new_type': "NOT_" if not is_or else "BUFFER",
                    'new_parts': {'A': input_wires[0]}
                }
        
        return None

    def _check_xor_xnor_optimization(self, gate_type: str, gate_parts: Dict[str, str], 
                                   input_values: Dict[str, str], rule: OptimizationRule) -> Optional[Dict[str, Any]]:
        """Check XOR/XNOR gate optimizations"""
        is_xor = gate_type == "XOR_"
        
        # Check for constant 0 input
        if any(val == "1'h0" for val in input_values.values()) and len(input_values) == 1:
            if rule.condition == "One input is constant 0":
                non_constant_input = None
                for param, wire in gate_parts.items():
                    if param not in input_values:
                        non_constant_input = wire
                        break
                
                if non_constant_input:
                    return {
                        'action': rule.action.value,
                        'reason': rule.reason,
                        'new_type': "BUFFER" if is_xor else "NOT_",
                        'new_parts': {'A': non_constant_input}
                    }
        
        # Check for constant 1 input
        if any(val == "1'h1" for val in input_values.values()) and len(input_values) == 1:
            if rule.condition == "One input is constant 1":
                non_constant_input = None
                for param, wire in gate_parts.items():
                    if param not in input_values:
                        non_constant_input = wire
                        break
                
                if non_constant_input:
                    return {
                        'action': rule.action.value,
                        'reason': rule.reason,
                        'new_type': "NOT_" if is_xor else "BUFFER",
                        'new_parts': {'A': non_constant_input}
                    }
        
        # Check for same inputs
        input_wires = [wire for param, wire in gate_parts.items() if param in ['A', 'B']]
        if len(set(input_wires)) == 1 and len(input_wires) == 2:
            if rule.condition == "Both inputs are same wire":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'output_value': "1'h0" if is_xor else "1'h1"
                }
        
        return None

    def _check_not_optimization(self, gate_parts: Dict[str, str], 
                              input_values: Dict[str, str], rule: OptimizationRule) -> Optional[Dict[str, Any]]:
        """Check NOT gate optimizations"""
        if 'A' in input_values:
            if input_values['A'] == "1'h0" and rule.condition == "Input is constant 0":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'output_value': "1'h1"
                }
            elif input_values['A'] == "1'h1" and rule.condition == "Input is constant 1":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'output_value': "1'h0"
                }
        
        return None

    def _check_mux_optimization(self, gate_parts: Dict[str, str], 
                              input_values: Dict[str, str], rule: OptimizationRule) -> Optional[Dict[str, Any]]:
        """Check MUX gate optimizations"""
        # Check select input
        if 'S' in input_values:
            if input_values['S'] == "1'h0" and rule.condition == "Select is constant 0":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'new_type': "BUFFER",
                    'new_parts': {'A': gate_parts.get('A', '')}
                }
            elif input_values['S'] == "1'h1" and rule.condition == "Select is constant 1":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'new_type': "BUFFER",
                    'new_parts': {'A': gate_parts.get('B', '')}
                }
        
        # Check if both data inputs are the same
        if gate_parts.get('A') == gate_parts.get('B') and rule.condition == "Both data inputs are same wire":
            return {
                'action': rule.action.value,
                'reason': rule.reason,
                'new_type': "BUFFER",
                'new_parts': {'A': gate_parts.get('A', '')}
            }
        
        # Check for specific constant patterns
        a_val = input_values.get('A')
        b_val = input_values.get('B')
        
        if (a_val == "1'h0" and b_val == "1'h1" and 
            rule.condition == "Input A is constant 0 and input B is constant 1"):
            return {
                'action': rule.action.value,
                'reason': rule.reason,
                'new_type': "BUFFER",
                'new_parts': {'A': gate_parts.get('S', '')}
            }
        
        if (a_val == "1'h1" and b_val == "1'h0" and 
            rule.condition == "Input A is constant 1 and input B is constant 0"):
            return {
                'action': rule.action.value,
                'reason': rule.reason,
                'new_type': "NOT_",
                'new_parts': {'A': gate_parts.get('S', '')}
            }
        
        return None

    def _check_andnot_ornot_optimization(self, gate_type: str, gate_parts: Dict[str, str], 
                                       input_values: Dict[str, str], rule: OptimizationRule) -> Optional[Dict[str, Any]]:
        """Check ANDNOT/ORNOT gate optimizations"""
        is_andnot = gate_type == "ANDNOT_"
        
        # Check first input (A)
        if 'A' in input_values:
            if is_andnot and input_values['A'] == "1'h0" and rule.condition == "First input is constant 0":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'output_value': "1'h0"
                }
            elif not is_andnot and input_values['A'] == "1'h1" and rule.condition == "First input is constant 1":
                return {
                    'action': rule.action.value,
                    'reason': rule.reason,
                    'output_value': "1'h1"
                }
        
        # Check second input (B)
        if 'B' in input_values:
            b_val = input_values['B']
            
            if is_andnot:
                if b_val == "1'h0" and rule.condition == "Second input is constant 0":
                    return {
                        'action': rule.action.value,
                        'reason': rule.reason,
                        'new_type': "BUFFER",
                        'new_parts': {'A': gate_parts.get('A', '')}
                    }
                elif b_val == "1'h1" and rule.condition == "Second input is constant 1":
                    return {
                        'action': rule.action.value,
                        'reason': rule.reason,
                        'output_value': "1'h0"
                    }
            else:  # ORNOT
                if b_val == "1'h1" and rule.condition == "Second input is constant 1":
                    return {
                        'action': rule.action.value,
                        'reason': rule.reason,
                        'new_type': "BUFFER",
                        'new_parts': {'A': gate_parts.get('A', '')}
                    }
                elif b_val == "1'h0" and rule.condition == "Second input is constant 0":
                    return {
                        'action': rule.action.value,
                        'reason': rule.reason,
                        'output_value': "1'h1"
                    }
        
        return None

    def get_supported_gate_prefixes(self) -> tuple:
        """Get tuple of supported gate prefixes for backward compatibility"""
        return tuple(self.supported_gates.keys())

    def print_gate_library_info(self) -> None:
        """Print information about the gate library"""
        print(f"\nGate Library Information:")
        print(f"Supported gates: {len(self.supported_gates)}")
        
        combinational_gates = [name for name, defn in self.supported_gates.items() 
                             if defn.function_type == "combinational"]
        sequential_gates = [name for name, defn in self.supported_gates.items() 
                          if defn.function_type == "sequential"]
        
        print(f"Combinational gates: {len(combinational_gates)}")
        print(f"Sequential gates: {len(sequential_gates)}")
        
        optimizable_gates = [name for name, defn in self.supported_gates.items() 
                           if defn.can_optimize]
        print(f"Optimizable gates: {len(optimizable_gates)}")
        
        total_rules = sum(len(rules) for rules in self.optimization_rules.values())
        print(f"Total optimization rules: {total_rules}")

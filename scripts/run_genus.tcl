#tcl script used to to take in gate ne
#How to use:
#   ./genus -f /full/path/to/run_genus.tcl
# Load the technology library
set_db library /path/to/your/techlib.lib

# Read gate definitions (your library Verilog)
read_hdl /path/to/your/stdcells.v

# Now read your gate-level netlist (uses those gates)
read_hdl -gate bespoke.v

# Elaborate top module
elaborate darkriscv

# Continue synthesis flow
ungroup -all -flatten
set_db syn_map_effort high
syn_generic
syn_map
syn_opt

# Reports and write out mapped netlist
report_area
report_design
write_hdl > darkriscv_mapped.v

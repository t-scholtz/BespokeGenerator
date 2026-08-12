# =========================================
# Genus synthesis script
# Usage: genus -files process_netlists.tcl
# =========================================

# ---- Input settings ----
set input_netlist "netlist.v"
# top_module can be overridden by a wrapper script (see gen_data.py)
if {![info exists top_module]} {
    set top_module "picorv32"
}

# ---- Tech + lib setup ----
set tech_lib     "lib/tcbn65gplusbc0d88.lib"
set sim_cells    "lib/simcells.v"
set results_dir  "./results"

# Create results dir if not exists
file mkdir $results_dir

# ---- Reset design ----
if {[get_db designs] != ""} {
    delete_obj [get_db designs]
}

# ---- Setup libraries ----
set_db lib_search_path "."
set_db target_library  $tech_lib
set_db link_library    $tech_lib

# ---- Read source RTL/netlist ----
read_hdl $sim_cells
read_hdl $input_netlist

# ---- Elaborate ----
elaborate $top_module

# ---- Generic + mapping ----
set_db syn_generic_effort low
syn_generic
set_db syn_map_effort low
syn_map
syn_opt

# ---- Write outputs ----
write_hdl > $results_dir/${top_module}_synth.v
write_sdf > $results_dir/${top_module}.sdf

# ---- Standard reports ----
report_area   > $results_dir/area.rpt
report_power  > $results_dir/power.rpt
report_gates  > $results_dir/cell_usage.rpt
exit

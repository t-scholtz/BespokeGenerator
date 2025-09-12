#!/usr/bin/env python3
import os
import shutil
import subprocess

# Paths
NETLIST_DIR = "netLists"
RESULTS_DIR = "results"
DATA_DIR = "data"
TCL_SCRIPT = "process_netlists.tcl"

def run_genus_for_netlists():

    # Iterate over all netlists
    for fname in os.listdir(NETLIST_DIR):
        fpath = os.path.join(NETLIST_DIR, fname)

        # Skip non-files
        if not os.path.isfile(fpath):
            continue

        # Copy file as "netlist.v"
        shutil.copy(fpath, "netlist.v")
        print("\n=== Running Genus for "+fname+" ===")

        # Run Genus
        try:
            os.system(
                "genus -f "+ TCL_SCRIPT
            )
        except subprocess.CalledProcessError as e:
            print("Genus failed on "+fname+" with error: "+e)
            continue

        # Rename results dir
        new_results_dir = os.path.join(DATA_DIR,os.path.splitext(fname)[0]+"_results")

        if os.path.exists(new_results_dir):
            shutil.rmtree(new_results_dir)  # Remove old if exists

        shutil.move(RESULTS_DIR, new_results_dir)
        print("Results for "+fname+" saved to "+ new_results_dir)


if __name__ == "__main__":
    run_genus_for_netlists()

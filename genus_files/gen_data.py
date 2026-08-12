#!/usr/bin/env python
import os
import re
import shutil
import subprocess

# Paths
NETLIST_DIR = "netLists"
RESULTS_DIR = "results"
DATA_DIR    = "data"
TCL_SCRIPT  = "process_netlists.tcl"

# Files/dirs that Genus creates and we don't need
GENUS_JUNK_FILES = [".rs_tims.tstamp", "netlist.v", "run_config.tcl"]
GENUS_JUNK_GLOBS = ["genus.log*", "genus.cmd*"]
GENUS_JUNK_DIRS  = ["fv"]


def get_top_module(vfile):
    """Return the first module name declared in a Verilog file."""
    with open(vfile) as f:
        for line in f:
            m = re.search(r'^\s*module\s+(\w+)', line)
            if m:
                return m.group(1)
    return None


def cleanup_genus_files():
    """Delete log/cmd/tstamp junk that Genus leaves behind."""
    for fname in GENUS_JUNK_FILES:
        if os.path.exists(fname):
            os.remove(fname)

    # Handle wildcard patterns (genus.log, genus.log1, genus.cmd, genus.cmd1...)
    for entry in os.listdir("."):
        for pat in GENUS_JUNK_GLOBS:
            prefix = pat.rstrip("*")
            if entry.startswith(prefix):
                os.remove(entry)
                break

    for d in GENUS_JUNK_DIRS:
        if os.path.isdir(d):
            shutil.rmtree(d)


def run_genus_for_netlists():
    if not os.path.isdir(DATA_DIR):
        os.makedirs(DATA_DIR)

    netlists = sorted(
        f for f in os.listdir(NETLIST_DIR)
        if os.path.isfile(os.path.join(NETLIST_DIR, f)) and f.endswith(".v")
    )

    if not netlists:
        print("No .v files found in " + NETLIST_DIR)
        return

    for fname in netlists:
        fpath = os.path.join(NETLIST_DIR, fname)
        name  = os.path.splitext(fname)[0]

        top_module = get_top_module(fpath)
        if not top_module:
            print("[SKIP] Could not detect top module in" + fname)
            continue

        print("\n=== Running Genus for "+fname+"  (top: "+top_module+") ===")

        # Place netlist where the TCL script expects it
        shutil.copy(fpath, "netlist.v")

        # Write a small wrapper that sets top_module then sources the real script
        with open("run_config.tcl", "w") as f:
            f.write('set top_module "'+top_module+'"\n')
            f.write('source '+TCL_SCRIPT+'\n')

        retcode = subprocess.call(["genus", "-f", "run_config.tcl"])

        if retcode != 0:
            print("[WARN] Genus returned non-zero for "+fname)

        # Move results to data/<name>/  (overwrite if already exists)
        out_dir = os.path.join(DATA_DIR, name)
        if os.path.isdir(RESULTS_DIR):
            if os.path.exists(out_dir):
                shutil.rmtree(out_dir)
            shutil.move(RESULTS_DIR, out_dir)
            print("Results saved to "+out_dir)
        else:
            print("[WARN] No results dir found after running "+fname)

        cleanup_genus_files()


if __name__ == "__main__":
    run_genus_for_netlists()

# BespokeGenerator: gate-level analysis and cut-and-stitch

Simulates test vectors on a synthesized netlist, finds the gates that never
toggle, removes them, and checks the result against the original core.

| Path | Purpose |
|---|---|
| `hw/cores/<arch>/<core>/` | RTL, build files, and the generated netlist for each core |
| `hw/testbench/` | Shared Icarus Verilog testbench |
| `scripts/bespoke_gen.py` | Runs simulation, cut-and-stitch, resynthesis and verification |
| `scripts/snip.py` | Parses VCD activity and rewrites the netlist |
| `scripts/fuzzer.py` | Compares bespoke and original cores on random inputs |
| `genus_files/` | Optional area and power flow; requires Cadence Genus and your own library |

Normally this is driven from the repository root with `recast.py bespoke`. To
run it directly from this directory:

```bash
python3 scripts/bespoke_gen.py riscvim picorv32 syn
```

The arguments are the core's architecture folder, the core name, and the vector
subdirectory (`syn` or `path`). Test vectors are read from
`bespoke_gen/testFiles/<arch>/<target>/`.

| Variable | Purpose |
|---|---|
| `BESPOKE_TESTFILES` | Alternative vector directory |
| `BESPOKE_TARGETS` | Comma-separated targets to run |
| `BESPOKE_RESULTS` | Output directory |
| `BESPOKE_WORKERS` | Parallel simulations per target |
| `FUZZER_WORKERS` | Parallel equivalence runs |

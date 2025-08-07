# === CONFIGURATION ===
PICO		= hw/processor/picorv32
DARK		= hw/processor/darkRisc
CPU			= $(DARK)
NETLIST     = hw/gateNetList/pico_gate_netlist
override SRC ?= testFiles/finite/fib
SRC_DIR := $(SRC)/source
TEST_DIR := $(SRC)/tests
SRC_FILES = $(wildcard $(SRC_DIR)/*.c)
SRC_OBJS = $(patsubst $(SRC_DIR)/%.c, output/%.o, $(SRC_FILES))
NAME 		:= $(basename $(notdir $(SRC)))
MEMORY      = hw/processor/memory.v
LIBRARY     = hw/processor/simcells.v
TESTBENCH   = hw/processor/testbench.v
LINKER      = buildFiles/linker.ld
START		= buildFiles/start.S
BASE		?= hw/gateNetList/base.v
LIB         = buildFiles/lib.c
LIBH        = buildFiles/lib.h

# === TARGET FILES ===	
BESPOKE     ?= $(NETLIST)_bespoke.v
SIM         = hw/processor/sim
ELF         = output/source.elf
HEX         = output/source.hex
OBJ_START   = output/start.o
OBJ_SRC     = output/source.o
OBJ_LIB		= output/lib.o

# === Ensure output directory exists ===
$(shell mkdir -p output)

# === Pass in test dir via SRC=testFiles/EmbeddedSensors/Div where Div contains source/ and tests/ === 
test:
	@if [ ! -d "$(SRC_DIR)" ]; then echo "Error: Source directory $(SRC_DIR) not found"; exit 1; fi
	@if [ -z "$(SRC_FILES)" ]; then echo "Error: No C files found in $(SRC_DIR)"; exit 1; fi
	@if [ ! -d "$(TEST_DIR)" ]; then echo "Error: Test directory $(TEST_DIR) not found"; exit 1; fi
	@rm -rf output/*.hex output/*.o hw/processor/*.hex
	@make compile 
	@cp $(NETLIST).v hw/gateNetList/base.v 

# === Synthesize Gate-Level Netlist ===
hardware: $(NETLIST).v
	@cp $(NETLIST).v hw/gateNetList/base.v 
	
$(NETLIST).v: buildFiles/synth.ys
	@yosys -s buildFiles/synth.ys
	@bash scripts/clean_netList.sh $(NETLIST).v
	@rm -f $(NETLIST).v.tmp

# === Run targets ===
run_bespoke:
	@make run BASE=hw/gateNetList/bespoke.v

run_netlist: 
	@make run BASE=$(NETLIST).v

run_cpu: $(TESTBENCH) $(MEMORY) $(CPU).v
	@rm -rf output/waveform.vcd output/memory_dump.hex
	@iverilog -o $(SIM) $(TESTBENCH) $(MEMORY) $(CPU).v
	@echo "Start time: $$(date)"
	@vvp $(SIM)
	@echo "End time: $$(date)"

run: $(TESTBENCH) $(MEMORY) $(LIBRARY) $(BASE)
	@rm -rf output/waveform.vcd output/memory_dump.hex
	@iverilog -o $(SIM) $(TESTBENCH) $(MEMORY) $(LIBRARY) $(BASE)
	@echo "Start time: $$(date)"
	@vvp $(SIM)
	@echo "End time: $$(date)"

# === Synthesize bespoke version of processor based on wavefile in output ===
bespoke:
	@python3 scripts/snip.py
	@yosys -s buildFiles/rebuild.ys
	@bash scripts/clean_netList.sh hw/gateNetList/clean_bespoke.v
	@mv hw/gateNetList/clean_bespoke.v hw/gateNetList/bespoke.v
	@rm -rf hw/gateNetList/clean_bespoke.v
	
# === Compilation process ===
compile: $(HEX)
	@echo "Compiling $(NAME) with $(words $(SRC_FILES)) C files from $(SRC)"

# === Compile startup obj code ===
$(OBJ_START): $(START)
	@echo "Compiling startup code: $<"
	@riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -o $@ $<

# === Individual source file compilation rule ===
$(SRC_OBJS): output/%.o: $(SRC_DIR)/%.c
	@echo "Compiling source file: $<"
	@riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -nostdlib -I buildFiles -o $@ $<

# === Compile lib.c separately ===
$(OBJ_LIB): $(LIB)
	@echo "Compiling library: $<"
	@riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -nostdlib -I buildFiles -o $@ $<

# === Link everything into ELF ===
$(ELF): $(OBJ_START) $(OBJ_LIB) $(SRC_OBJS)
	@echo "Linking ELF: $@"
	@echo "Linking objects: $^"
	@riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -nostdlib -T $(LINKER) -o $@ $^

# === Convert ELF to HEX ===
$(HEX): $(ELF)
	@echo "Converting to HEX: $@"
	@riscv-none-elf-objcopy -O verilog $< $@
	@bash scripts/mem_format.sh $@

# === Clean Everything ===
clean: clean_results clean_build

clean_build:
	@rm -rf *.vcd *.elf *.hex *.o
	@if [ -f $(NETLIST).v ]; then mv $(NETLIST).v $(NETLIST).tmp; fi
	@rm -rf hw/processor/sim hw/gateNetList/*.v
	@if [ -f $(NETLIST).tmp ]; then mv $(NETLIST).tmp $(NETLIST).v; fi
	@rm -rf output/*

clean_results:
	@rm -rf output/* results
	@mkdir -p output/data

# Debug target to show variables
debug:
	@echo "SRC: $(SRC)"
	@echo "SRC_DIR: $(SRC_DIR)"
	@echo "SRC_FILES: $(SRC_FILES)"
	@echo "SRC_OBJS: $(SRC_OBJS)"
	@echo "NAME: $(NAME)"
	@echo "Checking directory: ls -la $(SRC_DIR)/"
	@ls -la $(SRC_DIR)/ 2>/dev/null || echo "Directory $(SRC_DIR) does not exist"

.PHONY: test hardware run_bespoke run_netlist run_cpu run bespoke compile clean clean_build clean_results debug
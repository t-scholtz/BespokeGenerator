# === CONFIGURATION ===
PICO		= hw/processor/picorv32
NETLIST     = hw/gateNetList/pico_gate_netlist
SRC 		?= testFiles/finite/fib 	# Default test directory if not passed
SRC_DIR 	:= $(SRC)/source# Source code directory within test
TEST_DIR 	:= $(SRC)/tests# Test inputs directory within test
SRC_FILES 	:= $(wildcard $(SRC_DIR)/*.c)
NAME 		:= $(basename $(notdir $(SRC)))
MEMORY      = hw/processor/memory.v
LIBRARY     = hw/processor/simcells.v
TESTBENCH   = hw/processor/testbench.v
LINKER      = buildFiles/linker.ld
START		= buildFiles/start.S
BASE		?= hw/gateNetList/base.v

# === TARGET FILES ===
BESPOKE		?= $(NETLIST)_bespoke.v
SIM		    = hw/processor/sim
ELF         = output/source.elf
HEX         = output/source.hex
OBJ_START	= output/start.o
OBJ_SRC		= output/source.o
# Individual object files for each C source
OBJ_FILES   = $(patsubst $(SRC_DIR)/%.c,output/%.o,$(SRC_FILES))

# === Actions ===
# clean - clean up everythin
# clean_build - clean all files related to build a bespoke processor
# clean_results - clean all the result realted files that are generate when running tests
# hardware - build a netlist from the processor
# compile - compile a given test dir (SRC=testFiles/EmbeddedSensors/Div) into the execuable .hex
# test - run the given test dir set
# tests - compile all test under testFiles
# bespoke - buld a bespoke processor based on the current .hex file

# === BUILD CODE INTO RAM FORMAT TO MAKE IT RUNNABLE ===
# === Compile test source code with startup source code, link them together and ===

# === Pass in test dir via SRC=testFiles/EmbeddedSensors/Div where Div contains source/ and tests/ === 
test:
	@if [ ! -d "$(SRC_DIR)" ]; then echo "Error: Source directory $(SRC_DIR) not found"; exit 1; fi
	@if [ ! -d "$(TEST_DIR)" ]; then echo "Error: Test directory $(TEST_DIR) not found"; exit 1; fi
	@rm -rf output/*.hex output/*.o hw/processor/*.hex
	@make compile 
	@cp $(NETLIST).v hw/gateNetList/base.v 

# === Synthesize Gate-Level Netlist ===
hardware: buildFiles/synth.ys $(NETLIST).v
	@cp $(NETLIST).v hw/gateNetList/base.v 
	
$(NETLIST).v:
	@yosys -s buildFiles/synth.ys
	@bash scripts/clean_netList.sh $(NETLIST).v
	@rm -f $(NETLIST).v.tmp
# === === === === === === ===

run_bespoke:
	@make run BASE=hw/gateNetList/bespoke.v

run_netlist: 
	@make run BASE=$(NETLIST).v

run_cpu:$(TESTBENCH) $(MEMORY) $(PICO).v
	@rm -rf output/wavefrom.vcd output/memory_dump.hex
	@iverilog -o $(SIM) $(TESTBENCH) $(MEMORY) $(PICO).v
	@echo "Start time: $$(date)"
	@vvp $(SIM)
	@echo "End time: $$(date)"


run: $(TESTBENCH) $(MEMORY) $(LIBRARY) $(BASE)
	@rm -rf output/wavefrom.vcd output/memory_dump.hex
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
compile: $(HEX) $(OBJ_START) $(OBJ_SRC) 
	@echo "Compiling $(NAME) with $(words $(SRC_FILES)) C files from $(SRC_DIR)"

# === Compile startup obj code ===
$(OBJ_START): $(START)
	@riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -o $@ $<

# === Combine all individual object files into source.o ===
$(OBJ_SRC):
	@riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -nostdlib -o  $@ $(SRC_DIR)/*.c

# === link source and start obj files into elf ===
$(ELF):  $(OBJ_START) $(OBJ_SRC) $(LINKER)
	@riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -nostdlib -T $(LINKER) -o $@ $(OBJ_START) $(OBJ_SRC)

# === Convert ELF to HEX ===
$(HEX): $(ELF)
	@riscv-none-elf-objcopy -O verilog $< $@
	@bash scripts/mem_format.sh $@
# === === === === === === ===

# === Clean Everything ===
clean:
	make clean_results
	make clean_build
	

clean_build:
	rm -rf *.vcd *.elf *.hex *.o
	mv $(NETLIST).v $(NETLIST).tmp
	rm -rf hw/processor/sim hw/gateNetList/*.v
	mv $(NETLIST).tmp $(NETLIST).v
	rm output/*

clean_results:
	rm -rf output/* results
	mkdir output/data
# === CONFIGURATION ===
PICO		= hw/processor/picorv32
CPU         = hw/gateNetList/original
SRC 		?= testFiles/finite/fib 	# Default source if not passed
SRC_FILE 	:= $(wildcard $(SRC)/*.c)
NAME 		:= $(basename $(notdir $(SRC_FILE)))
MEMORY      = hw/processor/memory.v
LIBRARY     = hw/processor/simcells.v
TESTBENCH   = hw/processor/testbench.v
LINKER      = buildFiles/linker.ld
START		= buildFiles/start.S
BASE		?= hw/gateNetList/base.v

# === TARGET FILES ===
BESPOKE		?= $(CPU)_bespoke.v
SIM		    = hw/processor/sim
ELF         = output/source.elf
HEX         = output/source.hex
OBJ_START	= output/start.o
OBJ_SRC		= output/source.o

# === Actions ===
# clean - clean up everythin
# clean_build - clean all files related to build a bespoke processor
# clean_results - clean all the result realted files that are generate when running tests
# hardware - build a netlist from the processor
# compile - compile a given file into the execuable .hex
# test - run the given test dir set
# tests - compile all test under testFiles
# bespoke - buld a bespoke processor based on the current .hex file

# === BUILD CODE INTO RAM FORMAT TO MAKE IT RUNNABLE ===
# === Compile test source code with startup source code, link them together and ===

# === Pass in test dir vir SRC=eample/  where example contians example.c and input.hex === 
test:
	@rm -rf output/*.hex hw/processor/*.hex
	@make compile 
	@cp $(SRC)/input.hex hw/processor/input.hex
	@cp hw/gateNetList/original.v hw/gateNetList/base.v 

# === Synthesize Gate-Level Netlist ===
hardware: buildFiles/synth.ys $(CPU).v
	@cp hw/gateNetList/original.v hw/gateNetList/base.v 
	

$(CPU).v:
	@yosys -s buildFiles/synth.ys
	@bash scripts/clean_netList.sh $(CPU).v
	@rm -f $(CPU).v.tmp
# === === === === === === ===

run: $(TESTBENCH) $(MEMORY) $(LIBRARY) $(BASE)
	@rm -rf output/wavefrom.vcd output/memory_dump.hex
	@iverilog -o $(SIM) $(TESTBENCH) $(MEMORY) $(LIBRARY) $(BASE)
	@echo "Start time: $$(date)"
	@vvp $(SIM)
	@echo "End time: $$(date)"

snip:
	@python3 scripts/snip.py
	@yosys -s buildFiles/rebuild.ys
	@bash scripts/clean_netList.sh hw/gateNetList/clean_bespoke.v
	@mv hw/gateNetList/clean_bespoke.v hw/gateNetList/bespoke.v
	@rm -rf hhw/gateNetList/clean_bespoke.v

# === Synthesize bespoke version of processor ===
bespoke: buildFiles/synth.ys $(BASE)
	make run
	make snip
	

# === Compilation process ===
compile: $(HEX) $(OBJ_START) $(OBJ_START) 
	@echo "Compiling $(NAME)"

# === Compile startup obj code ===
$(OBJ_START): $(START)
	@riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -o $@ $<

# === Compile target obj code ===
$(OBJ_SRC): $(SRC_FILE)
	@riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -nostdlib -o $@ $<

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
	@make clean_build
	@make clean_results

clean_build:
	@rm -rf *.vcd *.elf *.hex *.o
	@rm -rf hw/processor/sim hw/gateNetList/*

clean_results:
	@rm -rf output/* results
	@mkdir output/data

# === CONFIGURATION ===
PICO		= processor/picorv32
CPU         = processor/picorv32_gatelevel
SRC 		?= testFiles/finite/fib.c	# Default source if not passed
CLEAN_SRC 	:= $(subst $(\t),,$(SRC))
NAME 		:= $(strip $(basename $(notdir $(CLEAN_SRC))))
MEMORY      = processor/memory.v
LIBRARY     = processor/simcells.v
TESTBENCH   = processor/testbench.v
LINKER      = buildFiles/linker.ld
START		= buildFiles/start.S
BASE		= processor/base.v

# === TARGET FILES ===
BESPOKE		?= $(CPU)_bespoke.v
SIM_OUT     = simv
ELF         = output/$(NAME).elf
HEX         = output/source.hex
OBJ_START	= output/start.o
OBJ_SRC		= output/source.o

# === Targets ===

# === BUILD CODE INTO RAM FORMAT TO MAKE IT RUNNABLE ===
# === Compile test source code with startup source code, link them together and ===
test: $(HEX) $(OBJ_START) $(START) $(SRC)

# === Compile startup obj code ===
$(OBJ_START): $(START)
	riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -o $@ $<

# === Compile target obj code ===
$(OBJ_SRC): $(SRC)
	riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -nostdlib -o $@ $<

# === link source and start obj files into elf ===
$(ELF):  $(OBJ_START) $(OBJ_SRC) $(LINKER)
	riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -nostdlib -T $(LINKER) -o $@ $(OBJ_START) $(OBJ_SRC)

# === Convert ELF to HEX ===
$(HEX): $(ELF)
	riscv-none-elf-objcopy -O verilog $< $@
	bash scripts/mem_format.sh $@
# === === === === === === ===


# === Synthesize Gate-Level Netlist ===
hardware: buildFiles/synth.ys
	yosys -s buildFiles/synth.ys
	@bash scripts/clean_netList.sh $(CPU).v
	@rm -f $(CPU).v.tmp
	@cp processor/picorv32_gatelevel.v processor/base.v 
# === === === === === === ===

run: $(TESTBENCH) $(MEMORY) $(LIBRARY) $(BASE)
	iverilog -o processor/sim $(TESTBENCH) $(MEMORY) $(LIBRARY) $(BASE)
	@echo "Start time: $$(date)"
	vvp processor/sim
	@echo "End time: $$(date)"

# === Synthesize bespoke version of processor ===
bespoke: buildFiles/synth.ys $(BASE)
	@rm -rf output/wavefrom.vcd output/memory_dump.hex
	iverilog -o processor/sim $(TESTBENCH) $(MEMORY) $(LIBRARY) $(BASE)
	@echo "Start time: $$(date)"
	vvp processor/sim
	@echo "End time: $$(date)"
	@python3 scripts/snip.py
	@yosys -s buildFiles/rebuild.ys
	@bash scripts/clean_netList.sh processor/clean_bespoke.v
	@mv processor/clean_bespoke.v processor/bespoke.v


$(CPU).v:
	hardware

# === Clean Everything ===
clean:
	@rm -rf *.vcd *.elf *.hex *.o
	@rm -rf  $(SIM_OUT) processor/sim output/*
	@rm -rf processor/base.v processor/bespoke.v
	@mkdir output/data

# === debug features ===

# === dump elf contents ===
elf_dump: *.elf
	riscv-none-elf-objdump -d -s output/*.elf

# === Compile asmbelly file into code ===
asm: source.s
	riscv-none-elf-as -march=rv32im -o source.o source.s
	riscv-none-elf-ld -T firmware/linker.ld -o firmware.elf source.o
	riscv-none-elf-objcopy -O verilog  firmware.elf source.hex
	bash scripts/mem_format.sh source.hex 


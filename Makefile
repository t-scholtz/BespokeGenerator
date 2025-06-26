# === CONFIGURATION ===
TOP         = processor/top
CPU         = processor/picorv32_gatelevel
MEMORY      = processor/memory.v
SRC         = source
VERILOGS    = $(CPU).v
LIBRARY     = simple_lib.v
TESTBENCH   = processor/testbench.v
SIM_OUT     = simv
LINKER      = buildFiles/linker.ld
START		= buildFiles/start.S
ELF         = $(SRC).elf
HEX         = $(SRC).hex

# === DEFAULT TARGET ===
all: hardware $(SIM_OUT) $(HEX)

# === Compile test code ===
code: $(HEX)

# === Compile asmbelly file into code ===
asm: source.s
	riscv-none-elf-as -march=rv32im -o source.o source.s
	riscv-none-elf-ld -T firmware/linker.ld -o firmware.elf source.o
	riscv-none-elf-objcopy -O verilog  firmware.elf source.hex
	bash scripts/mem_format.sh source.hex 

# === dump elf contents ===
elf_dump: *.elf
	riscv-none-elf-objdump -d -s *.elf

# === Compile startup code ===
start.o: $(START)
	riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -o $@ $<
# === Compile target code ===
source.o: $(SRC).c
	riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -c -nostdlib -o $@ $<

# === Link the source program with startup seqeunce in elf ===
$(ELF): start.o source.o $(LINKER)
	riscv-none-elf-gcc -march=rv32im -mabi=ilp32 -nostdlib -T $(LINKER) -o $@ start.o source.o

# === Convert ELF to HEX ===
$(HEX): $(ELF)
	riscv-none-elf-objcopy -O verilog $< $@
	bash scripts/mem_format.sh $@

# $(HEX): $(ELF) FIRMWARE/TOOLS/firmware_words 
# 	FIRMWARE/TOOLS/firmware_words  $< -ram $(RAM_SIZE) -max_addr 65535 -out $@
# 	cp $@ $(FIRMWARE_DIR)/firmware.hex
# 	echo $@ > $(FIRMWARE_DIR)/firmware.txt

FIRMWARE/TOOLS/firmware_words: FIRMWARE/TOOLS/firmware_words.cpp
	gcc -o FIRMWARE/TOOLS/firmware_words  FIRMWARE/TOOLS/firmware_words.cpp

# === Icarus Verilog Compilation ===
$(SIM_OUT): $(TOP).v $(VERILOGS) $(LIBRARY) $(MEMORY) $(TESTBENCH)
	iverilog -g2012 -o $@ $^

# === Run Simulation ===
run: $(HEX) $(SIM_OUT)
	vvp $(SIM_OUT)

# === Synthesize Gate-Level Netlist ===
hardware: buildFiles/synth.ys
	yosys -s buildFiles/synth.ys
	bash buildFiles/clean_netList.sh $(CPU).v
	rm -f $(CPU).v.tmp

# === Clean Everything ===
clean:
	rm -rf *.vcd *.elf *.hex *.o
	rm -rf  $(SIM_OUT) processor/sim processor/*.hex


# === Full Rebuild and Simulate ===
rebuild: clean all run

# ----------- Configurable Parameters -----------
ARCH ?= msp430
CORE ?= openMSP430

# ----------- Directories -----------
TESTBENCH_DIR := hw/testbench
ARCH_DIR := hw/cores/$(ARCH)
CORE_DIR := $(ARCH_DIR)/$(CORE)
BUILD_FILES_DIR := $(CORE_DIR)/buildFiles
CORE_FILES_DIR := $(CORE_DIR)/coreFiles
NETLIST_DIR := $(CORE_DIR)/netlist
OUTPUT_DIR := output
LIB_DIR := hw/lib
SCRIPTS := scripts

# ----------- Common Files -----------
TESTBENCH := $(TESTBENCH_DIR)/testbench.v
CPU_INTERFACE := $(BUILD_FILES_DIR)/cpu_interface.v
MEMORY_MODULE := $(BUILD_FILES_DIR)/memory.v
NETLIST := $(NETLIST_DIR)/netlist.v
SIMCELLS := $(LIB_DIR)/simcells.v
NETLIST_GEN := $(BUILD_FILES_DIR)/gen_netlist.ys
NETLIST_CLEAN := $(BUILD_FILES_DIR)/clean_netlist.ys
BESPOKE := $(NETLIST_DIR)/bespoke.v
CLEAN_BESPOKE := $(NETLIST_DIR)/clean_bespoke.v
WAVEFORM := output/waveform.vcd

# ----------- Load Core-Specific Configuration -----------
CONFIG_FILE := $(BUILD_FILES_DIR)/config.mk
ifneq ($(wildcard $(CONFIG_FILE)),)
    include $(CONFIG_FILE)
    $(info Loading configuration from $(CONFIG_FILE))
else
    $(info No config.mk found for $(CORE), using defaults)
    # Default fallback configuration
    CORE_INCLUDE_DIRS ?= -I $(CORE_FILES_DIR) -I $(BUILD_FILES_DIR)
    CORE_FILES ?= $(shell find $(CORE_FILES_DIR) -name "*.v" 2>/dev/null)
    BUILD_FILES ?= $(shell find $(BUILD_FILES_DIR) -name "*.v" 2>/dev/null)
	BIT_SIZE ?= 32
endif

# ----------- Default Configuration (Override Protection) -----------
CORE_SIM_FLAGS ?= 
CORE_DEFINES ?= 

# ----------- Tools -----------
SIM := iverilog
VVP := vvp
VVP_FLAGS :=

# ----------- Output Files -----------
CORE_VVP := $(OUTPUT_DIR)/$(CORE)_core.vvp
NET_VVP := $(OUTPUT_DIR)/$(CORE)_netlist.vvp
BESPOKE_VPP := $(OUTPUT_DIR)/$(CORE)_bespoke.vvp

# ----------- Targets -----------
.PHONY: all build test netlist clean debug list check

all: rtl

build: $(CORE_VVP) $(NET_VVP)

# ----------- Build VPP Executables -----------
core: $(CORE_VVP)
$(CORE_VVP): $(TESTBENCH) $(CORE_FILES) $(BUILD_FILES) | $(OUTPUT_DIR)
	@echo "Compiling $(CORE) RTL simulation"
	@echo "Core files: $(words $(CORE_FILES)) files"
	@echo "Build files: $(words $(BUILD_FILES)) files"
	$(SIM) $(CORE_INCLUDE_DIRS) $(CORE_SIM_FLAGS) $(CORE_DEFINES) -o $@ $^

net: $(NET_VVP)
$(NET_VVP): $(TESTBENCH) $(BUILD_FILES) $(NETLIST) $(SIMCELLS) | $(OUTPUT_DIR)
	@echo "Compiling $(CORE) netlist simulation"
	$(SIM) $(CORE_INCLUDE_DIRS) -o $@ $^

$(BESPOKE_VPP): $(TESTBENCH) $(BUILD_FILES) $(BESPOKE) $(SIMCELLS) | $(OUTPUT_DIR)
	@echo "Compiling $(CORE) netlist simulation"
	$(SIM) $(CORE_INCLUDE_DIRS) -o $@ $^

# ----------- Build Netlist From RTL -----------
$(NETLIST): $(CORE_FILES) $(NETLIST_GEN) | $(NETLIST_DIR)
	@echo "Generating netlist from RTL"
	yosys -s $(NETLIST_GEN)
	@bash $(SCRIPTS)/clean_netList.sh $(NETLIST)

# ----------- Main Targets -----------
rtl: $(CORE_VVP)
	@echo "Running $(CORE) RTL simulation"
	$(VVP) $(CORE_VVP) $(VVP_FLAGS)

netlist: $(NET_VVP)
	@echo "Running $(CORE) netlist simulation"
	$(VVP) $(NET_VVP) $(VVP_FLAGS)

bespoke: $(BESPOKE_VPP)
	@echo "Running $(CORE) bespoke simulation"
	$(VVP) $(BESPOKE_VPP) $(VVP_FLAGS)

clean_bespoke: $(NETLIST) $(WAVEFORM)
	yosys -s $(NETLIST_CLEAN)
	mv $(CLEAN_BESPOKE) $(BESPOKE)
	bash $(SCRIPTS)/clean_netList.sh $(BESPOKE)

clean:
	@echo "Cleaning output directory"
	@rm -rf $(OUTPUT_DIR)
	@rm -rf bespoke_gen/temp/*
	@rm -rf fuzzer/output/*
 
# ----------- Misc -----------
test: $(CORE_VVP) $(NET_VVP)
	@python3 $(SCRIPTS)/tester.py $(CORE_VVP) $(NET_VVP) $(BIT_SIZE) --arch $(ARCH) --core $(CORE)

# Alternative: If you want to test only specific programs
test-filter: $(CORE_VVP) $(NET_VVP)
	@python3 $(SCRIPTS)/tester.py $(CORE_VVP) $(NET_VVP) $(BIT_SIZE) --arch $(ARCH) --core $(CORE) --filter $(FILTER)

# Example usage:
# make test ARCH=msp430 CORE=openMSP430
# make test-filter ARCH=msp430 CORE=openMSP430 FILTER=ALU

$(OUTPUT_DIR):
	@mkdir -p $(OUTPUT_DIR)

$(NETLIST_DIR):
	@mkdir -p $(NETLIST_DIR)

# ----------- Debug and Information -----------
debug:
	make list
	make check

list:
	@echo "Available cores:"
	@find hw/cores -mindepth 2 -maxdepth 2 -type d ! -name ".*" | \
	 sed 's|hw/cores/\([^/]*\)/\(.*\)|  ARCH=\1 CORE=\2|' | sort

check:
	@echo "Checking $(ARCH)/$(CORE) core structure..."
	@errors=0; \
	if [ ! -d "$(CORE_DIR)" ]; then echo "✗ Core directory $(CORE_DIR) missing"; errors=$$((errors+1)); fi; \
	if [ ! -d "$(BUILD_FILES_DIR)" ]; then echo "✗ Build files directory $(BUILD_FILES_DIR) missing"; errors=$$((errors+1)); fi; \
	if [ ! -d "$(CORE_FILES_DIR)" ]; then echo "✗ Core files directory $(CORE_FILES_DIR) missing"; errors=$$((errors+1)); fi; \
	if [ ! -f "$(CPU_INTERFACE)" ]; then echo "✗ CPU interface $(CPU_INTERFACE) missing"; errors=$$((errors+1)); fi; \
	if [ ! -f "$(MEMORY_MODULE)" ]; then echo "✗ Memory module $(MEMORY_MODULE) missing"; errors=$$((errors+1)); fi; \
	if [ ! -f "$(TESTBENCH)" ]; then echo "✗ Testbench $(TESTBENCH) missing"; errors=$$((errors+1)); fi; \
	if [ $$errors -eq 0 ]; then \
		echo "✓ All required files found for $(ARCH)/$(CORE)"; \
		echo "✓ Core files: $(words $(CORE_FILES)) found"; \
		echo "✓ Build files: $(words $(BUILD_FILES)) found"; \
	else \
		echo "✗ Found $$errors error(s)"; \
		exit 1; \
	fi
# openMSP430 Core Configuration
CORE_INCLUDE_DIRS := -I $(CORE_FILES_DIR) -I $(BUILD_FILES_DIR)

# Core RTL files (files in coreFiles directory)
CORE_FILES := $(CORE_FILES_DIR)/openMSP430.v \
              $(CORE_FILES_DIR)/omsp_frontend.v \
              $(CORE_FILES_DIR)/omsp_execution_unit.v \
              $(CORE_FILES_DIR)/omsp_mem_backbone.v \
              $(CORE_FILES_DIR)/omsp_register_file.v \
              $(CORE_FILES_DIR)/omsp_alu.v \
              $(CORE_FILES_DIR)/omsp_clock_module.v \
              $(CORE_FILES_DIR)/omsp_sfr.v \
              $(CORE_FILES_DIR)/omsp_watchdog.v \
              $(CORE_FILES_DIR)/omsp_sync_cell.v \
              $(CORE_FILES_DIR)/omsp_dbg_uart.v \
              $(CORE_FILES_DIR)/omsp_dbg_hwbrk.v \
              $(CORE_FILES_DIR)/omsp_multiplier.v \
              $(CORE_FILES_DIR)/openMSP430_defines.v \
              $(CORE_FILES_DIR)/openMSP430_undefines.v

# Build files (files in buildFiles directory, excluding this config.mk)
BUILD_FILES := $(BUILD_FILES_DIR)/cpu_interface.v \
               $(BUILD_FILES_DIR)/memory.v

BIT_SIZE := 16

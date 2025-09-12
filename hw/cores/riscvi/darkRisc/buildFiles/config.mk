# openMSP430 Core Configuration
CORE_INCLUDE_DIRS := -I $(CORE_FILES_DIR) -I $(BUILD_FILES_DIR)

# Core RTL files (files in coreFiles directory)
CORE_FILES := $(CORE_FILES_DIR)/darkriscv.v

# Build files (files in buildFiles directory, excluding this config.mk)
BUILD_FILES := $(BUILD_FILES_DIR)/cpu_interface.v \
               $(BUILD_FILES_DIR)/memory.v

BIT_SIZE := 32

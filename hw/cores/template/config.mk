# Template Core Configuration
# Copy this file to your core directory as config.mk and customize

# Include directories needed for this core
CORE_INCLUDE_DIRS := -I $(CORE_DIR)

# Core source files (list all .v files needed)
CORE_FILES := $(CORE_DIR)/your_main_core.v \
              $(CORE_DIR)/your_other_modules.v

# Optional: Core-specific compilation flags
CORE_SIM_FLAGS := 

# Optional: Core-specific defines (e.g., -DFEATURE_ENABLE)
CORE_DEFINES := 


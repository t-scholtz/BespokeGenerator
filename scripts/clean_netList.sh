#!/bin/bash

# Exit if no argument is provided
if [ -z "$1" ]; then
  echo "Usage: $0 path/to/netlist.v"
  exit 1
fi

FILE="$1"

# Replace all instances of \$_ with a space
sed -i 's/\\\$_/ /g' "$FILE"

# 2. Remove all `$print` blocks (from "\$print" through the ending ");")
perl -0777 -i -pe 's/\\\$print\s*#\([^)]*\)\s*[^;]*?\);\s*//gs' "$FILE"

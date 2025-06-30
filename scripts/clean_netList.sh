#!/bin/bash

FILE="../processor/picorv32_gatelevel.v"

# Replace all instances of \$_ with a space
sed -i 's/\\\$_/ /g' "$FILE"
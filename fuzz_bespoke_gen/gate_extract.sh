#!/bin/bash

out="gate_counts.csv"
echo "Name,Gate Count" > "$out"

for dir in ./results/*/; do
    name=$(basename "$dir")
    csv="$dir/gate_count.csv"

    if [[ ! -f "$csv" ]]; then
        echo "warning: no gate_count.csv in $name" >&2
        continue
    fi

    count=$(awk -F, 'NF && $NF != "" { last = $NF } END { print last }' "$csv" | tr -d '\r')

    echo "$name,$count"
    echo "$name,$count" >> "$out"
done
#!/bin/bash

mkdir -p netlists

for dir in ./results/*/; do
    name=$(basename "$dir")
    echo "$name"
    cp "$dir/bespokes"/*.v "netlists/$name.v"
done

#!/bin/bash

if [ $# -ne 1 ]; then
  echo "Usage: $0 filename"
  exit 1
fi

filename="$1"
tmpfile=$(mktemp)

# Optional: convert lowercase hex to uppercase and remove newlines
clean_byte() {
  echo "$1" | tr -d '\r\n' | tr 'a-f' 'A-F'
}

while IFS= read -r line; do
  if [[ $line == @* ]]; then
    echo "$line" >> "$tmpfile"
  else
    IFS=' ' read -r -a bytes <<< "$line"
    for byte in "${bytes[@]}"; do
      clean=$(clean_byte "$byte")
      echo "$clean" >> "$tmpfile"
    done
  fi
done < "$filename"

# Overwrite original file with formatted output
mv "$tmpfile" "$filename"

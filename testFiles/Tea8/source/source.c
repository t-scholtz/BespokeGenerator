// Based on TEA implementation from - https://github.com/coderarjob/tea-c

#include "lib.h"

// Tiny Encryption Algorithm (TEA)
void code(unsigned int *v, unsigned int *k) {
    unsigned int v0 = v[0], v1 = v[1];
    unsigned int sum = 0, delta = 0x9e3779b9;
    for (int i = 0; i < 32; i++) {
        sum += delta;
        v0 += ((v1 << 4) + k[0]) ^ (v1 + sum) ^ ((v1 >> 5) + k[1]);
        v1 += ((v0 << 4) + k[2]) ^ (v0 + sum) ^ ((v0 >> 5) + k[3]);
    }
    v[0] = v0;
    v[1] = v1;
}

void decode(unsigned int *v, unsigned int *k) {
    unsigned int v0 = v[0], v1 = v[1];
    unsigned int sum = 0x9e3779b9 * 32, delta = 0x9e3779b9;
    for (int i = 0; i < 32; i++) {
        v1 -= ((v0 << 4) + k[2]) ^ (v0 + sum) ^ ((v0 >> 5) + k[3]);
        v0 -= ((v1 << 4) + k[0]) ^ (v1 + sum) ^ ((v1 >> 5) + k[1]);
        sum -= delta;
    }
    v[0] = v0;
    v[1] = v1;
}

// Main fuzzing-compatible TEA routine
void main() {
    unsigned int key[4] = {123, 456, 789, 1011};
    int num_blocks = 2;
    int encrypt = 1; // Set to 0 to decrypt

    for (int i = 0; i < num_blocks; i++) {
        unsigned int block[2];

        // Read two words (64-bit block)
        block[0] = read();
        block[1] = read();
        
        code(block, key);

        write(block[0]);
        write(block[1]);

        decode(block, key);

        write(block[0]);
        write(block[1]);
    }
    return;
}

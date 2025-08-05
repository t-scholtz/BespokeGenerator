#include "lib.h"

#define THRESHOLD 100

void main() {
    int input;
    int num_of_inputs = 5;

    for(int i = 0; i < num_of_inputs; i++) {
        input = read();
        if (input >= THRESHOLD) {
            write(1);
        } else {
            write(0);
        }
    }
}

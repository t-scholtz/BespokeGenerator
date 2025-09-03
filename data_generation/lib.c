#include <stdio.h>
#include <stdlib.h>

static FILE *fin = NULL;
static FILE *fout = NULL;

int getchar_uart(void) {
    if (!fin) {
        fin = fopen("input.txt", "r");
        if (!fin) {
            perror("Failed to open input.txt");
            exit(1);
        }
    }
    unsigned int value;
    if (fscanf(fin, "%x", &value) != 1) {
        fprintf(stderr, "No more input values in input.txt\n");
        exit(1);
    }

    #ifdef BITS_16
    value &= 0xFFFF;
    #endif

    FILE *log = fopen("input_count.log", "a");
    if (log) {
        fprintf(log, "1\n");  // one line per read
        fclose(log);
    }

    return value;
}

void putchar_uart(int value) {

    #ifdef BITS_16
    value &= 0xFFFF;
    #endif

    if (!fout) {
        fout = fopen("output.txt", "w");
        if (!fout) {
            perror("Failed to open output.txt");
            exit(1);
        }
    }
    fprintf(fout, "0x%X\n", value);
    fflush(fout);
}

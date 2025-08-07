#include "lib.h"

int main() {
    write(5);
    int a = read();
    int b = read();
    int c = a / b;
    write(c);
    return 0;
}

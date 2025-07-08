// #Test in undefined input: All x's
volatile int *in = (int *)0x0001FFF0;
volatile int *out = (int *)0x0001FFF4;

int main() {
    int a = *in;       // Read from 0x200
    int b = 6;
    int c = a + b;
    *out = c;          // Write result to 0x300
    return c;
}

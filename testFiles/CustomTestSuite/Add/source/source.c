// #Test in undefined input: All x's
volatile int *in = (int *)0x0001FFF0;
volatile int *out = (int *)0x0001FFF4;

int main() {
    int a = *in;
    int b = *in;
    int c = a + b;
    *out = c;
    return c;
}

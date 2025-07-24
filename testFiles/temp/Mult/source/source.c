// in and out are used as memory-mapped IO, update as needed to fit hardware requirements
volatile unsigned int *in = (unsigned int *)0x0001FFF0;
volatile unsigned int *out = (unsigned int *)0x0001FFF4;

int main() {
    unsigned int a = *in;
    unsigned int b = *in;
    unsigned int c = a * b;
    *out = c;
    return 0;
}

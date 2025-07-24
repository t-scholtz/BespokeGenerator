// in and out are used as memory-mapped IO, update as needed to fit hardware requirements
volatile unsigned int *in = (unsigned int *)0x0001FFF0;
volatile unsigned int *out = (unsigned int *)0x0001FFF4;

int main() {
    *out = (unsigned int )0xFFFFFFFF;
    unsigned int a = *in;
    unsigned int b = *in;
    unsigned int c = a / b;
    *out = c;
    *out = (unsigned int )0xDEADBEEF;
    return 0;
}

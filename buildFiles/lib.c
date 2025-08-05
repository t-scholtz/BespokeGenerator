volatile int *in = (int *)0x0001FFF0;
volatile int *out = (int *)0x0001FFF4;

int read(){
    return *in; //read in a word from MMIO
}

void write (int in)
{
    *out = in;
}

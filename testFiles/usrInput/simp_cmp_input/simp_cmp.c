volatile int *in = (int *)0x0001FFF0;
volatile int *out = (int *)0x0001FFF4;

int main()
{   
    int a = *in;  // Read from MMIO_LOAD
    int b = 12;
    if (a > b){
        *out =1;
    }
    else{
        *out =0;
    }
    return 0;
}
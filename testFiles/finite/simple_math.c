volatile int *ptr = (int *)0x200;

int main() {
    int a =5;
    int b = 6;
    int c = a + b;
    *ptr = c;
    return c;
}
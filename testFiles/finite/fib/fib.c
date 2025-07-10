volatile int *ptr = (int *)0x300;

int fib(int n) {
    if (n <= 1)
        return n;
    return fib(n - 1) + fib(n - 2);
}

int main() {
    for (int i = 0; i < 10; i++) {
        ptr[i] = fib(i); // Store Fibonacci number at memory location 0x200 + i * sizeof(int)
    }
    return 0;
}




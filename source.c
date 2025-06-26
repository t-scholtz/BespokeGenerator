// Simple calc and store
// volatile int *ptr = (int *)0x200;

// int main() {
//     int a =5;
//     int b = 6;
//     int c = a + b;
//     *ptr = c;
//     return c;
// }

// fib sequence

volatile int *ptr = (int *)0x200;

int fib(int n) {
    if (n <= 1)
        return n;
    return fib(n - 1) + fib(n - 2);
}

int main() {
    for (int i = 0; i < 20; i++) {
        ptr[i] = fib(i); // Store Fibonacci number at memory location 0x200 + i * sizeof(int)
    }
    return 0;
}




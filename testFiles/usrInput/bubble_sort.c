volatile int *in = (int *)0x0001FFF0;
volatile int *out = (int *)0x0001FFF4;

void sort_numbers_ascending(int number[], int count)
{
   int temp, i, j, k;
   for (j = 0; j < count; ++j)
   {
      for (k = j + 1; k < count; ++k)
      {
         if (number[j] > number[k])
         {
            temp = number[j];
            number[j] = number[k];
            number[k] = temp;
         }
      }
   }
}

void *memcpy(void *dest, const void *src, unsigned int n) {
    unsigned char *d = dest;
    const unsigned char *s = src;
    while (n--) *d++ = *s++;
    return dest;
}

void *memset(void *s, int c, unsigned int n) {
    unsigned char *p = s;
    while (n--) *p++ = (unsigned char)c;
    return s;
}

int main()
{   
    int i;
    int numbers[10];  // Array to hold the 10 integers
    
    // Read 10 integers from MMIO input
    for (i = 0; i < 10; i++) {
        numbers[i] = *in;  // Read from MMIO_LOAD
    }
    
    // Sort the numbers
    sort_numbers_ascending(numbers, 10);
    
    // Output the sorted numbers via MMIO
    for (i = 0; i < 10; i++) {
        *out = numbers[i];  // Write to MMIO_WRITE
    }
    
    return 0;
}
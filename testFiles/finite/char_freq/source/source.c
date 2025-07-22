// Memory-mapped IO addresses
volatile unsigned int *in = (unsigned int *)0x0001FFF0;
volatile unsigned int *out = (unsigned int *)0x0001FFF4;


void *memcpy(void *dest, const void *src, unsigned int n) {
    unsigned char *d = dest;
    const unsigned char *s = src;
    while (n--) *d++ = *s++;
    return dest;
}

int main() {
    int count = 0;

    char str[] ="Lorem ipsum dolor sit amet consectetur adipiscing elit\0"; 
    char ch ='a';

    for (int i = 0; str[i] != '\0'; ++i) {
        if (ch == str[i])
         ++count;  
        }
    *out = count;
  return 0;
}
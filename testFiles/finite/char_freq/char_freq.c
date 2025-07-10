volatile int *ptr = (int *)0x700;

void *memcpy(void *dest, const void *src, unsigned int n) {
    unsigned char *d = dest;
    const unsigned char *s = src;
    while (n--) *d++ = *s++;
    return dest;
}

int main() {
    int count = 0;

    char str[] ="Call me Ishmael. Some years ago—never mind how long precisely—having little or no money in my purse, and nothing particular to interest me on shore, I thought I would sail about a little and see the watery part of the world.\0"; 
    char ch ='a';

    for (int i = 0; str[i] != '\0'; ++i) {
        if (ch == str[i])
         ++count;  
        }
    *ptr = count;
  return 0;
}
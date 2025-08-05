#include "lib.h"

int main(void) {
    int size = 10;
    int total = 0;
    int result;
    
    for (int i = 0; i < size; i++) {
        total += read();
    }

    result =  total/size;

    write(result);
    
    return 0;
}
// Bare metal C program for Insertion Sort - adapted from - https://www.geeksforgeeks.org/c/c-program-for-insertion-sort/
#include "lib.h"


void insertionSort(int arr[], int N) {

    for (int i = 1; i < N; i++) {
        int key = arr[i];
        int j = i - 1;

        while (j >= 0 && arr[j] > key) {
            arr[j + 1] = arr[j];
            j = j - 1;
        }

        arr[j + 1] = key;
    }
}

int main() {
    int N = 10;
    int arr[N];
    int i;
    
    for (i = 0; i < N; i++) {
        arr[i] = read();
    }
    insertionSort(arr, N);

    for (i = 0; i < N; i++) {
        write(arr[i]);
    }

    return 0;
}
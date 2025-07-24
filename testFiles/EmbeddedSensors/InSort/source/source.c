// Bare metal C program for Insertion Sort - adapted from - https://www.geeksforgeeks.org/c/c-program-for-insertion-sort/

// Memory-mapped IO addresses
volatile unsigned int *in = (unsigned int *)0x0001FFF0;
volatile unsigned int *out = (unsigned int *)0x0001FFF4;


void insertionSort(int arr[], int N) {

    // Starting from the second element
    for (int i = 1; i < N; i++) {
        int key = arr[i];
        int j = i - 1;

        // Move elements of arr[0..i-1], that are
      	// greater than key, to one position to
      	// the right of their current position
        while (j >= 0 && arr[j] > key) {
            arr[j + 1] = arr[j];
            j = j - 1;
        }

        // Move the key to its correct position
        arr[j + 1] = key;
    }
}

int main() {
    int N = 10;
    int arr[N];
    int i;
    
    // Read 10 values from MMIO to populate array
    for (i = 0; i < N; i++) {
        arr[i] = *in;
    }
    insertionSort(arr, N);
    // ouput sorted array
    for (i = 0; i < N; i++) {
        *out= arr[i];
    }

    return 0;
}
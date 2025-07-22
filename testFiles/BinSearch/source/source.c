// Bare metal C program for binary search - adapted from - https://www.geeksforgeeks.org/dsa/binary-search/

// Memory-mapped IO addresses
volatile unsigned int *in = (unsigned int *)0x0001FFF0;
volatile unsigned int *out = (unsigned int *)0x0001FFF4;

// Simple insertion sort to sort the array after reading values
void sort_array(int arr[], int n) {
    int i, key, j;
    for (i = 1; i < n; i++) {
        key = arr[i];
        j = i - 1;
        
        // Move elements greater than key one position ahead
        while (j >= 0 && arr[j] > key) {
            arr[j + 1] = arr[j];
            j = j - 1;
        }
        arr[j + 1] = key;
    }
}

// Iterative binary search function
int binary_search(int arr[], int low, int high, int x) {
    while (low <= high) {
        int mid = low + (high - low) / 2;
        
        // Check if x is present at mid
        if (arr[mid] == x)
            return mid;
        
        // If x greater, ignore left half
        if (arr[mid] < x)
            low = mid + 1;
        
        // If x is smaller, ignore right half
        else
            high = mid - 1;
    }
    
    // Element not found
    return -1;
}

// Entry point for bare metal program
int main(void) {
    int size = 3;
    int arr[size];
    int i;
    int search_value;
    int result;
    
    // Read 10 values from MMIO to populate array
    for (i = 0; i < size; i++) {
        arr[i] = *in;
    }
    *out = 1;
    
    sort_array(arr, size);

    *out = 2;
    
    // Read the search value from MMIO
    search_value = *in;
    
    // Perform binary search
    result = binary_search(arr, 0, size-1, search_value);

    *out = 3;
    
    // Output result via MMIO
    if (result == -1) {
        *out = -1;  // Element not found
    } else {
        *out = result;  // Return the index where element was found
    }
    
    return 0;
}
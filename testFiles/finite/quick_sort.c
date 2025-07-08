volatile int *ptr = (int *)0x600;

void quicksort(int number[], int first, int last) {
    int i, j, pivot, temp;

    if (first < last) {
        pivot = first;
        i = first;
        j = last;

        while (i < j) {
            while (number[i] <= number[pivot] && i < last)
                i++;
            while (number[j] > number[pivot])
                j--;
            if (i < j) {
                temp = number[i];
                number[i] = number[j];
                number[j] = temp;
            }
        }

        temp = number[pivot];
        number[pivot] = number[j];
        number[j] = temp;

        quicksort(number, first, j - 1);
        quicksort(number, j + 1, last);
    }
}

int numbers[] = {
    6155, 780, 8317, 3759, 4904, 8150, 858, 979, 2609, 1224,
    958, 2852, 1523, 5918, 8978, 498, 400, 5113, 3795, 5004,
    5124, 8541, 9800, 9946, 545, 7732, 5589, 7056, 4931, 7924
};

int count = sizeof(numbers) / sizeof(numbers[0]);

int main() {
    quicksort(numbers, 0, count - 1);
    for (int i = 0; i < count; ++i)
        ptr[i] = numbers[i];
    
        return 0;
}

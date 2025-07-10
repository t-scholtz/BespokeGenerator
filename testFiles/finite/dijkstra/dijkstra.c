#define NUM_NODES 4
#define NONE 255
volatile int *ptr = (int *)0x600;

typedef struct {
    unsigned short dist;
    unsigned short prev;
} Node;

unsigned char AdjMatrix[NUM_NODES][NUM_NODES] = {
    {  0,   1,   4, NONE },
    {  1,   0,   2,   6 },
    {  4,   2,   0,   3 },
    {NONE, 6,   3,   0 }
};

Node nodes[NUM_NODES];
unsigned char visited[NUM_NODES];

void dijkstra(unsigned short start, unsigned short end) {
    for (int i = 0; i < NUM_NODES; i++) {
        nodes[i].dist = NONE;
        nodes[i].prev = NONE;
        visited[i] = 0;
    }
    nodes[start].dist = 0;

    while (1) {
        int minDist = NONE;
        int current = -1;
        for (int i = 0; i < NUM_NODES; i++) {
            if (!visited[i] && nodes[i].dist < minDist) {
                minDist = nodes[i].dist;
                current = i;
            }
        }
        if (current == -1) break;
        visited[current] = 1;

        for (int i = 0; i < NUM_NODES; i++) {
            if (AdjMatrix[current][i] != NONE) {
                int newDist = nodes[current].dist + AdjMatrix[current][i];
                if (newDist < nodes[i].dist) {
                    nodes[i].dist = newDist;
                    nodes[i].prev = current;
                }
            }
        }
    }

    // Write distance to memory
    ptr[0] = nodes[end].dist;

    // Optional: write path to memory (ptr[1], ptr[2], etc.)
    int idx = 1;
    int path[NUM_NODES];
    int count = 0;
    for (int v = end; v != NONE; v = nodes[v].prev) {
        path[count++] = v;
    }
    for (int i = count - 1; i >= 0; i--) {
        ptr[idx++] = path[i];
    }
}

int main() {
    dijkstra(0, 3); // From node 0 to node 3
    return 0;
}

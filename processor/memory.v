module memory (
    input         clk,
    input         resetn,
    input         valid,
    input         instr,         // Instruction vs. data access (optional use)
    input  [31:0] addr,
    input  [31:0] wdata,
    input  [3:0]  wstrb,
    output [31:0] rdata,
    output reg    ready
);
    localparam MEM_SIZE = 4 * 1024; // 4 KiB = 4096 bytes

    reg [7:0] mem [0:MEM_SIZE-1];
    reg [31:0] rdata_reg;
    assign rdata = rdata_reg;

    initial begin
        $readmemh("../output/source.hex", mem);
    end

    always @(posedge clk) begin
        ready <= 0;

        if (resetn && valid && !ready) begin
            ready <= 1;

            // Handle write access
            if (|wstrb) begin
                if (addr < MEM_SIZE - 3) begin
                    if (wstrb[0]) mem[addr + 0] <= wdata[7:0];
                    if (wstrb[1]) mem[addr + 1] <= wdata[15:8];
                    if (wstrb[2]) mem[addr + 2] <= wdata[23:16];
                    if (wstrb[3]) mem[addr + 3] <= wdata[31:24];
                end
            end 
            // Handle read access
            else begin
                if (addr < MEM_SIZE - 3) begin
                    rdata_reg <= {
                        mem[addr + 3],
                        mem[addr + 2],
                        mem[addr + 1],
                        mem[addr + 0]
                    };
                end else begin
                    rdata_reg <= 32'hXXXXXXXX; // Out-of-bounds read
                end
            end
        end
    end

    // Memory Dump Task
    task dump_memory;
        integer i;
        integer file;
        reg [31:0] word;
        begin
            file = $fopen("../output/memory_dump.hex", "w");
            for (i = 0; i < MEM_SIZE; i = i + 4) begin
                if (i % 64 == 0)
                    $fdisplay(file, "@%08X", i);

                word = {mem[i+3], mem[i+2], mem[i+1], mem[i]};
                $fdisplay(file, "%08X", word);
            end
            $fclose(file);
        end
    endtask
endmodule

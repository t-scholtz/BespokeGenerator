// Single unified memory module (Von Neumann architecture)
module unified_memory(
    input clk,
    input [3:0] addr,
    input [4:0] data_in,
    input write_enable,
    output reg [7:0] data_out
);
    reg [7:0] memory [0:14]; // Only addresses 0-14 are actual memory
    
    // Initialize with loop program that reads from MMIO
    initial begin
        // Simple loop program: Read MMIO -> ADD -> OR -> Store -> Loop
        memory[0] = {3'b000, 1'b0, 4'd15}; // LOAD A from top 4 bits of MMIO[15]
        memory[1] = {3'b000, 1'b1, 4'd15}; // LOAD B from bottom 4 bits of MMIO[15]
        memory[2] = {3'b010, 1'b0, 4'd0};  // ADD (A+B -> result)
        memory[3] = {3'b001, 1'b0, 4'd10}; // STORE result to top 4 bits of mem[10]
        memory[4] = {3'b011, 1'b1, 4'd0};  // OR (A|B -> result)
        memory[5] = {3'b001, 1'b1, 4'd10}; // STORE result to bottom 4 bits of mem[10]
        memory[6] = {3'b111, 1'b0, 4'd0};  // EXIT
        memory[7] = {3'b000, 1'b0, 4'd0};  // NOP
        memory[8] = {3'b000, 1'b0, 4'd0};  // NOP
        memory[9] = {3'b000, 1'b0, 4'd0};  // NOP
        memory[10] = 8'b00000000;          // Storage location for results
        memory[11] = 8'b00000000;          // Storage location
        memory[12] = 8'b00000000;          // Storage location
        memory[13] = 8'b00000000;          // Storage location
        memory[14] = 8'b00000000;          // Storage location
        // Address 15 is MMIO - handled separately
    end
    
    always @(clk) begin
        if (addr == 4'd15) begin
            // MMIO at address 15 - always return unknown values (X's)
            data_out <= 8'b01010101; // Symbolic execution: unknown runtime input
        end else begin
            // Normal memory access
            if (write_enable && addr != 4'd15)
                if (data_in[0] == 0 )begin
                    memory[addr][7:4] <= data_in[4:1];
                end else begin
                    memory[addr][3:0] <= data_in[4:1];
                end
                
            data_out <= memory[addr];
        end
    end
endmodule

// Testbench
module testbench();
    // Clock and reset
    reg clk = 0;
    reg reset = 1;
    
    // Memory interface wires
    wire [7:0] mem_data_out;
    wire [4:0] mem_data_in;
    wire [3:0] mem_addr;
    wire mem_write_enable;
    wire trap;

    integer i;
    
    // Clock generation (2ns period for faster simulation)
    always #1 clk = ~clk;
    
    // CPU instance
    simple_cpu cpu(
        .clk(clk),
        .reset(reset),
        .mem_data_out(mem_data_out),
        .mem_data_in(mem_data_in),
        .mem_addr(mem_addr),
        .trap(trap),
        .mem_write_enable(mem_write_enable)
    );
    
    // Memory instance
    unified_memory mem(
        .clk(clk),
        .addr(mem_addr),
        .data_in(mem_data_in),
        .write_enable(mem_write_enable),
        .data_out(mem_data_out)
    );
    
    initial begin
        #2 reset = 0; // Release reset after 2ns
        $dumpfile("waveform.vcd");
        $dumpvars(0, cpu); // Dump all signals in testbench hierarchy

    end
    
    // Monitor CPU state
    always @(posedge clk) begin
        if(trap) begin
            $display("\n=== MEMORY DUMP ===");
            for (i = 0; i < 15; i = i + 1) begin
                $display("  %2d    | %8b ", i, mem.memory[i]);
            end
            $display("==================\n");
            $finish; // Safety timeout after 40ns
        end

        if (!reset && cpu.current_state == 3) begin
            $display("Time=%0t | PC=%0d | State=%0d | Opcode=%b | RegA=%b | RegB=%b | Result=%b | MemAddr=%0d | MemOut=%b",
                $time, cpu.pc, cpu.current_state, cpu.opcode, cpu.reg_a, cpu.reg_b, cpu.reg_result, mem_addr, mem_data_out);
        end
    end
endmodule
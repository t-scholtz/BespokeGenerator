// Unified Memory Module with Debug Support and Stall Detection - Pure Verilog
module memory #(
    parameter MEM_SIZE = 512*1024,         // Memory size in bytes
    parameter CODE_FILE = "code.hex",      // Instructions and data
    parameter INPUT_FILE = "input.hex",    // Runtime input values
    parameter OUTPUT_FILE = "output.hex",  // Output log
    parameter DUMP_FILE = "memory_dump.hex", // Memory dump
    parameter VERBOSE = 0,                 // Debug verbosity level (0=off, 1=basic, 2=detailed)
    parameter IDLE_TIMEOUT = 100           // Cycles without memory operation before stall detection
)(
    input  wire        clk,
    input  wire        resetn,
    // Unified Bus Interface
    input  wire        valid,
    input  wire [31:0] addr,
    input  wire [31:0] wdata,
    input  wire [3:0]  wstrb,
    output reg  [31:0] rdata,
    output reg         ready,
    // Stall detection output
    output reg         stall_detected
);
    // Memory array
    reg [7:0] mem [0:MEM_SIZE-1];
    
    // MMIO addresses
    localparam MMIO_LOAD  = 32'h40000000;
    localparam MMIO_WRITE = 32'h40000004;
    
    // File I/O
    integer input_file, output_file;
    reg input_eof = 0;
    reg input_file_opened = 0;
    
    // Debug counters and tracking
    integer cycle_count = 0;
    integer total_reads = 0;
    integer total_writes = 0;
    integer mmio_reads = 0;
    integer mmio_writes = 0;
    integer error_count = 0;
    
    // Transaction tracking
    reg prev_valid = 0;
    reg [31:0] prev_addr = 0;
    reg [3:0] prev_wstrb = 0;
    integer i;
    
    // ====== STALL DETECTION LOGIC ======
    integer idle_counter = 0;
    
    // Stall detection: Trigger if no memory operation for IDLE_TIMEOUT cycles
    always @(posedge clk or negedge resetn) begin
        if (!resetn) begin
            idle_counter <= 0;
            stall_detected <= 0;
        end else begin
            // Check if there's a valid memory transaction
            if (valid && !ready) begin
                // Reset idle counter on any memory operation
                idle_counter <= 0;
            end else begin
                // Increment idle counter when no memory operation
                idle_counter <= idle_counter + 1;
                
                // Check if we've exceeded the timeout
                if (idle_counter >= IDLE_TIMEOUT) begin
                    // STALL DETECTED!
                    stall_detected <= 1;
                    $display("\n===============================================");
                    $display("*** STALL DETECTED @ cycle %0d ***", cycle_count);
                    $display("*** No memory operation for %0d cycles ***", IDLE_TIMEOUT);
                    $display("*** Possible CPU hang or infinite internal loop ***");
                    $display("===============================================\n");
                    
                    // Print stats before ending
                    print_stats();
                end
            end
        end
    end
    // ====== END STALL DETECTION LOGIC ======
    
    // Initialize memory
    initial begin
        // Initialize entire memory to zeros
        for (i = 0; i < MEM_SIZE; i = i + 1) begin
            mem[i] = 8'h00;
        end
        
        // Then load code file on top
        if (CODE_FILE != "") begin
            $readmemh(CODE_FILE, mem);
            if (VERBOSE >= 1) $display("[MEM] Initialized %0d bytes to zero, then loaded %s", MEM_SIZE, CODE_FILE);
        end
        
        // Clear output file
        if (OUTPUT_FILE != "") begin
            output_file = $fopen(OUTPUT_FILE, "w");
            if (output_file) $fclose(output_file);
        end
        
        // Try to open runtime input file
        if (INPUT_FILE != "") begin
            input_file = $fopen(INPUT_FILE, "r");
            input_file_opened = (input_file != 0);
            if (!input_file_opened) input_eof = 1;
            if (VERBOSE) $display("[MEM] Input file %s: %s", INPUT_FILE, 
                                     input_file_opened ? "opened" : "failed to open");
        end else begin
            input_eof = 1;
        end
    end
    
    // Memory write task with debug
    task write_word;
        input [31:0] addr;
        input [31:0] data;
        input [3:0] strb;
        begin
            if (addr == MMIO_WRITE) begin
                log_output(data);
                mmio_writes = mmio_writes + 1;
                if (VERBOSE) $display("[MEM] MMIO WRITE @ 0x%08X = 0x%08X (cycle %0d)", 
                                         addr, data, cycle_count);
            end else if (addr + 3 < MEM_SIZE) begin
                total_writes = total_writes + 1;
                
                if (VERBOSE >= 2) begin
                    $display("[MEM] WRITE @ 0x%08X = 0x%08X strb=%b (cycle %0d)", 
                           addr, data, strb, cycle_count);
                end
                
                if (strb[0]) mem[addr+0] <= data[7:0];
                if (strb[1]) mem[addr+1] <= data[15:8];
                if (strb[2]) mem[addr+2] <= data[23:16];
                if (strb[3]) mem[addr+3] <= data[31:24];
                
                // Check for partial writes
                if (strb != 4'b1111 && VERBOSE >= 2) begin
                    $display("[MEM] Partial write strb=%b @ 0x%08X", strb, addr);
                end
                
                // Check for write after read to same location
                if (prev_valid && prev_addr == addr && prev_wstrb == 0 && VERBOSE >= 2) begin
                    $display("[MEM] Write after read @ 0x%08X", addr);
                end
                
            end else begin
                $display("**Memory write error: addr=0x%08X (out of bounds, max=0x%08X)", addr, MEM_SIZE-4);
                error_count = error_count + 1;
            end
        end
    endtask
    
    // Load next input value
    function [31:0] load_input;
        input dummy;
        integer r;
        reg [31:0] val;
        begin
            if (!input_eof && input_file_opened) begin
                r = $fscanf(input_file, "%h", val);
                if (r == 1) begin
                    load_input = val;
                    if (VERBOSE) $display("[MEM] MMIO Input loaded: 0x%08X", val);
                end else begin
                    input_eof = 1;
                    $fclose(input_file);
                    input_file_opened = 0;
                    load_input = 32'hxxxxxxxx;
                    if (VERBOSE) $display("[MEM] MMIO Input file EOF reached");
                end
            end else begin
                load_input = 32'hxxxxxxxx;
            end
        end
    endfunction
    
    // Log output value
    task log_output;
        input [31:0] value;
        begin
            if (OUTPUT_FILE != "") begin
                output_file = $fopen(OUTPUT_FILE, "a");
                if (output_file) begin
                    $fdisplay(output_file, "%08X", value);
                    $fclose(output_file);
                end
            end
            if (VERBOSE) $display("[MEM] Output logged: 0x%08X", value);
        end
    endtask
    
    // Memory dump
    task dump_memory;
        integer f, i;
        reg [31:0] word;
        begin
            f = $fopen(DUMP_FILE, "w");
            if (f) begin
                for (i = 0; i < MEM_SIZE; i = i + 4) begin
                    if (i % 64 == 0) $fdisplay(f, "@%08X", i);
                    word = {mem[i+3], mem[i+2], mem[i+1], mem[i]};
                    $fdisplay(f, "%08X", word);
                end
                $fclose(f);
                if (VERBOSE) $display("[MEM] Memory dumped to %s", DUMP_FILE);
            end
        end
    endtask
    
    // Debug statistics
    task print_stats;
        begin
            $display("=== MEMORY STATISTICS (Cycle %0d) ===", cycle_count);
            $display("  Total Reads:  %0d", total_reads);
            $display("  Total Writes: %0d", total_writes);
            $display("  MMIO Reads:   %0d", mmio_reads);
            $display("  MMIO Writes:  %0d", mmio_writes);
            $display("  Errors:       %0d", error_count);
            $display("=====================================");
        end
    endtask
    
    // Track cycle count and previous transaction state
    always @(posedge clk) begin
        if (resetn) begin
            cycle_count <= cycle_count + 1;
            
            // Track previous state for back-to-back detection
            prev_valid <= valid;
            prev_addr <= addr;
            prev_wstrb <= wstrb;
            
            // Periodic stats (every 100 cycles if verbose)
            if (VERBOSE >= 1 && cycle_count % 100 == 0 && cycle_count > 0) begin
                print_stats();
            end
        end
    end
    
    // Main memory logic
    always @(posedge clk or negedge resetn) begin
        if (!resetn) begin
            rdata <= 0;
            ready <= 0;
            cycle_count <= 0;
            
            if (VERBOSE >= 1) $display("[MEM] Reset completed");
        end else begin
            cycle_count <= cycle_count + 1;
            ready <= 0;
            
            // Unified bus transaction
            if (valid && !ready) begin
                if (VERBOSE >= 2) $display("[MEM] Transaction start @ 0x%08X %s (cycle %0d)",  
                                          addr, |wstrb ? "WRITE" : "READ", cycle_count);
              
                // Check for potentially problematic addresses
                if (addr[1:0] != 2'b00 && VERBOSE >= 1) begin
                    $display("[MEM] WARNING: Unaligned access @ 0x%08X", addr);
                end
                
                if (^addr === 1'bx) begin
                    $display("**[MEM] CRITICAL: X-state in address @ cycle %0d", cycle_count);
                    $display("  addr = 0x%08X", addr);
                    error_count = error_count + 1;
                    rdata <= 32'hxxxxxxxx;
                end else if (|wstrb) begin
                    // Write operation
                    write_word(addr, wdata, wstrb);
                    if (VERBOSE >= 2) $display("[MEM] Write completed");
                end else begin
                    // Read operation
                    rdata <= {mem[addr+3], mem[addr+2], mem[addr+1], mem[addr]};
                    if (addr == MMIO_LOAD) begin 
                        rdata <= load_input(1'b0);
                        mmio_reads <= mmio_reads + 1;
                    end
                    total_reads <= total_reads + 1;
                end
                ready <= 1;
            end else begin
                ready <= 0;
            end
        end
    end
endmodule
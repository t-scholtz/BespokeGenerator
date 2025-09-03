// Enhanced Memory Module with Comprehensive Debug Support - Pure Verilog
module memory #(
    parameter MEM_SIZE = 512*1024,         // Memory size in bytes
    parameter CODE_FILE = "code.hex",      // Instructions and data
    parameter INPUT_FILE = "input.hex",    // Runtime input values
    parameter OUTPUT_FILE = "output.hex",  // Output log
    parameter DUMP_FILE = "memory_dump.hex", // Memory dump
    parameter VERBOSE = 0                  // Debug verbosity level (0=off, 1=basic, 2=detailed)
)(
    input  wire        clk,
    input  wire        resetn,

    // Unified Bus Interface
    input  wire        unified_valid,
    input  wire        unified_instr,
    input  wire [31:0] unified_addr,
    input  wire [31:0] unified_wdata,
    input  wire [3:0]  unified_wstrb,
    output reg  [31:0] unified_rdata,
    output reg         unified_ready,

    // Split Bus - Instructions
    input  wire        instr_valid,
    input  wire [31:0] instr_addr,
    output reg  [31:0] instr_rdata,
    output reg         instr_ready,

    // Data Bus
    input  wire        data_valid,
    input  wire [31:0] data_addr,
    input  wire [31:0] data_wdata,
    input  wire [3:0]  data_wstrb,
    output reg  [31:0] data_rdata,
    output reg         data_ready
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
    integer instr_reads = 0;
    integer data_reads = 0;
    integer data_writes = 0;
    integer mmio_reads = 0;
    integer mmio_writes = 0;
    integer error_count = 0;
    
    // Transaction tracking for back-to-back operations
    reg prev_data_valid = 0;
    reg prev_instr_valid = 0;
    reg [31:0] prev_data_addr = 0;
    reg [31:0] prev_instr_addr = 0;
    reg [3:0] prev_data_wstrb = 0;
    integer i;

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

    // Memory read function with debug
    function [31:0] read_word;
        input [31:0] addr;
        input [31:0] context; // 0=unified, 1=instr, 2=data
        reg [31:0] result;
        begin
            if (addr == MMIO_LOAD) begin
                result = load_input(1'b0);
                mmio_reads = mmio_reads + 1;
                if (VERBOSE) $display("[MEM] MMIO READ @ 0x%08X = 0x%08X (cycle %0d)", 
                                         addr, result, cycle_count);
            end else if (addr + 3 < MEM_SIZE) begin
                result = {mem[addr+3], mem[addr+2], mem[addr+1], mem[addr]};
                total_reads = total_reads + 1;
                
                if (context == 1) instr_reads = instr_reads + 1;
                else if (context == 2) data_reads = data_reads + 1;
                
                if (VERBOSE) begin
                    $display("[MEM] READ %s @ 0x%08X = 0x%08X (cycle %0d)", 
                           context == 1 ? "INSTR" : context == 2 ? "DATA" : "UNIFIED",
                           addr, result, cycle_count);
                end
                
                // Check for back-to-back reads to same location
                if (context == 2 && prev_data_valid && prev_data_addr == addr && prev_data_wstrb == 0) begin
                    if (VERBOSE) $display("[MEM] WARNING: Back-to-back DATA reads @ 0x%08X", addr);
                end
                if (context == 1 && prev_instr_valid && prev_instr_addr == addr) begin
                    if (VERBOSE) $display("[MEM] Back-to-back INSTR reads @ 0x%08X", addr);
                end
                
                // Check for suspicious address patterns
                if (addr >= 32'h80000000) begin
                    if (VERBOSE) $display("[MEM] WARNING: High address read @ 0x%08X", addr);
                end
                
            end else begin
                $display("**Memory read error: addr=0x%08X (out of bounds, max=0x%08X)", addr, MEM_SIZE-4);
                error_count = error_count + 1;
                result = 32'hxxxxxxxx;
            end
            
            read_word = result;
        end
    endfunction

    // Memory write task with debug
    task write_word;
        input [31:0] addr;
        input [31:0] data;
        input [3:0] strb;
        input [31:0] context; // 0=unified, 1=instr, 2=data
        begin
            if (addr == MMIO_WRITE) begin
                log_output(data);
                mmio_writes = mmio_writes + 1;
                if (VERBOSE) $display("[MEM] MMIO WRITE @ 0x%08X = 0x%08X (cycle %0d)", 
                                         addr, data, cycle_count);
            end else if (addr + 3 < MEM_SIZE) begin
                total_writes = total_writes + 1;
                if (context == 2) data_writes = data_writes + 1;
                
                if (VERBOSE) begin
                    $display("[MEM] WRITE %s @ 0x%08X = 0x%08X strb=%b (cycle %0d)", 
                           context == 2 ? "DATA" : "UNIFIED",
                           addr, data, strb, cycle_count);
                end
                
                if (strb[0]) mem[addr+0] <= data[7:0];
                if (strb[1]) mem[addr+1] <= data[15:8];
                if (strb[2]) mem[addr+2] <= data[23:16];
                if (strb[3]) mem[addr+3] <= data[31:24];
                
                // Check for partial writes
                if (strb != 4'b1111 && VERBOSE) begin
                    $display("[MEM] Partial write strb=%b @ 0x%08X", strb, addr);
                end
                
                // Check for back-to-back write-read to same location
                if (context == 2 && prev_data_valid && prev_data_addr == addr && prev_data_wstrb == 0) begin
                    if (VERBOSE) $display("[MEM] Write after read @ 0x%08X", addr);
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
                    if (VERBOSE) $display("[MEM] Input loaded: 0x%08X", val);
                end else begin
                    input_eof = 1;
                    $fclose(input_file);
                    input_file_opened = 0;
                    load_input = 32'hxxxxxxxx;
                    if (VERBOSE) $display("[MEM] Input file EOF reached");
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
            $display("  Total Reads:  %0d (Instr: %0d, Data: %0d)", total_reads, instr_reads, data_reads);
            $display("  Total Writes: %0d (Data: %0d)", total_writes, data_writes);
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
            prev_data_valid <= data_valid;
            prev_instr_valid <= instr_valid;
            prev_data_addr <= data_addr;
            prev_instr_addr <= instr_addr;
            prev_data_wstrb <= data_wstrb;
            
            // Periodic stats (every 100 cycles if verbose)
            if (VERBOSE  && cycle_count % 100 == 0 && cycle_count > 0) begin
                print_stats();
            end
        end
    end

    // Main memory logic with enhanced debug
    always @(posedge clk or negedge resetn) begin
        if (!resetn) begin
            unified_rdata <= 0;
            unified_ready <= 0;
            instr_rdata <= 0;
            instr_ready <= 0;
            data_rdata <= 0;
            data_ready <= 0;
            cycle_count <= 0;
            
            if (VERBOSE ) $display("[MEM] Reset completed");
        end else begin
            // Unified bus
            if (unified_valid && !unified_ready) begin
                if (VERBOSE ) $display("[MEM] UNIFIED transaction start @ 0x%08X %s (cycle %0d)", 
                                         unified_addr, |unified_wstrb ? "WRITE" : "READ", cycle_count);
                
                if (|unified_wstrb) begin
                    write_word(unified_addr, unified_wdata, unified_wstrb, 0);
                    if (VERBOSE) $display("[MEM] UNIFIED write completed");
                end else begin
                    unified_rdata <= read_word(unified_addr, 0);
                    if (VERBOSE ) $display("[MEM] UNIFIED read completed");
                end
                unified_ready <= 1;
            end else begin
                unified_ready <= 0;
            end

            // Instruction bus
            if (instr_valid && !instr_ready) begin
                if (VERBOSE) $display("[MEM] INSTR fetch @ 0x%08X (cycle %0d)", instr_addr, cycle_count);
                
                instr_rdata <= read_word(instr_addr, 1);
                instr_ready <= 1;
                
                if (VERBOSE) $display("[MEM] INSTR fetch completed: 0x%08X", read_word(instr_addr, 1));
            end else begin
                instr_ready <= 0;
            end

            // Data bus
            if (data_valid && !data_ready) begin
                if (VERBOSE ) $display("[MEM] DATA transaction @ 0x%08X %s (cycle %0d)", 
                                         data_addr, |data_wstrb ? "WRITE" : "READ", cycle_count);
                
                // Check for potentially problematic addresses
                if (data_addr[1:0] != 2'b00 && VERBOSE ) begin
                    $display("[MEM] WARNING: Unaligned data access @ 0x%08X", data_addr);
                end
                
                if (^data_addr === 1'bx) begin
                    $display("**[MEM] CRITICAL: X-state in data address @ cycle %0d", cycle_count);
                    $display("  data_addr = 0x%08X", data_addr);
                    error_count = error_count + 1;
                    data_rdata <= 32'hxxxxxxxx;
                end else if (|data_wstrb) begin
                    write_word(data_addr, data_wdata, data_wstrb, 2);
                    if (VERBOSE) $display("[MEM] DATA write completed");
                end else begin
                    data_rdata <= read_word(data_addr, 2);
                    if (VERBOSE) $display("[MEM] DATA read completed: 0x%08X", read_word(data_addr, 2));
                end
                data_ready <= 1;
            end else begin
                data_ready <= 0;
            end
        end
    end


endmodule
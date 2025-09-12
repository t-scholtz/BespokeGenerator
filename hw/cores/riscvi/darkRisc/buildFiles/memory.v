// Dual-Port Memory Module for DarkRISCV - Separate Instruction and Data Ports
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

    // Instruction Port
    input  wire        ireq,
    input  wire [31:0] iaddr,
    output reg  [31:0] irdata,
    output reg         iready,

    // Data Port  
    input  wire        dreq,
    input  wire [31:0] daddr,
    input  wire [31:0] dwdata,
    input  wire [3:0]  dwstrb,
    output reg  [31:0] drdata,
    output reg         dready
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
    integer total_ireads = 0;
    integer total_dreads = 0;
    integer total_dwrites = 0;
    integer mmio_reads = 0;
    integer mmio_writes = 0;
    integer error_count = 0;
    
    // Transaction tracking
    reg prev_ireq = 0;
    reg prev_dreq = 0;
    reg [31:0] prev_iaddr = 0;
    reg [31:0] prev_daddr = 0;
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

    // Instruction memory read function
    function [31:0] read_instruction;
        input [31:0] read_addr;
        reg [31:0] result;
        begin
            if (read_addr + 3 < MEM_SIZE) begin
                result = {mem[read_addr+3], mem[read_addr+2], mem[read_addr+1], mem[read_addr]};
                total_ireads = total_ireads + 1;
                
                if (VERBOSE >= 2) begin
                    $display("[MEM] IREAD @ 0x%08X = 0x%08X (cycle %0d)", 
                           read_addr, result, cycle_count);
                end
                
                // Check for misaligned instruction fetch
                if (read_addr[1:0] != 2'b00 && VERBOSE >= 1) begin
                    $display("[MEM] WARNING: Misaligned instruction fetch @ 0x%08X", read_addr);
                end
                
            end else begin
                $display("**Instruction fetch error: addr=0x%08X (out of bounds, max=0x%08X)", read_addr, MEM_SIZE-4);
                error_count = error_count + 1;
                result = 32'h00000013; // nop instruction on error
            end
            
            read_instruction = result;
        end
    endfunction

    // Data memory read function with MMIO support
    function [31:0] read_data;
        input [31:0] read_addr;
        reg [31:0] result;
        begin
            if (read_addr == MMIO_LOAD) begin
                result = load_input(1'b0);
                mmio_reads = mmio_reads + 1;
                if (VERBOSE) $display("[MEM] MMIO READ @ 0x%08X = 0x%08X (cycle %0d)", 
                                         read_addr, result, cycle_count);
            end else if (read_addr + 3 < MEM_SIZE) begin
                result = {mem[read_addr+3], mem[read_addr+2], mem[read_addr+1], mem[read_addr]};
                total_dreads = total_dreads + 1;
                
                if (VERBOSE >= 2) begin
                    $display("[MEM] DREAD @ 0x%08X = 0x%08X (cycle %0d)", 
                           read_addr, result, cycle_count);
                end
                
                // Check for back-to-back reads to same location
                if (prev_dreq && prev_daddr == read_addr && VERBOSE >= 2) begin
                    $display("[MEM] Back-to-back data reads @ 0x%08X", read_addr);
                end
                
            end else begin
                $display("**Data read error: addr=0x%08X (out of bounds, max=0x%08X)", read_addr, MEM_SIZE-4);
                error_count = error_count + 1;
                result = 32'hxxxxxxxx;
            end
            
            read_data = result;
        end
    endfunction

    // Data memory write task with MMIO support
    task write_data;
        input [31:0] write_addr;
        input [31:0] data;
        input [3:0] strb;
        begin
            if (write_addr == MMIO_WRITE) begin
                log_output(data);
                mmio_writes = mmio_writes + 1;
                if (VERBOSE) $display("[MEM] MMIO WRITE @ 0x%08X = 0x%08X (cycle %0d)", 
                                         write_addr, data, cycle_count);
            end else if (write_addr + 3 < MEM_SIZE) begin
                total_dwrites = total_dwrites + 1;
                
                if (VERBOSE >= 2) begin
                    $display("[MEM] DWRITE @ 0x%08X = 0x%08X strb=%b (cycle %0d)", 
                           write_addr, data, strb, cycle_count);
                end
                
                if (strb[0]) mem[write_addr+0] <= data[7:0];
                if (strb[1]) mem[write_addr+1] <= data[15:8];
                if (strb[2]) mem[write_addr+2] <= data[23:16];
                if (strb[3]) mem[write_addr+3] <= data[31:24];
                
                // Check for partial writes
                if (strb != 4'b1111 && VERBOSE >= 2) begin
                    $display("[MEM] Partial write strb=%b @ 0x%08X", strb, write_addr);
                end
                
            end else begin
                $display("**Data write error: addr=0x%08X (out of bounds, max=0x%08X)", write_addr, MEM_SIZE-4);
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
                    if (VERBOSE >= 2) $display("[MEM] Input loaded: 0x%08X", val);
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
        integer f, j;
        reg [31:0] word;
        begin
            f = $fopen(DUMP_FILE, "w");
            if (f) begin
                for (j = 0; j < MEM_SIZE; j = j + 4) begin
                    if (j % 64 == 0) $fdisplay(f, "@%08X", j);
                    word = {mem[j+3], mem[j+2], mem[j+1], mem[j]};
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
            $display("  Instruction Reads: %0d", total_ireads);
            $display("  Data Reads:        %0d", total_dreads);
            $display("  Data Writes:       %0d", total_dwrites);
            $display("  MMIO Reads:        %0d", mmio_reads);
            $display("  MMIO Writes:       %0d", mmio_writes);
            $display("  Errors:            %0d", error_count);
            $display("  Total Memory Ops:  %0d", total_ireads + total_dreads + total_dwrites);
            $display("=====================================");
        end
    endtask

    // Track cycle count and previous transaction state
    always @(posedge clk) begin
        if (resetn) begin
            cycle_count <= cycle_count + 1;
            
            // Track previous state for back-to-back detection
            prev_ireq <= ireq;
            prev_dreq <= dreq;
            prev_iaddr <= iaddr;
            prev_daddr <= daddr;
            
            // Periodic stats (every 1000 cycles if verbose)
            if (VERBOSE >= 1 && cycle_count % 1000 == 0 && cycle_count > 0) begin
                print_stats();
            end
        end
    end

    // Instruction port logic
    always @(posedge clk or negedge resetn) begin
        if (!resetn) begin
            irdata <= 0;
            iready <= 0;
        end else begin
            if (ireq && !iready) begin
                if (VERBOSE >= 2) $display("[MEM] Instruction fetch @ 0x%08X (cycle %0d)", iaddr, cycle_count);
                
                // Check for X-state in address
                if (^iaddr === 1'bx) begin
                    $display("**[MEM] CRITICAL: X-state in instruction address @ cycle %0d", cycle_count);
                    error_count = error_count + 1;
                    irdata <= 32'h00000013; // nop on error
                end else begin
                    irdata <= read_instruction(iaddr);
                end
                iready <= 1;
            end else begin
                iready <= 0;
            end
        end
    end

    // Data port logic  
    always @(posedge clk or negedge resetn) begin
        if (!resetn) begin
            drdata <= 0;
            dready <= 0;
        end else begin
            if (dreq && !dready) begin
                if (VERBOSE >= 2) $display("[MEM] Data access @ 0x%08X %s (cycle %0d)", 
                                         daddr, |dwstrb ? "WRITE" : "READ", cycle_count);
                
                // Check for X-state in address
                if (^daddr === 1'bx) begin
                    $display("**[MEM] CRITICAL: X-state in data address @ cycle %0d", cycle_count);
                    error_count = error_count + 1;
                    drdata <= 32'hxxxxxxxx;
                end else if (|dwstrb) begin
                    // Write operation
                    write_data(daddr, dwdata, dwstrb);
                end else begin
                    // Read operation
                    drdata <= read_data(daddr);
                end
                dready <= 1;
            end else begin
                dready <= 0;
            end
        end
    end

    // Reset initialization
    always @(negedge resetn) begin
        if (!resetn) begin
            cycle_count <= 0;
            if (VERBOSE >= 1) $display("[MEM] Reset completed - DarkRISCV dual-port memory interface");
        end
    end

endmodule
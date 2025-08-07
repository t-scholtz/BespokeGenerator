module memory_controller (
    input         clk,
    input         resetn,
    
    // Unified Bus Interface (for CPUs like PicoRV32)
    input         unified_valid,
    input         unified_instr,
    input  [31:0] unified_addr,
    input  [31:0] unified_wdata,
    input  [3:0]  unified_wstrb,
    output [31:0] unified_rdata,
    output        unified_ready,
    
    // Separate Instruction Bus Interface (for CPUs like DarkRISCV)
    input         instr_valid,
    input  [31:0] instr_addr,
    output [31:0] instr_rdata,
    output        instr_ready,
    
    // Separate Data Bus Interface (for CPUs like DarkRISCV)
    input         data_valid,
    input  [31:0] data_addr,
    input  [31:0] data_wdata,
    input  [3:0]  data_wstrb,
    output [31:0] data_rdata,
    output        data_ready
);

    // Memory array and MMIO addresses
    localparam MEM_SIZE = 128 * 1024; // 128KB
    localparam MMIO_LOAD = 32'h0001FFF0;
    localparam MMIO_WRITE = 32'h0001FFF4;
    
    reg [7:0] mem [0:MEM_SIZE-1];
    
    // File I/O state
    integer input_file;
    integer init_file;
    reg input_open;
    reg input_eof;
    reg input_error;
    
    // Separate memory interface registers for instruction and data
    reg [31:0] instr_rdata_reg;
    reg        instr_ready_reg;
    reg [31:0] data_rdata_reg;
    reg        data_ready_reg;
    reg [31:0] unified_rdata_reg;
    reg        unified_ready_reg;
    
    // Output assignments
    assign instr_rdata = instr_rdata_reg;
    assign instr_ready = instr_ready_reg;
    assign data_rdata = data_rdata_reg;
    assign data_ready = data_ready_reg;
    assign unified_rdata = unified_rdata_reg;
    assign unified_ready = unified_ready_reg;
    
    // Initialize memory and file I/O
    initial begin
        $readmemh("output/source.hex", mem);
        input_open = 0;
        input_eof = 0;
        input_error = 0;
        
        // Clear output file
        init_file = $fopen("output/output.hex", "w");
        if (init_file)
            $fclose(init_file);
        else
            $display("Error: Could not reset output.hex");
    end
    
    // Helper function to read 32-bit word from memory
    function [31:0] read_memory_word;
        input [31:0] addr;
        begin
            if (addr == MMIO_LOAD) begin
                read_memory_word = load_input_value(1'b0);
            end else if (addr < MEM_SIZE && (addr + 3) < MEM_SIZE) begin
                read_memory_word = {
                    mem[addr + 3],
                    mem[addr + 2],
                    mem[addr + 1],
                    mem[addr + 0]
                };
            end else begin
                $display("Error: Out of bounds read at 0x%08x", addr);
                read_memory_word = 32'hXXXXXXXX;
            end
        end
    endfunction
    
    // Helper task to write 32-bit word to memory
    task write_memory_word;
        input [31:0] addr;
        input [31:0] data;
        input [3:0] strb;
        begin
            if (addr == MMIO_WRITE) begin
                log_output(data);
            end else if (addr < MEM_SIZE && (addr + 3) < MEM_SIZE) begin
                if (strb[0]) mem[addr + 0] <= data[7:0];
                if (strb[1]) mem[addr + 1] <= data[15:8];
                if (strb[2]) mem[addr + 2] <= data[23:16];
                if (strb[3]) mem[addr + 3] <= data[31:24];
            end else begin
                $display("Error: Out of bounds write at 0x%08x", addr);
            end
        end
    endtask
    
    // Main memory logic - handle all three interfaces independently
    always @(posedge clk or negedge resetn) begin
        if (!resetn) begin
            instr_ready_reg <= 0;
            instr_rdata_reg <= 32'h0;
            data_ready_reg <= 0;
            data_rdata_reg <= 32'h0;
            unified_ready_reg <= 0;
            unified_rdata_reg <= 32'h0;
            
            // Close input file if open
            if (input_open) begin
                $fclose(input_file);
                input_open <= 0;
                input_eof <= 0;
            end
        end else begin
            // Handle instruction bus
            if (instr_valid) begin
                if (!instr_ready_reg) begin
                    // New request - fetch data and assert ready
                    instr_ready_reg <= 1;
                    instr_rdata_reg <= read_memory_word(instr_addr);
                end else begin
                    // Request completed - deassert ready and fetch new data
                    instr_ready_reg <= 0;
                end
            end else begin
                instr_ready_reg <= 0;
            end
            
            // Handle data bus (reads and writes)
            if (data_valid) begin
                if (!data_ready_reg) begin
                    // New request
                    data_ready_reg <= 1;
                    if (|data_wstrb) begin
                        // Write operation
                        write_memory_word(data_addr, data_wdata, data_wstrb);
                        data_rdata_reg <= 32'h0; // Writes don't return data
                    end else begin
                        // Read operation
                        data_rdata_reg <= read_memory_word(data_addr);
                    end
                end else begin
                    // Request completed
                    data_ready_reg <= 0;
                end
            end else begin
                data_ready_reg <= 0;
            end
            
            // Handle unified bus (for PicoRV32 and other single-bus CPUs)
            if (unified_valid) begin
                if (!unified_ready_reg) begin
                    // New request
                    unified_ready_reg <= 1;
                    if (|unified_wstrb) begin
                        // Write operation
                        write_memory_word(unified_addr, unified_wdata, unified_wstrb);
                        unified_rdata_reg <= 32'h0; // Writes don't return data
                    end else begin
                        // Read operation
                        unified_rdata_reg <= read_memory_word(unified_addr);
                    end
                end else begin
                    // Request completed
                    unified_ready_reg <= 0;
                end
            end else begin
                unified_ready_reg <= 0;
            end
        end
    end
    
    // File I/O functions (same as before)
    function [31:0] load_input_value;
        input dummy;
        reg [31:0] val;
        integer r;
        begin
            if (!input_open && !input_eof && !input_error) begin
                input_file = $fopen("hw/processor/input.hex", "r");
                if (input_file) begin
                    input_open = 1;
                end else begin
                    $display("XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX");
                    $display("Warning: Could not open input.hex file, returning X's");
                    $display("XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX");
                    input_error = 1;
                end
            end
            
            if (input_open && !input_eof && !input_error) begin
                r = $fscanf(input_file, "%h\n", val);
                if (r != 1) begin
                    $display("Info: End of input file reached");
                    $fclose(input_file);
                    input_open = 0;
                    input_eof = 1;
                    load_input_value = 32'hXXXXXXXX;
                end else begin
                    load_input_value = val;
                end
            end else begin
                load_input_value = 32'hXXXXXXXX;
            end
        end
    endfunction
    
    task log_output;
        input [31:0] value;
        integer file;
        begin
            file = $fopen("output/output.hex", "a");
            if (file) begin
                $fdisplay(file, "%08X", value);
                $fclose(file);
            end else begin
                $display("Error: Could not open output.hex for writing");
            end
        end
    endtask
    
    // Memory dump task
    task dump_memory;
        integer i;
        integer file;
        reg [31:0] word;
        begin
            file = $fopen("output/memory_dump.hex", "w");
            if (file) begin
                for (i = 0; i < MEM_SIZE; i = i + 4) begin
                    if (i % 64 == 0)
                        $fdisplay(file, "@%08X", i);
                    word = {mem[i+3], mem[i+2], mem[i+1], mem[i]};
                    $fdisplay(file, "%08X", word);
                end
                $fclose(file);
            end else begin
                $display("Error: Could not open memory_dump.hex for writing");
            end
        end
    endtask
    
endmodule
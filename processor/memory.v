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
    localparam MEM_SIZE = 128 * 1024; // 128kiB
    localparam MMIO_LOAD = 32'h0001FFF0;   // Near top of memory
    localparam MMIO_WRITE = 32'h0001FFF4;

    integer input_file;
    reg input_open;
    reg input_eof;

    reg [7:0] mem [0:MEM_SIZE-1];
    reg [31:0] rdata_reg;
    assign rdata = rdata_reg;

    initial begin
        $readmemh("output/source.hex", mem);
        input_open = 0;
        input_eof = 0;
    end

    always @(posedge clk or negedge resetn) begin
        if (!resetn) begin
            ready <= 0;
            rdata_reg <= 32'h0;
            // Close input file if it was open
            if (input_open) begin
                $fclose(input_file);
                input_open <= 0;
                input_eof <= 0;
            end
        end else begin
            ready <= 0;
            
            if (valid && !ready) begin
                ready <= 1;

                // Handle write access
                if (|wstrb) begin
                    if (addr == MMIO_WRITE) begin
                        log_output(wdata);  // log the output
                    end else if (addr < MEM_SIZE && (addr + 3) < MEM_SIZE) begin
                        // Proper bounds checking to prevent wraparound
                        if (wstrb[0]) mem[addr + 0] <= wdata[7:0];
                        if (wstrb[1]) mem[addr + 1] <= wdata[15:8];
                        if (wstrb[2]) mem[addr + 2] <= wdata[23:16];
                        if (wstrb[3]) mem[addr + 3] <= wdata[31:24];
                    end
                    // Note: Invalid writes are silently ignored
                end 
                // Handle read access
                else begin
                    if (addr == MMIO_LOAD) begin
                        rdata_reg <= load_input_value(1'b0);  // Pass dummy value
                    end else if (addr < MEM_SIZE && (addr + 3) < MEM_SIZE) begin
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
    end

    // Memory Dump Task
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

    // Read in input values - improved with proper file handling
    function [31:0] load_input_value;
        input dummy; // Dummy input required by Verilog
        reg [31:0] val;
        integer r;
        begin
            if (!input_open && !input_eof) begin
                input_file = $fopen("processor/input_val.hex", "r");
                if (input_file) begin
                    input_open = 1;
                end else begin
                    $display("Warning: Could not open input_val.hex");
                    input_eof = 1;
                end
            end

            if (input_open && !input_eof) begin
                r = $fscanf(input_file, "%h\n", val);
                if (r != 1) begin
                    // EOF or parse error - close file
                    $fclose(input_file);
                    input_open = 0;
                    input_eof = 1;
                    val = 32'hDEADDEAD;
                end
            end else begin
                $display("Blank read");
                val = 32'hXXXXXXXX;
            end

            load_input_value = val;
        end
    endfunction

    task log_output;
        input [31:0] value;
        integer file;
        begin
            file = $fopen("output/observed_outputs.hex", "a"); // Append mode
            if (file) begin
                $fdisplay(file, "%08X", value);
                $fclose(file);
            end else begin
                $display("Error: Could not open observed_outputs.hex for writing");
            end
        end
    endtask

endmodule
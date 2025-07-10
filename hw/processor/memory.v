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
    integer init_file;
    reg input_open;
    reg input_eof;
    reg input_error;
    reg input_force_x;
    reg input_first_read;

    reg [7:0] mem [0:MEM_SIZE-1];
    reg [31:0] rdata_reg;
    assign rdata = rdata_reg;

    initial begin
        $readmemh("output/source.hex", mem);
        input_open = 0;
        input_eof = 0;
        input_error = 0;
        input_force_x = 0;
        input_first_read = 1;

            // Clear observed_outputs.hex at the start of simulation
        init_file = $fopen("output/observed_outputs.hex", "w");
        if (init_file)
            $fclose(init_file);
        else
            $display("Error: Could not reset observed_outputs.hex");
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
                        $display("Error: Out of bounds read detected");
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
            if (input_error || input_force_x) begin
                load_input_value = 32'hXXXXXXXX;
            end
            else begin
                // Try to open file if not already open
                if (!input_open && !input_eof && !input_error) begin
                    input_file = $fopen("hw/processor/input.hex", "r");
                    if (input_file) begin
                        input_open = 1;
                    end else begin
                        $display("Error: Could not open input.hex file");
                        input_error = 1;
                        load_input_value = 32'hXXXXXXXX;
                    end
                end
                if (input_open && !input_eof && !input_error) begin
                    r = $fscanf(input_file, "%h\n", val);
                    if (r != 1) begin
                        $display("Error: Trouble reading file");
                        $fclose(input_file);
                        input_open = 0;
                        input_eof = 1;
                        val = 32'hXXXXXXXX;
                    end else begin
                        // Check if this is the first read and if it's xxxxxxxx
                        if (!input_first_read) begin
                            input_first_read = 1;
                            if (val === 32'hxxxxxxxx) begin
                                input_force_x = 1;
                                val = 32'hXXXXXXXX;
                            end
                        end
                    end
                    load_input_value = val;
                end 
            end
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
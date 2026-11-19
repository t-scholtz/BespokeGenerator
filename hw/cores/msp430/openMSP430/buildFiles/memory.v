//----------------------------------------------------------------------------
// ROM Module - Program Memory
// Based on openMSP430 RAM template but adapted for ROM with code loading
//----------------------------------------------------------------------------

module rom (

// OUTPUTs
    ram_dout,                      // ROM data output
// INPUTs
    ram_addr,                      // ROM address (word address)
    ram_cen,                       // ROM chip enable (low active)
    ram_clk,                       // ROM clock
    ram_din,                       // ROM data input (unused for ROM)
    ram_wen                        // ROM write enable (unused for ROM)
);

// PARAMETERs
//============
parameter ADDR_MSB   = 6;          // MSB of the address bus
parameter MEM_SIZE   = 256;        // Memory size in bytes (will be divided by 2 for words)
parameter CODE_FILE  = "code.hex"; // Program hex file (16-bit words)
parameter VERBOSE    = 0;          // Debug verbosity level (0=off, 1=basic, 2=detailed)

// OUTPUTs
//============
output      [15:0] ram_dout;       // ROM data output

// INPUTs
//============
input [ADDR_MSB:0] ram_addr;       // ROM word address
input              ram_cen;        // ROM chip enable (low active)
input              ram_clk;        // ROM clock
input       [15:0] ram_din;        // ROM data input (unused)
input        [1:0] ram_wen;        // ROM write enable (unused)

// ROM Memory (16-bit word array)
//===============================
reg         [15:0] mem [0:(MEM_SIZE/2)];    // Word array for code storage
reg   [ADDR_MSB:0] ram_addr_reg;

// ROM Read Logic
//===============
always @(posedge ram_clk) begin
  if (~ram_cen)
    begin
        if ( ram_addr < (MEM_SIZE/2))
        begin
            ram_addr_reg <= ram_addr;
            if (VERBOSE >= 2) $display("[%0t] ROM READ: Addr=0x%04X, Data=0x%04X", $time, ram_addr, mem[ram_addr]);
        end
        else
        begin
            $display("[%0t] ROM READ: OUT OF BOUNDS - Addr=0x%04X (Max=0x%04X) 0x%04X", $time, ram_addr, (MEM_SIZE/2)-1, mem[(MEM_SIZE/2)] );
            ram_addr_reg <= (MEM_SIZE/2);
        end
    end
    else begin
    if (VERBOSE >= 2) $display("[%0t] Enable not set", $time);
    end
end

assign ram_dout = mem[ram_addr_reg];

// Initialize ROM from hex file
//=============================
integer i;
initial begin
    // Initialize memory to zero
    for (i = 0; i < (MEM_SIZE/2); i = i + 1) begin
        mem[i] = 16'hxxxx;
    end
    // out of bounds or invalid
    mem[(MEM_SIZE/2)] = 16'h0000;
    // Load program if file specified
    if (CODE_FILE != "") begin
        $readmemh(CODE_FILE, mem);
        if (VERBOSE >= 1) $display("ROM: Loaded %d words (%d bytes) from %s", MEM_SIZE/2, MEM_SIZE, CODE_FILE);

        // Debug: Print all memory contents
        if (VERBOSE >= 2) begin
            $display("ROM: Memory dump after loading:");
            for (i = 0; i < (MEM_SIZE/2); i = i + 1) begin
                if (~(^mem[i] === 1'bx ) ) begin  // Only print non-zero entries
                    $display("  ROM[0x%04X] = 0x%04X", i, mem[i]);
                end
            end
            $display("ROM: End of memory dump");
        end
    end
end

endmodule // rom

///----------------------------------------------------------------------------
// RAM Module - Data Memory
// Based on openMSP430 RAM template with added parameters
//----------------------------------------------------------------------------
module ram (
// OUTPUTs
    dmem_dout,                     // Data Memory data output
// INPUTs
    dmem_addr,                     // Data Memory address
    dmem_cen,                      // Data Memory chip enable (low active)
    dmem_en,                       // Data Memory enable (high active)
    dmem_clk,                      // Data Memory clock
    dmem_din,                      // Data Memory data input
    dmem_wen                       // Data Memory write enable (low active)
);

// PARAMETERs
//============
parameter ADDR_MSB  = 6;           // MSB of the address bus
parameter MEM_SIZE  = 256;         // Memory size in bytes
parameter VERBOSE   = 0;           // Debug verbosity level (0=off, 1=basic, 2=detailed)

// OUTPUTs
//============
output      [15:0] dmem_dout;      // Data Memory data output

// INPUTs
//============
input [ADDR_MSB:0] dmem_addr;      // Data Memory address
input              dmem_cen;       // Data Memory chip enable (low active)
input              dmem_en;        // Data Memory enable (high active)
input              dmem_clk;       // Data Memory clock
input       [15:0] dmem_din;       // Data Memory data input
input        [1:0] dmem_wen;       // Data Memory write enable (low active)

// RAM Memory
//============
reg         [15:0] mem [0:(MEM_SIZE/2)-1];
reg   [ADDR_MSB:0] dmem_addr_reg;

// Active when either enable signal asserts (cen is low-active, en is high-active)
wire               mem_active = (~dmem_cen) | dmem_en;

// Current word being addressed (combinational, used for partial writes and read display)
wire        [15:0] mem_val = mem[dmem_addr];

// RAM Read/Write Logic
//=====================
always @(posedge dmem_clk) begin
    if (mem_active) begin
        if (dmem_addr < (MEM_SIZE/2)) begin

            // Write operations
            if (dmem_wen == 2'b00) begin
                mem[dmem_addr] <= dmem_din;
                if (VERBOSE >= 2) $display("[%0t] DMEM WRITE FULL: Addr=0x%04X, Data=0x%04X",
                         $time, dmem_addr, dmem_din);
            end
            else if (dmem_wen == 2'b01) begin
                mem[dmem_addr] <= {dmem_din[15:8], mem_val[7:0]};
                if (VERBOSE >= 2) $display("[%0t] DMEM WRITE HIGH: Addr=0x%04X, Old=0x%04X, New=0x%04X",
                         $time, dmem_addr, mem_val, {dmem_din[15:8], mem_val[7:0]});
            end
            else if (dmem_wen == 2'b10) begin
                mem[dmem_addr] <= {mem_val[15:8], dmem_din[7:0]};
                if (VERBOSE >= 2) $display("[%0t] DMEM WRITE LOW: Addr=0x%04X, Old=0x%04X, New=0x%04X",
                         $time, dmem_addr, mem_val, {mem_val[15:8], dmem_din[7:0]});
            end
            // Read operation (wen == 2'b11)
            else begin
                // X-value check: warn if the stored word contains any unknown bits
                if (^mem_val === 1'bx) begin
                    if (VERBOSE >= 1) $display("[%0t] DMEM READ WARNING - Unknown (X) value at Addr=0x%04X, returning all X",
                             $time, dmem_addr);
                end
                else begin
                    if (VERBOSE >= 2) $display("[%0t] DMEM READ: Addr=0x%04X, Data=0x%04X",
                             $time, dmem_addr, mem_val);
                end
            end

            dmem_addr_reg <= dmem_addr;

        end
        else begin
            $display("[%0t] DMEM ACCESS OUT OF BOUNDS: Addr=0x%04X (Max=0x%04X)",
                     $time, dmem_addr, (MEM_SIZE/2)-1);
        end
    end
end

// Output: combinational read from registered address.
// Return the stored word as-is: unwritten bits stay X, written bits keep their
// value. (Forcing the whole word to X broke byte variables whose neighbouring
// byte was never written - the CPU branched on X and hung.)
assign dmem_dout = mem[dmem_addr_reg];

// Initialize RAM to zero
//=======================
integer i;
initial begin
    for (i = 0; i < (MEM_SIZE/2); i = i + 1)
        mem[i] = 16'hxxxx;
    mem[MEM_SIZE] = 16'h0000;
    mem[0] = 16'h0000;
    dmem_addr_reg = {(ADDR_MSB+1){1'b0}};
    if (VERBOSE >= 1) $display("DMEM: Initialized %0d words (%0d bytes)", MEM_SIZE/2, MEM_SIZE);
end

endmodule // ram

//----------------------------------------------------------------------------
// MMIO Peripheral Module - Memory-Mapped I/O Handler
// Handles file I/O and trap functionality for MSP430 system
//----------------------------------------------------------------------------

module mmio_peripheral #(
    parameter INPUT_FILE = "input.hex",
    parameter OUTPUT_FILE = "out.txt",
    parameter VERBOSE = 0
)(
    // Clock and reset
    input  wire        mclk,
    input  wire        puc_rst,
    
    // Peripheral interface
    input  wire [13:0] per_addr,
    input  wire [15:0] per_din,
    output wire [15:0] per_dout,
    input  wire  [1:0] per_we,
    input  wire        per_en,
    
    // Trap output
    output wire        cpu_trap
);

//============================================================================
// MMIO Address Definitions
//============================================================================
localparam MMIO_INPUT  = 14'h01;  // Input address (reads from input.hex)
localparam MMIO_OUTPUT = 14'h03;  // Output address (writes to output.hex)

//============================================================================
// Internal Registers and Signals
//============================================================================

// File handling
integer input_file;
integer output_file;
reg files_initialized;
reg trap_triggered;
reg input_eof;

// MMIO address decoding
wire is_mmio_input       = (per_addr == MMIO_INPUT) || (per_addr == (MMIO_INPUT + 16'h0001));
wire is_mmio_input_lower = (per_addr == MMIO_INPUT);
wire is_mmio_input_upper = (per_addr == (MMIO_INPUT + 16'h0001));

wire is_mmio_output      = (per_addr == MMIO_OUTPUT) || (per_addr == (MMIO_OUTPUT + 16'h0001));
wire is_mmio_output_lower= (per_addr == MMIO_OUTPUT);
wire is_mmio_output_upper= (per_addr == (MMIO_OUTPUT + 16'h0001));

wire is_mmio_access      = is_mmio_input | is_mmio_output ;

// Peripheral data output register
reg [15:0] per_dout_reg;


//============================================================================
// MMIO Logic - State for 32-bit input handling
//============================================================================
reg [31:0]  current_input_value;
reg         input_value_valid;
reg         lower_bits_read;  // Track if lower 16 bits were read
reg         upper_bits_read;

//============================================================================
// Initialization
//============================================================================
initial begin
    files_initialized = 1'b0;
    trap_triggered = 1'b0;
    input_file = 0;
    input_value_valid = 0;
    output_file = 0;
    per_dout_reg = 16'h0000;
    input_eof = 0;
    #1;
    init_files();
end

//============================================================================
// File Operations
//============================================================================

// File initialization task
task init_files;
begin
    files_initialized = 1'b1;
    
    // Open input file for reading
    if (INPUT_FILE != "") begin
        input_file = $fopen(INPUT_FILE, "r");
        if (input_file == 0) begin
            $display("MMIO ERROR: Could not open input file %s", INPUT_FILE);
        end else begin
            if (VERBOSE >= 1) $display("MMIO: Opened input file %s", INPUT_FILE);
        end
    end

    // Open output file for writing
    if (OUTPUT_FILE != "") begin
        output_file = $fopen(OUTPUT_FILE, "w");
        if (output_file == 0) begin
            $display("MMIO ERROR: Could not open output file %s", OUTPUT_FILE);
        end else begin
            if (VERBOSE >= 1) $display("MMIO: Opened output file %s", OUTPUT_FILE);
        end
    end
end
endtask

//============================================================================
// MMIO Logic - Main peripheral access handler
//============================================================================
always @(negedge mclk) begin
    if (per_en && is_mmio_access) begin
        if (|per_we) begin  // Write operation
            if (is_mmio_output) begin
                // Write to output file
                if (files_initialized && output_file != 0) begin
                    $fwrite(output_file, "%04x\n", per_din);
                    $fflush(output_file);
                    if (VERBOSE) $display("MMIO: Wrote 0x%04x to output file", per_din);
                end
            end
            else if (is_mmio_input) begin
                if (VERBOSE) $display("MMIO: Warning - write to input address ignored, 0x%04x", per_addr);
            end
        end
        else begin  // Read operation
            if (is_mmio_input_lower || is_mmio_input_upper) begin
                // Handle input reads
                if (input_file == 0) begin
                    // No input file available
                    per_dout_reg <= 16'hxxxx;
                    if (VERBOSE) $display("MMIO: No input file, returning X's");
                end
                else if (!files_initialized || input_eof) begin
                    // Files not ready or EOF reached
                    per_dout_reg <= 16'hFFFF;
                    if (VERBOSE && input_eof) $display("MMIO: EOF reached, returning 0xFFFF");
                end
                else if (!input_value_valid) begin
                    // Need to load new 32-bit value
                    if ($fscanf(input_file, "%x\n", current_input_value) == 1) begin
                        input_value_valid <= 1'b1;
                        lower_bits_read <= 1'b0;
                        upper_bits_read <= 1'b0;
                        
                        if (is_mmio_input_lower) begin
                            per_dout_reg <= current_input_value[15:0];
                            lower_bits_read <= 1'b1;
                            if (VERBOSE) $display("MMIO: Loaded 0x%08x, read lower: 0x%04x", current_input_value, current_input_value[15:0]);
                        end else begin
                            per_dout_reg <= current_input_value[31:16];
                            upper_bits_read <= 1'b1;
                            if (VERBOSE) $display("MMIO: Loaded 0x%08x, read upper: 0x%04x", current_input_value, current_input_value[31:16]);
                        end
                    end else begin
                        input_eof <= 1'b1;
                        per_dout_reg <= 16'hxxxx;
                        if (VERBOSE) $display("MMIO: Input file EOF reached");
                    end
                end
                else begin
                    // Value already loaded, return requested half
                    if (is_mmio_input_lower) begin
                        per_dout_reg <= current_input_value[15:0];
                        lower_bits_read <= 1'b1;
                        if (VERBOSE) $display("MMIO: Read lower: 0x%04x", current_input_value[15:0]);
                        
                        // Invalidate if both halves now read
                        if (upper_bits_read) begin
                            input_value_valid <= 1'b0;
                            lower_bits_read <= 1'b0;
                            upper_bits_read <= 1'b0;
                            if (VERBOSE) $display("MMIO: Both halves read, ready for next value");
                        end
                    end else begin
                        per_dout_reg <= current_input_value[31:16];
                        upper_bits_read <= 1'b1;
                        if (VERBOSE) $display("MMIO: Read upper: 0x%04x", current_input_value[31:16]);
                        
                        // Invalidate if both halves now read
                        if (lower_bits_read) begin
                            input_value_valid <= 1'b0;
                            lower_bits_read <= 1'b0;
                            upper_bits_read <= 1'b0;
                            if (VERBOSE) $display("MMIO: Both halves read, ready for next value");
                        end
                    end
                end
            end
            else if (is_mmio_output) begin
                // Output read returns 0
                per_dout_reg <= 16'h0000;
            end
        end
    end
    else if (per_en && ~is_mmio_access) begin
        // Non-MMIO peripheral access - return 0
        if (~|per_we) begin  // Read operation
            per_dout_reg <= 16'h0000;
        end
    end
end
//============================================================================
// Output Assignments
//============================================================================

// Peripheral data output assignment
assign per_dout = per_dout_reg;

// CPU trap detection (MMIO trap triggered)
assign cpu_trap = trap_triggered;

//============================================================================
// File Cleanup
//============================================================================
always @(posedge trap_triggered) begin
    if (files_initialized) begin
        #10; // Small delay to ensure all writes complete
        
        if (input_file != 0) begin
            $fclose(input_file);
            if (VERBOSE) $display("MMIO: Closed input file");
        end
        
        if (output_file != 0) begin
            $fclose(output_file);
            if (VERBOSE) $display("MMIO: Closed output file");
        end
    end
end

endmodule // mmio_peripheral
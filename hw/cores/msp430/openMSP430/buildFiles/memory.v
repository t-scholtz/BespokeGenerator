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
reg         [15:0] mem [0:(MEM_SIZE/2)-1];    // Word array for code storage
reg   [ADDR_MSB:0] ram_addr_reg;

// ROM Read Logic
//===============
always @(posedge ram_clk)
  if (~ram_cen & ram_addr < (MEM_SIZE/2))
    begin
      ram_addr_reg <= ram_addr;
      //$display("ROM READ: Addr=0x%04X, Data=0x%04X", ram_addr, mem[ram_addr]);
    end
  else if (~ram_cen)
    begin
      //$display("[%0t] ROM READ: OUT OF BOUNDS - Addr=0x%04X (Max=0x%04X)", $time, ram_addr, (MEM_SIZE/2)-1);
    end

assign ram_dout = mem[ram_addr_reg];

// Initialize ROM from hex file
//=============================
integer i;
initial begin
    // Initialize memory to zero
    for (i = 0; i < (MEM_SIZE/2); i = i + 1) begin
        mem[i] = 16'h0000;
    end
    
    // Load program if file specified
    if (CODE_FILE != "") begin
        $readmemh(CODE_FILE, mem);
        $display("ROM: Loaded %d words (%d bytes) from %s", MEM_SIZE/2, MEM_SIZE, CODE_FILE);
        
        // Debug: Print all memory contents
        $display("ROM: Memory dump after loading:");
        for (i = 0; i < (MEM_SIZE/2); i = i + 1) begin
            if (mem[i] != 16'h0000) begin  // Only print non-zero entries
                $display("  ROM[0x%04X] = 0x%04X", i, mem[i]);
            end
        end
        $display("ROM: End of memory dump");
    end
end

endmodule // rom

//----------------------------------------------------------------------------
// RAM Module - Data Memory 
// Based on openMSP430 RAM template with added parameters
//----------------------------------------------------------------------------

module ram (
// OUTPUTs
    ram_dout,                      // RAM data output
// INPUTs
    ram_addr,                      // RAM address
    ram_cen,                       // RAM chip enable (low active)
    ram_clk,                       // RAM clock
    ram_din,                       // RAM data input
    ram_wen                        // RAM write enable (low active)
);

// PARAMETERs
//============
parameter ADDR_MSB     = 6;            // MSB of the address bus
parameter MEM_SIZE     = 256;          // Memory size in bytes

// OUTPUTs
//============
output      [15:0] ram_dout;       // RAM data output

// INPUTs
//============
input [ADDR_MSB:0] ram_addr;       // RAM address
input              ram_cen;        // RAM chip enable (low active)
input              ram_clk;        // RAM clock
input       [15:0] ram_din;        // RAM data input
input        [1:0] ram_wen;        // RAM write enable (low active)

// RAM Memory
//============
reg         [15:0] mem [0:(MEM_SIZE/2)-1];
reg   [ADDR_MSB:0] ram_addr_reg;

wire        [15:0] mem_val = mem[ram_addr];

// RAM Read/Write Logic
always @(posedge ram_clk)
  if (~ram_cen & ram_addr < (MEM_SIZE/2))
    begin
      if      (ram_wen==2'b00) begin
        mem[ram_addr] <= ram_din;
        $display("[%0t] RAM WRITE FULL: Addr=0x%04X, Data=0x%04X", $time, ram_addr, ram_din);
      end
      else if (ram_wen==2'b01) begin
        mem[ram_addr] <= {ram_din[15:8], mem_val[7:0]};
        $display("[%0t] RAM WRITE HIGH: Addr=0x%04X, Old=0x%04X, New=0x%04X", 
                 $time, ram_addr, mem_val, {ram_din[15:8], mem_val[7:0]});
      end
      else if (ram_wen==2'b10) begin
        mem[ram_addr] <= {mem_val[15:8], ram_din[7:0]};
        $display("[%0t] RAM WRITE LOW: Addr=0x%04X, Old=0x%04X, New=0x%04X", 
                 $time, ram_addr, mem_val, {mem_val[15:8], ram_din[7:0]});
      end
      else begin
        $display("[%0t] RAM READ: Addr=0x%04X, Data=0x%04X", $time, ram_addr, mem_val);
      end
      ram_addr_reg <= ram_addr;
    end
  else if (~ram_cen) begin
    $display("[%0t] RAM ACCESS OUT OF BOUNDS: Addr=0x%04X (Max=0x%04X)", 
             $time, ram_addr, (MEM_SIZE/2)-1);
  end

assign ram_dout = mem[ram_addr_reg];

// Initialize RAM to zero
//======================
integer i;
initial begin
    for (i = 0; i < (MEM_SIZE/2); i = i + 1) begin
        mem[i] = 16'h0000;
    end
    $display("RAM: Initialized %d words (%d bytes)", MEM_SIZE/2, MEM_SIZE);
end

endmodule // ram

//----------------------------------------------------------------------------
// MMIO Peripheral Module - Memory-Mapped I/O Handler
// Handles file I/O and trap functionality for MSP430 system
//----------------------------------------------------------------------------

module mmio_peripheral #(
    parameter INPUT_FILE = "input.hex",
    parameter OUTPUT_FILE = "out.txt",
    parameter VERBOSE = 1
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
localparam MMIO_OUTPUT = 14'h02;  // Output address (writes to output.hex)
localparam MMIO_TRAP   = 14'h03;  // Trap address (triggers cpu_trap)

//============================================================================
// Internal Registers and Signals
//============================================================================

// File handling
integer input_file;
integer output_file;
reg files_initialized;
reg trap_triggered;

// MMIO address decoding
wire is_mmio_input  = (per_addr == MMIO_INPUT);
wire is_mmio_output = (per_addr == MMIO_OUTPUT);
wire is_mmio_trap   = (per_addr == MMIO_TRAP);
wire is_mmio_access = is_mmio_input | is_mmio_output | is_mmio_trap;

// Peripheral data output register
reg [15:0] per_dout_reg;

//============================================================================
// Initialization
//============================================================================
initial begin
    files_initialized = 1'b0;
    trap_triggered = 1'b0;
    input_file = 0;
    output_file = 0;
    per_dout_reg = 16'h0000;
    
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
            $display("MMIO: Opened input file %s", INPUT_FILE);
        end
    end
    
    // Open output file for writing
    if (OUTPUT_FILE != "") begin
        output_file = $fopen(OUTPUT_FILE, "w");
        if (output_file == 0) begin
            $display("MMIO ERROR: Could not open output file %s", OUTPUT_FILE);
        end else begin
            $display("MMIO: Opened output file %s", OUTPUT_FILE);
        end
    end
end
endtask

// Input file reading task
task read_next_input;
    output [15:0] data;
    reg [15:0] temp_data;
    integer scan_result;
begin
    data = 16'h0000;
    
    if (files_initialized && input_file != 0) begin
        scan_result = $fscanf(input_file, "%h", temp_data);
        if (scan_result == 1) begin
            data = temp_data[15:0];
            if (VERBOSE) $display("MMIO: Read 0x%04x from input file", data);
        end else begin
            data = 16'h0000;
            if (VERBOSE) $display("MMIO: End of input file or read error");
        end
    end else begin
        if (VERBOSE) $display("MMIO: Input file not available");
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
            else if (is_mmio_trap) begin
                // Trigger trap
                trap_triggered <= 1'b1;
                if (VERBOSE) $display("MMIO: Trap triggered by write to 0x%04x at time %t", per_addr, $time);
            end
            else if (is_mmio_input) begin
                if (VERBOSE) $display("MMIO: Warning - write to input address ignored");
            end
        end
        else begin  // Read operation
            if (is_mmio_input) begin
                // Read from input file
                read_next_input(per_dout_reg);
            end
            else if (is_mmio_trap) begin
                // Trigger trap
                trap_triggered <= 1'b1;
                per_dout_reg <= 16'hDEAD;  // Return distinctive value
                if (VERBOSE) $display("MMIO: Trap triggered by read from 0x%04x at time %t", per_addr, $time);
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

//============================================================================
// Debug Monitoring
//============================================================================

// Debug: Monitor Peripheral Access
always @(posedge mclk) begin
    if (per_en && is_mmio_access && VERBOSE) begin
        if (|per_we) begin  // Write operation
            $display("[%0t] MMIO WRITE: Addr=0x%04X, Data=0x%04X, WE=%b", 
                     $time, per_addr, per_din, per_we);
        end else begin  // Read operation
            $display("[%0t] MMIO READ:  Addr=0x%04X, Data=0x%04X", 
                     $time, per_addr, per_dout_reg);
        end
    end
end

endmodule // mmio_peripheral
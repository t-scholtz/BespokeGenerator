//----------------------------------------------------------------------------
// MSP430 CPU Interface - Clean minimal version for external testbench
// Connects openMSP430 core to RAM, ROM, and MMIO peripheral modules
//----------------------------------------------------------------------------

// Hard code duplicates of these values in this file as makes building with core and netlist easier
// `ifdef OMSP_NO_INCLUDE
// `else
// `include "openMSP430_defines.v"
// `endif

`define PMEM_AWIDTH      15
`define PMEM_SIZE     49152

`define DMEM_AWIDTH       13
`define DMEM_SIZE      10240

`define PER_AWIDTH         8
`define PER_SIZE         512

`define PMEM_MSB   `PMEM_AWIDTH-1
`define DMEM_MSB   `DMEM_AWIDTH-1
`define PER_MSB    `PER_AWIDTH-1

module cpu_interface #(
    parameter CODE_FILE = "code.hex",
    parameter INPUT_FILE = "input.hex", 
    parameter OUTPUT_FILE = "out.txt",
    parameter DUMP_FILE = "mem_dump.hex",
    parameter VCD_FILE = "waveform.vcd",
    parameter VERBOSE = 0
)(
    input  wire        clk,
    input  wire        resetn,
    output wire        cpu_trap,
    output wire        stall
    
);

//============================================================================
// Internal Signals
//============================================================================

//TODO Haven't been able to make a clean consistent way of existing run - lot of hacks to together atm, not differenece bewteen stall and trap as trap isn't really used
reg         x_prop_PC;
reg [3:0]  count;                 // Countdown timer after seeing 3fff
reg [15:0] last_executed_pc;   
reg reset;

// Clock and Reset
wire               mclk;
wire               aclk_en;
wire               smclk_en;
wire               puc_rst;

// Data Memory interface
wire [`DMEM_MSB:0] dmem_addr;
wire               dmem_cen;
wire        [15:0] dmem_din;
wire         [1:0] dmem_wen;
wire        [15:0] dmem_dout;
wire               stall_detected;
assign stall = 0;

// Program Memory interface
wire [`PMEM_MSB:0] pmem_addr;
wire               pmem_cen;
wire        [15:0] pmem_din;
wire         [1:0] pmem_wen;
wire        [15:0] pmem_dout;

// Peripheral interface
wire  [13:0] per_addr;
wire        [15:0] per_din;
wire        [15:0] per_dout;
wire         [1:0] per_we;
wire               per_en;

// Interrupts (tied off for minimal system)
wire        [13:0] irq_acc;
wire        [13:0] irq_in;

// Debug interface (minimal)
wire               dbg_freeze;
wire               dbg_uart_txd;

// MMIO trap signal
wire               mmio_trap;

//============================================================================
// ROM (Program Memory)
//============================================================================
rom #(
    .ADDR_MSB(`PMEM_MSB),
    .MEM_SIZE(`PMEM_SIZE),
    .CODE_FILE(CODE_FILE),
    .VERBOSE(VERBOSE)
) pmem_0 (
    // Outputs
    .ram_dout    (pmem_dout),
    
    // Inputs
    .ram_addr    (pmem_addr),
    .ram_cen     (pmem_cen),
    .ram_clk     (mclk),
    .ram_din     (pmem_din),
    .ram_wen     (pmem_wen)
);

//============================================================================
// RAM (Data Memory)
//============================================================================
ram #(
    .ADDR_MSB(`DMEM_MSB),
    .MEM_SIZE(`DMEM_SIZE),
    .VERBOSE(VERBOSE)
) dmem_0 (
    // Outputs
    .dmem_dout    (dmem_dout),
    
    // Inputs
    .dmem_addr    (dmem_addr),
    .dmem_cen     (dmem_cen),
    .dmem_clk     (mclk), 
    .dmem_din     (dmem_din),
    .dmem_wen     (dmem_wen)
);

//============================================================================
// MMIO Peripheral
//============================================================================
mmio_peripheral #(
    .INPUT_FILE  (INPUT_FILE),
    .OUTPUT_FILE (OUTPUT_FILE),
    .VERBOSE     (VERBOSE)
) mmio_0 (
    // Clock and reset
    .mclk        (mclk),
    .puc_rst     (puc_rst),
    
    // Peripheral interface
    .per_addr    (per_addr),
    .per_din     (per_din),
    .per_dout    (per_dout),
    .per_we      (per_we),
    .per_en      (per_en),
    
    // Trap output
    .cpu_trap    (mmio_trap)
);

//============================================================================
// MSP430 CPU Core
//============================================================================
openMSP430 cpu_core (
    // Clock and Reset outputs
    .mclk         (mclk),              // Main system clock
    .aclk_en      (aclk_en),           // ACLK enable
    .smclk_en     (smclk_en),          // SMCLK enable
    .puc_rst      (puc_rst),           // Main system reset
    
    // Program Memory interface
    .pmem_addr    (pmem_addr),         // Program Memory address
    .pmem_cen     (pmem_cen),          // Program Memory chip enable (low active)
    .pmem_din     (pmem_din),          // Program Memory data input  
    .pmem_wen     (pmem_wen),          // Program Memory write enable (low active)
    .pmem_dout    (pmem_dout),         // Program Memory data output
    
    // Data Memory interface
    .dmem_addr    (dmem_addr),         // Data Memory address
    .dmem_cen     (dmem_cen),          // Data Memory chip enable (low active)
    .dmem_din     (dmem_din),          // Data Memory data input
    .dmem_wen     (dmem_wen),          // Data Memory write enable (low active)
    .dmem_dout    (dmem_dout),         // Data Memory data output
    
    // Peripheral interface
    .per_addr     (per_addr),          // Peripheral address
    .per_din      (per_din),           // Peripheral data input
    .per_we       (per_we),            // Peripheral write enable (high active)
    .per_en       (per_en),            // Peripheral enable (high active)
    .per_dout     (per_dout),          // Peripheral data output
    
    // Interrupt interface
    .irq_acc      (irq_acc),           // Interrupt request accepted
    .irq          (irq_in),            // Maskable interrupts
    
    // Debug interface
    .dbg_freeze   (dbg_freeze),        // Freeze peripherals
    .dbg_uart_txd (dbg_uart_txd),      // Debug UART TXD
    
    // Input clocks and control
    .dco_clk      (clk),               // Fast oscillator (use external clock)
    .lfxt_clk     (1'b0),              // Low frequency oscillator (tied off)
    .reset_n      (resetn),            // Reset pin (low active)
    .cpu_en       (1'b1),              // Enable CPU code execution
    .dbg_en       (1'b0),              // Debug interface disabled
    .dbg_uart_rxd (1'b1),              // Debug UART RXD (idle high)
    .nmi          (1'b0)               // Non-maskable interrupt (tied off)
);

//============================================================================
// System Control
//============================================================================

// No interrupts - tie interrupt inputs to zero
assign irq_in = 14'h0000;

// CPU trap detection (PC reaches 0xFFFF OR MMIO trap triggered)
// Note: Using pmem_addr as substitute for inst_pc - timing may be slightly different
assign cpu_trap =  mmio_trap || stall_detected|x_prop_PC ;

//============================================================================
// Generate Waveform
//============================================================================
initial begin
    reset =0;
    wait(resetn == 1);
    $dumpfile(VCD_FILE);
    $dumpvars(0, cpu_core);
    if (VERBOSE >= 1) $display("[%0t] Waveform dump started: %s", $time, VCD_FILE);
    x_prop_PC = 0;
    count = 0;                 // Countdown timer after seeing 3fff
    last_executed_pc = 0;   
end

//============================================================================
// Debug Section - Simplified Monitoring (without msp_debug signals)
//============================================================================

// Debug: Monitor Peripheral Access
always @(posedge mclk) begin
    if (per_en && VERBOSE) begin  // When peripheral bus is enabled
        if (|per_we) begin  // Write operation
            $display("[%0t] PERIPH WRITE: Addr=0x%04X, Data=0x%04X, WE=%b", 
                     $time, per_addr, per_din, per_we);
        end else begin  // Read operation
            $display("[%0t] PERIPH READ:  Addr=0x%04X, Data=0x%04X", 
                     $time, per_addr, per_dout);
        end
    end
end


// Debug: Monitor Basic Instruction Execution (simplified)
// Infinite loop detection state

// Debug: Monitor Basic Instruction Execution (simplified)
always @(pmem_addr or pmem_dout) begin
    if (~pmem_cen && VERBOSE >= 2) begin  // Only when actually fetching from program memory
        $display("[%0t] INSTRUCTION FETCH: PC=0x%04X, Inst=0x%04X",
                $time,
                (pmem_addr << 1) + 16'h4000,
                pmem_dout);
    end


    if (pmem_dout == 16'h3fff && count == 0 && !pmem_cen) begin
        // First time seeing 3fff - start countdown window
        last_executed_pc <= pmem_addr;
        count <= 10;
        if (VERBOSE >= 1) $display("[%0t] Detected 3fff (jmp $) at PC=0x%04X, starting countdown", $time, pmem_addr);
        if (^pmem_addr === 1'bx ) begin
            x_prop_PC <= 1;
            $display("[%0t] 3fff + X-progation to PC - callsing stall", $time); 
        end
    end 
    else if (pmem_dout == 16'h3fff && count > 0 && !pmem_cen && last_executed_pc == pmem_addr) begin
        // Saw 3fff again at same PC within countdown window - infinite loop!
        x_prop_PC <= 1;
        $display("[%0t] Detected inf jump at PC=0x%04X, triggering stall", $time, pmem_addr); 
    end 
    
end

always @(dmem_addr) begin
    if (!dmem_cen && VERBOSE >= 2) begin  // Only when actually fetching from program memory
        $display("[%0t] Data FETCH: PC=0x%04X, Inst=0x%04X",
                $time,
                (dmem_addr << 1) + 16'h4000,
                dmem_dout);
    end

end

// Countdown timer - separate always block for cleaner logic
always @(posedge mclk) begin
    if (count > 0) begin
        count <= count - 1;
    end
end

// Debug: Monitor Interrupts
always @(posedge mclk) begin
    if (|irq_acc && VERBOSE) begin
        $display("[%0t] INTERRUPT: Vector accepted=%b", $time, irq_acc);
    end
    if (|irq_in && ~|irq_acc && VERBOSE) begin
        $display("[%0t] INTERRUPT: Vector pending=%b", $time, irq_in);
    end
end

// Debug: Monitor Reset Events
always @(posedge puc_rst) begin
    if (VERBOSE) $display("[%0t] === RESET ASSERTED ===", $time);
    if(reset) begin
        $display("[%0t] Second Reset detected, stalling early", $time);
        x_prop_PC <= 1;
    end else begin
        reset = 1;
    end
end

always @(negedge puc_rst) begin
    if (VERBOSE) $display("[%0t] === RESET RELEASED ===", $time);
end

// Debug: Monitor Program Counter Changes (simplified)
reg [15:0] prev_pmem_addr;
always @(posedge mclk) begin
    if (pmem_addr != prev_pmem_addr && VERBOSE >= 2 && !pmem_cen) begin
        $display("[%0t] PC CHANGE: 0x%04X -> 0x%04X", $time, prev_pmem_addr, pmem_addr);
        prev_pmem_addr = pmem_addr;
    end
end

// Debug: Monitor Trap Conditions
always @(posedge cpu_trap) begin
    if (pmem_addr == 16'hFFFF) begin
        $display("[%0t] === CPU TRAP: PC reached 0xFFFF ===", $time);
    end
    if (mmio_trap) begin
        $display("[%0t] === CPU TRAP: MMIO trap triggered ===", $time);
    end
end

// Debug: Cycle-by-cycle status (only if VERBOSE >= 2 to reduce noise)
always @(posedge mclk) begin
    if (VERBOSE >= 2) begin
        $display("=== CYCLE DEBUG @ time %t ===", $time);
        $display("CPU Status: reset=%b, mclk=%b", puc_rst, mclk);
        $display("CLOCKS: aclk_en=%b, smclk_en=%b", aclk_en, smclk_en);
        $display(""); // Empty line for readability
    end
end

endmodule
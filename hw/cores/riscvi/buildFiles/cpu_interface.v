// CPU Interface Template - DarkRISC Implementation
// Connects DarkRISC core to the unified testbench interface

module cpu_interface (
    input  wire        clk,
    input  wire        resetn,
    
    // Unified Memory Interface (not used for DarkRISC)
    output wire        unified_valid,
    output wire        unified_instr,
    output wire [31:0] unified_addr,
    output wire [31:0] unified_wdata,
    output wire [3:0]  unified_wstrb,
    input  wire [31:0] unified_rdata,
    input  wire        unified_ready,
    
    // Split Memory Interface (used for DarkRISC)
    output wire        instr_valid,
    output wire [31:0] instr_addr,
    input  wire [31:0] instr_rdata,
    input  wire        instr_ready,
    
    output wire        data_valid,
    output wire [31:0] data_addr,
    output wire [31:0] data_wdata,
    output wire [3:0]  data_wstrb,
    input  wire [31:0] data_rdata,
    input  wire        data_ready,
    
    // CPU Status (required for all cores)
    output wire [31:0] cpu_pc,      // Current program counter
    output wire        cpu_trap,    // High when CPU should stop (test complete)
    output wire [31:0] cpu_debug    // Optional debug info
);

    // =============================================================================
    // DarkRISC Core Interface Signals
    // =============================================================================
    
    // Internal core signals from DarkRISC
    wire [31:0] core_idata;   // instruction data from memory
    wire [31:0] core_iaddr;   // instruction address to memory
    wire        core_idreq;   // instruction request
    wire        core_idack;   // instruction acknowledge
    
    wire [31:0] core_datai;   // data input from memory
    wire [31:0] core_datao;   // data output to memory
    wire [31:0] core_daddr;   // data address
    wire [2:0]  core_dlen;    // data length
    wire [3:0]  core_dbe;     // data byte enable
    wire        core_drw;     // data read/write (1=write, 0=read)
    wire        core_drd;     // data read enable
    wire        core_dwr;     // data write enable
    wire        core_ddreq;   // data request
    wire        core_ddack;   // data acknowledge
    
    wire        core_berr;    // bus error
    wire        core_ebrk;    // execution break (trap signal)
    
    // Additional signals for proper trap detection
    wire [3:0]  core_debug_out; // Debug output from DarkRISC
    
    // =============================================================================
    // Trap Detection Logic
    // =============================================================================   
    reg trap_latched;
    
    always @(posedge clk) begin
        if (!resetn) begin
            trap_latched <= 1'b0;
        end else begin
            // Latch the trap condition - once set, stays set until reset
            if (core_ebrk) begin
                trap_latched <= 1'b1;
            end
        end
    end

    // =============================================================================
    // Interface Connections - Split I/D Bus Implementation
    // =============================================================================
    
    // Connect instruction interface
    assign instr_valid = core_idreq;
    assign instr_addr = core_iaddr;
    assign core_idata = instr_rdata;
    assign core_idack = instr_ready;
    
    // Connect data interface with proper read/write logic
    assign data_valid = core_ddreq;
    assign data_addr = core_daddr;
    assign data_wdata = core_datao;
    
    // Proper write strobe generation: only assert strobes during write operations
    // DarkRISC uses DWR for write enable and DBE for byte enables
    assign data_wstrb = core_dwr ? core_dbe : 4'b0000;
    
    assign core_datai = data_rdata;
    assign core_ddack = data_ready;
    
    // Disconnect unified interface (not used for DarkRISC)
    assign unified_valid = 1'b0;
    assign unified_instr = 1'b0;
    assign unified_addr = 32'b0;
    assign unified_wdata = 32'b0;
    assign unified_wstrb = 4'b0;
    
    // =============================================================================
    // Status Output Assignments
    // =============================================================================
    
    // Program Counter: Use instruction address
    assign cpu_pc = core_iaddr;
    
    // Trap signal: Use latched EBRK to ensure it stays asserted
    assign cpu_trap = trap_latched || core_ebrk;
    
    // Debug information: Include useful DarkRISC state
    assign cpu_debug = {
        24'h0,                  // Upper bits unused
        core_debug_out,         // DarkRISC debug output (4 bits)
        core_dlen,              // Data length (3 bits)  
        core_drw                // Data read/write flag (1 bit)
    };
    
    // Bus error handling - tie off for basic testbench
    assign core_berr = 1'b0;  // No bus errors from testbench
    
    // =============================================================================
    // DarkRISC Core Instantiation
    // =============================================================================
    
    darkriscv #(
    ) cpu_core (
        .CLK(clk),
        .RES(~resetn),          // DarkRISC uses active-high reset, interface uses active-low
        
`ifdef __INTERRUPT__
        .IRQ(1'b0),             // Tie off interrupt for now
`endif
        
        // Instruction interface
        .IDATA(core_idata),
        .IADDR(core_iaddr),
        .IDREQ(core_idreq),
        .IDACK(core_idack),
        
        // Data interface
        .DATAI(core_datai),
        .DATAO(core_datao),
        .DADDR(core_daddr),
        .DLEN(core_dlen),
        .DBE(core_dbe),
        .DRW(core_drw),
        .DRD(core_drd),
        .DWR(core_dwr),
        .DDREQ(core_ddreq),
        .DDACK(core_ddack),
        
        // Status and control
        .BERR(core_berr),
        .EBRK(core_ebrk),
        
`ifdef SIMULATION
        .ESIMREQ(1'b0),         // Tie off simulation request
        .ESIMACK(),             // Leave unconnected
`endif

`ifdef __COPROCESSOR__
        .CPR_REQ(),             // Coprocessor signals - leave unconnected for now
        .CPR_FCT3(),
        .CPR_FCT7(),
        .CPR_RS1(),
        .CPR_RS2(),
        .CPR_RDR(),
        .CPR_RDW(32'b0),
        .CPR_ACK(1'b0),
`endif

        .DEBUG(core_debug_out)  // Connect debug output
    );

endmodule
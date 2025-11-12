// DarkRISCV CPU Interface - Direct connection to dual-port memory
module cpu_interface #(
    parameter CODE_FILE = "code.hex",
    parameter INPUT_FILE = "input.hex", 
    parameter OUTPUT_FILE = "out.txt",
    parameter DUMP_FILE = "mem_dump.hex",
    parameter VCD_FILE = "waveform.vcd",
    parameter VERBOSE = 1,
    parameter MEM_SIZE = 512*1024
)(
    input wire clk,
    input wire resetn,
    output wire cpu_trap,
    output wire stall
);

// Internal core signals
wire core_res = !resetn;  // DarkRISCV uses active-high reset

// DarkRISCV instruction bus signals
wire [31:0] core_idata;
wire [31:0] core_iaddr; 
wire core_idreq;
wire core_idack;

// DarkRISCV data bus signals
wire [31:0] core_datai;
wire [31:0] core_datao;
wire [31:0] core_daddr;
wire [2:0] core_dlen;
wire [3:0] core_dbe;
wire core_drw;   // data read/write
wire core_drd;   // data read
wire core_dwr;   // data write  
wire core_ddreq; // data request
wire core_ddack; // data acknowledge
wire stall_detected;

wire core_berr;
wire [3:0] core_debug;

// VCD dump control
reg reset_done = 0;
reg dump_started = 0;

// Memory instruction port signals
wire imem_req;
wire [31:0] imem_addr;
wire [31:0] imem_rdata;
wire imem_ready;

// Memory data port signals  
wire dmem_req;
wire [31:0] dmem_addr;
wire [31:0] dmem_wdata;
wire [3:0] dmem_wstrb;
wire [31:0] dmem_rdata;
wire dmem_ready;

// Direct connections for instruction bus
assign imem_req = core_idreq;
assign imem_addr = core_iaddr;
assign core_idata = imem_rdata;
assign core_idack = imem_ready;

// Direct connections for data bus
assign dmem_req = core_ddreq;
assign dmem_addr = core_daddr;
assign dmem_wdata = core_datao;
assign dmem_wstrb = core_dwr ? core_dbe : 4'b0000;
assign core_datai = dmem_rdata;
assign core_ddack = dmem_ready;

// Bus error handling (no errors for now)
assign core_berr = 1'b0;

assign stall = stall_detected;

// Instantiate DarkRISCV core
darkriscv cpu_core (
    .CLK(clk),
    .RES(core_res),
    
    // Instruction bus
    .IDATA(core_idata),
    .IADDR(core_iaddr), 
    .IDREQ(core_idreq),
    .IDACK(core_idack),
    
    // Data bus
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
    
    .BERR(core_berr),
    .DEBUG(core_debug),
    .TRAP(cpu_trap)
);

// Instantiate dual-port memory
memory #(
    .MEM_SIZE(MEM_SIZE),
    .CODE_FILE(CODE_FILE),
    .INPUT_FILE(INPUT_FILE), 
    .OUTPUT_FILE(OUTPUT_FILE),
    .DUMP_FILE(DUMP_FILE),
    .VERBOSE(VERBOSE)
) ram (
    .clk(clk),
    .resetn(resetn),
    
    // Instruction port
    .ireq(imem_req),
    .iaddr(imem_addr),
    .irdata(imem_rdata),
    .iready(imem_ready),
    
    // Data port
    .dreq(dmem_req),
    .daddr(dmem_addr),
    .dwdata(dmem_wdata),
    .dwstrb(dmem_wstrb),
    .drdata(dmem_rdata),
    .dready(dmem_ready),
    .stall_detected(stall_detected)
);

// VCD dump control logic
always @(posedge clk) begin
    // Track when reset is complete
    if (resetn && !reset_done) begin
        reset_done = 1;
        if (VERBOSE) $display("[CPU_IF] Reset completed, preparing VCD dump");
    end
    
    // Start VCD dumping one cycle after reset is complete
    if (reset_done && !dump_started) begin
        dump_started = 1;
        $dumpfile(VCD_FILE);
        $dumpvars(0, cpu_interface); // Dump all signals in this module hierarchy
        if (VERBOSE) $display("[CPU_IF] VCD dump started: %s", VCD_FILE);
    end
end

// Reset logic for dump control
always @(negedge resetn) begin
    if (!resetn) begin
        reset_done <= 0;
        dump_started <= 0;
        if (VERBOSE) $display("[CPU_IF] Reset asserted, VCD dump will start after reset release");
    end
end

// Display initial configuration
initial begin
    if (VERBOSE) begin
        $display("=== DARKRISCV CPU INTERFACE CONFIGURATION ===");
        $display(" CODE_FILE: %s", CODE_FILE);
        $display(" INPUT_FILE: %s", INPUT_FILE);
        $display(" OUTPUT_FILE: %s", OUTPUT_FILE);
        $display(" DUMP_FILE: %s", DUMP_FILE);
        $display(" VCD_FILE: %s", VCD_FILE);
        $display(" MEM_SIZE: %0d KB", MEM_SIZE/1024);
        $display(" VERBOSE: %0d", VERBOSE);
        $display("=============================================");
    end
end

endmodule
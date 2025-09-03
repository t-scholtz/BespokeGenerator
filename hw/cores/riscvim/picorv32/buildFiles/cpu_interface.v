// CPU Interface - Connects Core to Unified Memory with VCD Dumping
module cpu_interface #(
    parameter CODE_FILE = "code.hex",
    parameter INPUT_FILE = "input.hex", 
    parameter OUTPUT_FILE = "out.txt",
    parameter DUMP_FILE = "mem_dump.hex",
    parameter VCD_FILE = "waveform.vcd",
    parameter VERBOSE = 1,
    parameter MEM_SIZE = 512*1024
)(
    input  wire        clk,
    input  wire        resetn,
    output wire        cpu_trap
);

    // Internal core signals
    wire        core_mem_valid;
    wire        core_mem_instr;    // Not used by unified memory, but core provides it
    wire [31:0] core_mem_addr;
    wire [31:0] core_mem_wdata;
    wire [3:0]  core_mem_wstrb;
    wire [31:0] core_mem_rdata;
    wire        core_mem_ready;
    wire        core_trap;

    // VCD dump control
    reg reset_done = 0;
    reg dump_started = 0;

    // Connect CPU trap output
    assign cpu_trap = core_trap;

    // Instantiate your core
    picorv32 cpu_core (
        .clk(clk),
        .resetn(resetn),
        .trap(core_trap),
        .mem_valid(core_mem_valid),
        .mem_instr(core_mem_instr),
        .mem_ready(core_mem_ready),
        .mem_addr(core_mem_addr),
        .mem_wdata(core_mem_wdata),
        .mem_wstrb(core_mem_wstrb),
        .mem_rdata(core_mem_rdata),
        .pcpi_valid(),
        .pcpi_insn(),
        .pcpi_rs1(),
        .pcpi_rs2(),
        .pcpi_wr(1'b0),
        .pcpi_rd(32'b0),
        .pcpi_wait(1'b0),
        .pcpi_ready(1'b0),
        .irq(32'b0),
        .eoi()
    );

    // Instantiate unified memory
    memory #(
        .MEM_SIZE(MEM_SIZE),
        .CODE_FILE(CODE_FILE),
        .INPUT_FILE(INPUT_FILE),
        .OUTPUT_FILE(OUTPUT_FILE),
        .DUMP_FILE("memory_dump.hex"),
        .VERBOSE(VERBOSE)
    ) ram (
        .clk(clk),
        .resetn(resetn),
        // Connect core's memory interface to unified memory
        .valid(core_mem_valid),
        .addr(core_mem_addr),
        .wdata(core_mem_wdata),
        .wstrb(core_mem_wstrb),
        .rdata(core_mem_rdata),
        .ready(core_mem_ready)
    );

    // VCD dump control logic
    always @(posedge clk) begin
        // Track when reset is complete
        if (resetn && !reset_done) begin
            reset_done <= 1;
            if (VERBOSE) $display("[CPU_IF] Reset completed, preparing VCD dump");
        end

        // Start VCD dumping one cycle after reset is complete
        if (reset_done && !dump_started) begin
            dump_started <= 1;
            $dumpfile(VCD_FILE);
            $dumpvars(0, cpu_interface); // Dump all signals in this module hierarchy
            if (VERBOSE) $display("[CPU_IF] VCD dump started: %s", DUMP_FILE);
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
            $display("=== CPU INTERFACE CONFIGURATION ===");
            $display("  CODE_FILE:   %s", CODE_FILE);
            $display("  INPUT_FILE:  %s", INPUT_FILE);
            $display("  OUTPUT_FILE: %s", OUTPUT_FILE);
            $display("  DUMP_FILE:   %s", DUMP_FILE);
            $display("  MEM_SIZE:    %0d KB", MEM_SIZE/1024);
            $display("  VERBOSE:     %0d", VERBOSE);
            $display("===================================");
        end
    end

endmodule
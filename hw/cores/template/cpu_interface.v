// Simple CPU Interface Template
// Each core implements this interface - handles CPU + Memory initialization
module cpu_interface #(
    parameter CODE_FILE = "hw/testbench/code.hex",
    parameter INPUT_FILE = "hw/testbench/input.hex", 
    parameter OUTPUT_FILE = "output/test_output.hex",
    parameter DUMP_FILE = "output/memory_dump.hex",
    parameter CPU_VCD_FILE = "output/waveform.vcd",
    parameter VERBOSE = 0
)(
    input  wire        clk,
    input  wire        resetn,
    output wire [31:0] cpu_pc,
    output wire        cpu_trap,
    output wire        stall
);

    // =============================================================================
    // CPU-specific VCD Dumping Control
    // =============================================================================
    reg vcd_started = 0;
    
    // Start VCD dumping when reset is asserted (resetn = 0) but before it's released
    always @(negedge resetn) begin
        if (!vcd_started) begin
            $display("[CPU_IF] Starting CPU VCD dump to %s", CPU_VCD_FILE);
            $dumpfile(CPU_VCD_FILE);
            $dumpvars(0, cpu_inst);  // Only dump the CPU instance
            vcd_started = 1;
        end
    end

    // =============================================================================
    // TODO: Initialize your CPU core here
    // =============================================================================
    // Example:
    your_cpu_core cpu_inst (
        .clk(clk),
        .resetn(resetn),
        .pc_out(cpu_pc),
        .trap_out(cpu_trap)
        // ... connect memory signals ...
    );

    // NOTE: Make sure your CPU instance is named 'cpu_inst' for VCD dumping
    // Or update the $dumpvars line above to match your instance name

    // =============================================================================
    // TODO: Initialize your memory system here  
    // =============================================================================
    // Example:
    // memory #(
    //     .CODE_FILE(CODE_FILE),
    //     .INPUT_FILE(INPUT_FILE),
    //     .OUTPUT_FILE(OUTPUT_FILE),
    //     .DUMP_FILE(DUMP_FILE),
    //     .VERBOSE(VERBOSE)
    // ) mem_inst (
    //     .clk(clk),
    //     .resetn(resetn),
    //     // ... connect to CPU ...
    // );

    // =============================================================================
    // TODO: Connect CPU and Memory
    // =============================================================================
    // Wire up your CPU's memory interface to your memory module
    // This is completely flexible - unified bus, split I/D, custom protocols, etc.

endmodule
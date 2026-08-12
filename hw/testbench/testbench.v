`timescale 1ns / 1ps
module testbench;

    // =============================================================================
    // Configuration Parameters
    // =============================================================================
    parameter MAX_CYCLES = 1000000000;
    parameter CLOCK_PERIOD = 10;       // 100 MHz
    parameter VERBOSE = 2;             // Debug verbosity: 0=off/minimal, 1=basic, 2=detailed

    // File parameters - passed to cpu_interface
    parameter CODE_FILE = "hw/testbench/code.hex";
    parameter INPUT_FILE = "hw/testbench/input.hex";
    parameter OUTPUT_FILE = "output/test_output.hex";
    parameter DUMP_FILE = "output/memory_dump.hex";
    parameter RESULT_FILE = "output/test_result.txt";
    parameter VCD_FILE = "output/waveform.vcd";

    // =============================================================================
    // Clock and Reset Generation
    // =============================================================================
    reg clk = 0;
    reg resetn = 0;
    
    always #(CLOCK_PERIOD/2) clk = ~clk;

    initial begin
        resetn = 1;
        #(CLOCK_PERIOD);
        resetn = 0;
        #(CLOCK_PERIOD);
        resetn = 1;
        $display("[TB] Reset released at time %0t", $time);
    end

    // =============================================================================
    // CPU Interface - Handles Everything Internally
    // =============================================================================
    wire [31:0] cpu_pc;
    wire        cpu_trap;
    wire        stall;

    cpu_interface #(
        .CODE_FILE(CODE_FILE),
        .INPUT_FILE(INPUT_FILE),
        .OUTPUT_FILE(OUTPUT_FILE),
        .DUMP_FILE(DUMP_FILE),
        .VCD_FILE(VCD_FILE),
        .VERBOSE(VERBOSE)
    ) cpu_inst (
        .clk(clk),
        .resetn(resetn),
        .cpu_trap(cpu_trap),
        .stall(stall)
    );

    // =============================================================================
    // Simulation Control
    // =============================================================================
    integer cycle_count = 0;
    integer result_file;

    always @(posedge clk) begin
        if (resetn) begin
            cycle_count <= cycle_count + 1;
            
            // Check for termination
            if (cpu_trap) begin
                finish_test("PASS - CPU trapped normally");
            end else if (stall) begin
                finish_test("Stall Detected - Ended sim early");
            end else if (cycle_count >= MAX_CYCLES) begin
                finish_test("TIMEOUT - Max cycles reached");
            end
        end
    end

    // =============================================================================
    // Finish Test
    // =============================================================================
    task finish_test;
        input [127:0] reason;
        begin
            $display("\n=== SIMULATION COMPLETE ===");
            $display("Result: %s", reason);
            $display("Cycles: %0d", cycle_count);
            $display("Time:   %0t", $time);
            
            // Write result file
            result_file = $fopen(RESULT_FILE, "w");
            if (result_file) begin
                $fdisplay(result_file, "%s", reason);
                $fdisplay(result_file, "Cycles: %0d", cycle_count);
                $fdisplay(result_file, "Time: %0t", $time);
                $fclose(result_file);
            end
            
            $display("=========================\n");
            $finish;
        end
    endtask

    // =============================================================================
    // Initial Setup
    // =============================================================================
    initial begin
        $display("\n=== Simple CPU Testbench ===");
        $display("Max Cycles: %0d", MAX_CYCLES);
        $display("Clock:      %0d ns", CLOCK_PERIOD);
        $display("Files:      %s -> %s", CODE_FILE, OUTPUT_FILE);
        $display("=============================\n");

        
        // Wait for reset release
        wait(resetn == 1);
        $display("[TB] Test started at time %0t", $time);
    end

endmodule
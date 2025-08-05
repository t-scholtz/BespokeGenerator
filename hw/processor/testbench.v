`timescale 1ns / 1ps

module testbench;
    // =============================================================================
    // Configuration Parameters - Modify these to support different CPUs
    // =============================================================================
    
    // CPU Type Selection
    parameter CPU_TYPE = "PICORV32"; // Options: "PICORV32", "DARKRISCV", "CUSTOM"
    
    // Simulation Parameters
    parameter MAX_CYCLES = 500;
    parameter CLOCK_PERIOD = 10; // 100MHz clock
    
    // Memory Parameters
    parameter MEM_SIZE = 128 * 1024; // 128KB
    
    // Debug Parameters
    parameter VERBOSE_DEBUG = 1;
    parameter DUMP_MEMORY = 1;
    
    // =============================================================================
    // Common Clock and Reset Infrastructure
    // =============================================================================
    
    reg clk = 0;
    always #(CLOCK_PERIOD/2) clk = ~clk;

    reg resetn = 0;
    wire reset = ~resetn;
    reg flag = 0;
    
    initial begin
        resetn = 0;
        #(CLOCK_PERIOD);
        flag = 1;
        #(CLOCK_PERIOD);
        resetn = 1;
    end

    // =============================================================================
    // File I/O and Logging Infrastructure
    // =============================================================================
    
    initial begin
        wait(flag == 1);
        $dumpfile("output/waveform.vcd");
        $dumpvars(0, testbench);
    end

    integer result_file;
    initial result_file = $fopen("output/test_result.txt", "w");

    // =============================================================================
    // CPU Interface Abstraction Layer
    // =============================================================================
    
    // Generic CPU Interface Signals
    wire        cpu_mem_valid;
    wire        cpu_mem_instr;
    wire [31:0] cpu_mem_addr;
    wire [31:0] cpu_mem_wdata;
    wire [3:0]  cpu_mem_wstrb;
    wire [31:0] cpu_mem_rdata;
    wire        cpu_mem_ready;
    wire [31:0] cpu_pc;
    wire        cpu_trap;
    
    // CPU-Specific Debug Signals
    wire [31:0] cpu_debug;
    
    // =============================================================================
    // CPU Instantiation with Conditional Generation
    // =============================================================================
    
    generate
        if (CPU_TYPE == "PICORV32") begin : gen_picorv32
            // PicoRV32 specific signals
            wire picorv32_trap;
            wire [31:0] picorv32_pc;
            
            picorv32 cpu_inst (
                .clk        (clk),
                .resetn     (resetn),
                .trap       (picorv32_trap),
                .mem_valid  (cpu_mem_valid),
                .mem_instr  (cpu_mem_instr),
                .mem_ready  (cpu_mem_ready),
                .mem_addr   (cpu_mem_addr),
                .mem_wdata  (cpu_mem_wdata),
                .mem_wstrb  (cpu_mem_wstrb),
                .mem_rdata  (cpu_mem_rdata),
                .pcpi_wr    (/* unused */),
                .pcpi_rd    (/* unused */),
                .pcpi_wait  (/* unused */),
                .pcpi_ready (/* unused */),
                .irq        (32'b0),
                .eoi        (/* unused */)
            );
            
            // Map PicoRV32 signals to generic interface
            assign cpu_trap = picorv32_trap;
            assign cpu_pc = cpu_mem_addr; // PicoRV32 doesn't expose PC directly
            assign cpu_debug = {31'b0, picorv32_trap};
            
        end else if (CPU_TYPE == "DARKRISCV") begin : gen_darkriscv
            // DarkRISCV specific signals
            wire        darkriscv_idreq, darkriscv_ddreq;
            wire        darkriscv_drd, darkriscv_dwr, darkriscv_drw;
            wire [2:0]  darkriscv_dlen;
            wire [3:0]  darkriscv_debug;
            wire [31:0] darkriscv_daddr;
            
            darkriscv cpu_inst (
                .CLK        (clk),
                .RES        (reset), // DarkRISCV uses active-high reset
                
                // Instruction Bus
                .IDATA      (cpu_mem_rdata),
                .IADDR      (cpu_mem_addr),
                .IDREQ      (darkriscv_idreq),
                .IDACK      (cpu_mem_ready),
                
                // Data Bus
                .DATAI      (cpu_mem_rdata),
                .DATAO      (cpu_mem_wdata),
                .DADDR      (darkriscv_daddr),
                .DLEN       (darkriscv_dlen),
                .DBE        (cpu_mem_wstrb),
                .DRW        (darkriscv_drw),
                .DRD        (darkriscv_drd),
                .DWR        (darkriscv_dwr),
                .DDREQ      (darkriscv_ddreq),
                .DDACK      (cpu_mem_ready),
                
                .BERR       (1'b0),
                .DEBUG      (darkriscv_debug)
            );
            
            // Map DarkRISCV signals to generic interface
            assign cpu_mem_valid = darkriscv_idreq | darkriscv_ddreq;
            assign cpu_mem_instr = darkriscv_idreq & ~darkriscv_ddreq;
            assign cpu_trap = 1'b0; // DarkRISCV doesn't have explicit trap
            assign cpu_pc = cpu_mem_addr; // Use instruction address as PC
            assign cpu_debug = {28'b0, darkriscv_debug};
            
        end else begin : gen_custom
            // Template for custom CPU integration
            // Replace this with your custom CPU instantiation
            
            // Example custom CPU interface
            custom_cpu cpu_inst (
                .clk        (clk),
                .reset      (reset), // Adjust reset polarity as needed
                .mem_valid  (cpu_mem_valid),
                .mem_ready  (cpu_mem_ready),
                .mem_addr   (cpu_mem_addr),
                .mem_wdata  (cpu_mem_wdata),
                .mem_wstrb  (cpu_mem_wstrb),
                .mem_rdata  (cpu_mem_rdata),
                .pc_out     (cpu_pc),
                .trap_out   (cpu_trap)
            );
            
            assign cpu_mem_instr = 1'b1; // Adjust based on your CPU's interface
            assign cpu_debug = 32'b0;
        end
    endgenerate

    // =============================================================================
    // Memory
    // =============================================================================
    
    memory mem_inst (
        .clk    (clk),
        .resetn (resetn),
        .valid  (cpu_mem_valid),
        .instr  (cpu_mem_instr),
        .addr   (cpu_mem_addr),
        .wdata  (cpu_mem_wdata),
        .wstrb  (cpu_mem_wstrb),
        .rdata  (cpu_mem_rdata),
        .ready  (cpu_mem_ready)
    );

    // =============================================================================
    // Simulation Control and Monitoring
    // =============================================================================
    
    integer cycle_count = 0;
    reg simulation_active = 0;
    
    always @(posedge clk) begin
        if (resetn) begin
            simulation_active <= 1;
            cycle_count <= cycle_count + 1;
            
            // Verbose debug output
            if (VERBOSE_DEBUG) begin
                debug_display();
            end
            
            // Check termination conditions
            check_termination();
        end
    end
    
    // =============================================================================
    // Debug and Monitoring Tasks
    // =============================================================================
    
    task debug_display;
        begin
            $display("=== Cycle: %0d | Time: %0t | CPU: %s ===", cycle_count, $time, CPU_TYPE);
            $display("  PC          = 0x%08x", cpu_pc);
            $display("  mem_valid   = %b", cpu_mem_valid);
            $display("  mem_instr   = %b", cpu_mem_instr);
            $display("  mem_ready   = %b", cpu_mem_ready);
            $display("  mem_addr    = 0x%08x", cpu_mem_addr);
            $display("  mem_wdata   = 0x%08x", cpu_mem_wdata);
            $display("  mem_wstrb   = %b", cpu_mem_wstrb);
            $display("  mem_rdata   = 0x%08x", cpu_mem_rdata);
            $display("  trap        = %b", cpu_trap);
            $display("  debug       = 0x%08x", cpu_debug);
            
            // CPU-specific debug information
            if (CPU_TYPE == "DARKRISCV") begin
                $display("  [DarkRISCV Specific]");
                $display("    idreq     = %b", gen_darkriscv.darkriscv_idreq);
                $display("    ddreq     = %b", gen_darkriscv.darkriscv_ddreq);
                $display("    drd       = %b", gen_darkriscv.darkriscv_drd);
                $display("    dwr       = %b", gen_darkriscv.darkriscv_dwr);
                $display("    dlen      = %b", gen_darkriscv.darkriscv_dlen);
            end
            
            // Memory transaction logging
            log_memory_transactions();
            
            $display("----------------------------------------");
        end
    endtask
    
    task log_memory_transactions;
        begin
            if (cpu_mem_valid && cpu_mem_ready) begin
                if (|cpu_mem_wstrb) begin
                    $display("  → WRITE: 0x%08x = 0x%08x (strb=%b)", 
                             cpu_mem_addr, cpu_mem_wdata, cpu_mem_wstrb);
                end else begin
                    $display("  → READ:  0x%08x → 0x%08x %s", 
                             cpu_mem_addr, cpu_mem_rdata, 
                             cpu_mem_instr ? "(INSTR)" : "(DATA)");
                end
            end
        end
    endtask
    
    task check_termination;
        begin
            if (cpu_trap) begin
                $display("\n*** TRAP TRIGGERED at cycle %0d ***", cycle_count);
                finish_simulation("TRAP");
            end else if (cycle_count >= MAX_CYCLES) begin
                $display("\n*** CYCLE LIMIT REACHED (%0d cycles) ***", MAX_CYCLES);
                finish_simulation("TIMEOUT");
            end
        end
    endtask
    
    task finish_simulation;
        input [127:0] reason; // Using sized string for better compatibility
        begin
            $display("Simulation finished: %s", reason);
            $fdisplay(result_file, "%s", reason);
            $fclose(result_file);
            
            if (DUMP_MEMORY) begin
                $display("Dumping memory...");
                mem_inst.dump_memory();
            end
            
            $display("Simulation completed at time %0t", $time);
            $finish;
        end
    endtask
    
    // =============================================================================
    // CPU Configuration Display
    // =============================================================================
    
    initial begin
        $display("=================================================");
        $display("Hardware-Agnostic CPU Testbench");
        $display("=================================================");
        $display("CPU Type:     %s", CPU_TYPE);
        $display("Max Cycles:   %0d", MAX_CYCLES);
        $display("Clock Period: %0d ns", CLOCK_PERIOD);
        $display("Memory Size:  %0d KB", MEM_SIZE/1024);
        $display("Verbose:      %s", VERBOSE_DEBUG ? "ON" : "OFF");
        $display("=================================================");
    end

endmodule

// =============================================================================
// Template for Custom CPU Integration
// =============================================================================

// Uncomment and modify this template for your custom CPU
/*
module custom_cpu (
    input         clk,
    input         reset,
    output        mem_valid,
    input         mem_ready,
    output [31:0] mem_addr,
    output [31:0] mem_wdata,
    output [3:0]  mem_wstrb,
    input  [31:0] mem_rdata,
    output [31:0] pc_out,
    output        trap_out
);
    // Your custom CPU implementation here
    // Make sure to map all signals correctly to the generic interface
endmodule
*/
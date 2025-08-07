`timescale 1ns / 1ps

module testbench;
    // =============================================================================
    // Configuration Parameters - Modify these to support different CPUs
    // =============================================================================
    
    // CPU Type Selection
    parameter CPU_TYPE = "DARKRISCV"; // Options: "PICORV32", "DARKRISCV", "CUSTOM"
    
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
    
    // Generic CPU Interface Signals (for monitoring/debugging)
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
    // Separate Bus Signals (for DarkRISCV and future CPUs)
    // =============================================================================
    
    wire        instr_valid, data_valid;
    wire [31:0] instr_addr, data_addr, data_wdata;
    wire [3:0]  data_wstrb;
    wire [31:0] instr_rdata, data_rdata;
    wire        instr_ready, data_ready;
    
    // Unified Bus Signals (for PicoRV32 and similar CPUs)
    wire [31:0] unified_rdata;
    wire        unified_ready;
    
    // =============================================================================
    // CPU Instantiation with Conditional Generation
    // =============================================================================
    
    generate
        if (CPU_TYPE == "PICORV32") begin : gen_picorv32
            wire picorv32_trap;
            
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
            assign cpu_pc = cpu_mem_addr;
            assign cpu_debug = {31'b0, picorv32_trap};
            
            // PicoRV32 connects to unified bus
            assign cpu_mem_rdata = unified_rdata;
            assign cpu_mem_ready = unified_ready;
            
            // Separate buses unused for PicoRV32
            assign instr_valid = 1'b0;
            assign instr_addr = 32'h0;
            assign data_valid = 1'b0;
            assign data_addr = 32'h0;
            assign data_wdata = 32'h0;
            assign data_wstrb = 4'b0000;
            
        end else if (CPU_TYPE == "DARKRISCV") begin : gen_darkriscv
            wire        darkriscv_idreq, darkriscv_ddreq;
            wire        darkriscv_drd, darkriscv_dwr;
            wire [2:0]  darkriscv_dlen;
            wire [3:0]  darkriscv_debug;
            wire [31:0] darkriscv_iaddr, darkriscv_daddr;
            wire [31:0] darkriscv_datao;
            wire [3:0]  darkriscv_dbe;
            
            darkriscv cpu_inst (
                .CLK        (clk),
                .RES        (reset),
                
                // Instruction Bus
                .IDATA      (instr_rdata),
                .IADDR      (darkriscv_iaddr),
                .IDREQ      (darkriscv_idreq),
                .IDACK      (instr_ready),
                
                // Data Bus
                .DATAI      (data_rdata),
                .DATAO      (darkriscv_datao),
                .DADDR      (darkriscv_daddr),
                .DLEN       (darkriscv_dlen),
                .DBE        (darkriscv_dbe),
                .DRW        (/* unused - we use DRD/DWR instead */),
                .DRD        (darkriscv_drd),
                .DWR        (darkriscv_dwr),
                .DDREQ      (darkriscv_ddreq),
                .DDACK      (data_ready),
                
                .BERR       (1'b0),
                .DEBUG      (darkriscv_debug),

                .EBRK       (darkriscv_trap)
            );
            
            // Connect to separate instruction and data buses
            assign instr_valid = darkriscv_idreq;
            assign instr_addr = darkriscv_iaddr;
            assign cpu_trap = darkriscv_trap;
            
            assign data_valid = darkriscv_ddreq;
            assign data_addr = darkriscv_daddr;
            assign data_wdata = darkriscv_datao;
            assign data_wstrb = (darkriscv_dwr) ? darkriscv_dbe : 4'b0000;
            
            // Map to generic interface for monitoring
            assign cpu_mem_valid = darkriscv_idreq | darkriscv_ddreq;
            assign cpu_mem_instr = darkriscv_idreq & ~darkriscv_ddreq;
            assign cpu_mem_addr = darkriscv_ddreq ? darkriscv_daddr : darkriscv_iaddr;
            assign cpu_mem_wdata = darkriscv_datao;
            assign cpu_mem_wstrb = (darkriscv_ddreq & darkriscv_dwr) ? darkriscv_dbe : 4'b0000;
            assign cpu_mem_rdata = darkriscv_ddreq ? data_rdata : instr_rdata;
            assign cpu_mem_ready = darkriscv_ddreq ? data_ready : instr_ready;
            
            assign cpu_pc = darkriscv_iaddr;
            assign cpu_debug = {28'b0, darkriscv_debug};
            
        end else begin : gen_custom
            // Custom CPU template - can use either unified or separate buses
            custom_cpu cpu_inst (
                .clk        (clk),
                .reset      (reset),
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
            
            // Custom CPU uses unified bus
            assign cpu_mem_rdata = unified_rdata;
            assign cpu_mem_ready = unified_ready;
            
            // Separate buses unused for custom CPU
            assign instr_valid = 1'b0;
            assign instr_addr = 32'h0;
            assign data_valid = 1'b0;
            assign data_addr = 32'h0;
            assign data_wdata = 32'h0;
            assign data_wstrb = 4'b0000;
        end
    endgenerate

    // =============================================================================
    // Memory Controller Instantiation
    // =============================================================================

    memory_controller mem_inst (
        .clk            (clk),
        .resetn         (resetn),
        
        // Unified Bus (used by PicoRV32, Custom)
        .unified_valid  (CPU_TYPE == "DARKRISCV" ? 1'b0 : cpu_mem_valid),
        .unified_instr  (CPU_TYPE == "DARKRISCV" ? 1'b0 : cpu_mem_instr),
        .unified_addr   (CPU_TYPE == "DARKRISCV" ? 32'h0 : cpu_mem_addr),
        .unified_wdata  (CPU_TYPE == "DARKRISCV" ? 32'h0 : cpu_mem_wdata),
        .unified_wstrb  (CPU_TYPE == "DARKRISCV" ? 4'b0000 : cpu_mem_wstrb),
        .unified_rdata  (unified_rdata),
        .unified_ready  (unified_ready),
        
        // Separate Buses (used by DarkRISCV)
        .instr_valid    (instr_valid),
        .instr_addr     (instr_addr),
        .instr_rdata    (instr_rdata),
        .instr_ready    (instr_ready),
        
        .data_valid     (data_valid),
        .data_addr      (data_addr),
        .data_wdata     (data_wdata),
        .data_wstrb     (data_wstrb),
        .data_rdata     (data_rdata),
        .data_ready     (data_ready)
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
                $display("    IADDR     = 0x%08x", gen_darkriscv.darkriscv_iaddr);
                $display("    DADDR     = 0x%08x", gen_darkriscv.darkriscv_daddr);
                $display("    idreq     = %b", gen_darkriscv.darkriscv_idreq);
                $display("    ddreq     = %b", gen_darkriscv.darkriscv_ddreq);
                $display("    drd       = %b", gen_darkriscv.darkriscv_drd);
                $display("    dwr       = %b", gen_darkriscv.darkriscv_dwr);
                $display("    dlen      = %b", gen_darkriscv.darkriscv_dlen);
                
                // Decode the instruction being fetched
                if (gen_darkriscv.darkriscv_idreq && instr_ready) begin
                    $display("    INSTR     = 0x%08x", instr_rdata);
                end
            end
            
            // Memory transaction logging
            log_memory_transactions();
            
            // Bus arbitration debug
            debug_bus_arbitration();
            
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
    
    task debug_bus_arbitration;
        begin
            if (CPU_TYPE == "DARKRISCV") begin
                $display("  [Bus Arbitration]");
                $display("    instr_valid = %b, instr_ready = %b", instr_valid, instr_ready);
                $display("    data_valid  = %b, data_ready  = %b", data_valid, data_ready);
                $display("    unified     = INACTIVE");
            end else begin
                $display("  [Bus Arbitration]");
                $display("    unified_valid = %b, unified_ready = %b", cpu_mem_valid, unified_ready);
                $display("    separate      = INACTIVE");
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
        $display("Hardware-Agnostic CPU Testbench with Memory Controller");
        $display("=================================================");
        $display("CPU Type:     %s", CPU_TYPE);
        $display("Max Cycles:   %0d", MAX_CYCLES);
        $display("Clock Period: %0d ns", CLOCK_PERIOD);
        $display("Memory Size:  %0d KB", MEM_SIZE/1024);
        $display("Verbose:      %s", VERBOSE_DEBUG ? "ON" : "OFF");
        $display("=================================================");
    end



endmodule
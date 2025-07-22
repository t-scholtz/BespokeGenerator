module testbench;
    // Clock and reset
    reg clk = 0;
    always #5 clk = ~clk;

    reg resetn = 0;
    reg flag = 0;
    initial begin
        resetn = 0;
        #5;
        flag = 1;
        #5;
        resetn = 1;  // Deassert reset after delay
    end

    // VCD waveform dump
    initial begin
        wait(flag == 1);
        $dumpfile("output/waveform.vcd");
        $dumpvars(0, uut);
    end

    // File to log test result
    integer result_file;
    initial result_file = $fopen("output/test_result.txt", "w");

    // Wires
    wire trap;
    wire        cpu_mem_valid;
    wire        cpu_mem_instr;
    wire [31:0] cpu_mem_addr;
    wire [31:0] cpu_mem_wdata;
    wire [3:0]  cpu_mem_wstrb;
    wire [31:0] mem_rdata;
    wire        mem_ready;
    wire [31:0] pc;

    // Instantiate CPU
    picorv32 uut (
        .clk        (clk),
        .resetn     (resetn),
        .trap       (trap),
        .reg_pc     (pc),
        .mem_valid  (cpu_mem_valid),
        .mem_instr  (cpu_mem_instr),
        .mem_ready  (mem_ready),
        .mem_addr   (cpu_mem_addr),
        .mem_wdata  (cpu_mem_wdata),
        .mem_wstrb  (cpu_mem_wstrb),
        .mem_rdata  (mem_rdata)
    );

    // Instantiate memory module
    memory mem_inst (
        .clk    (clk),
        .resetn (resetn),
        .valid  (cpu_mem_valid),
        .instr  (cpu_mem_instr),
        .addr   (cpu_mem_addr),
        .wdata  (cpu_mem_wdata),
        .wstrb  (cpu_mem_wstrb),
        .rdata  (mem_rdata),
        .ready  (mem_ready)
    );

    // Cycle counter
    integer cycle_count = 0;

    always @(posedge clk) begin
        if (resetn) begin
            cycle_count <= cycle_count + 1;

            // Debug output
            // $display("Cycle: %0d | Time: %0t", cycle_count, $time);
            // $display("  PC          = 0x%08x    |0x%b", pc, pc);
            // $display("  mem_valid   = %b", cpu_mem_valid);
            // $display("  mem_instr   = %b", cpu_mem_instr);
            // $display("  mem_ready   = %b", mem_ready);
            // $display("  mem_addr    = 0x%08x", cpu_mem_addr);
            // $display("  mem_wdata   = 0x%08x", cpu_mem_wdata);
            // $display("  mem_wstrb   = %b", cpu_mem_wstrb);
            // $display("  mem_rdata   = 0x%08x", mem_rdata);
            // $display("  trap        = %b", trap);
            // $display("----------------------------------------");

            // if (cpu_mem_valid ) begin
            //     if (cpu_mem_wstrb != 0) begin
            //         $display("  WRITE at %08x = %08x (wstrb = %b)", cpu_mem_addr, cpu_mem_wdata, cpu_mem_wstrb);
            //     end else begin
            //         $display("  READ  at %08x -> %08x", cpu_mem_addr, mem_rdata);
            //     end
            // end

            if (trap) begin
                $display("Trap triggered at cycle %0d, stopping simulation.", cycle_count);
                $fdisplay(result_file, "Finished");
                $fclose(result_file);
                mem_inst.dump_memory();
                $finish;
            end else if (cycle_count == 100000) begin
                $display("Cycle limit reached, stopping simulation.");
                $fdisplay(result_file, "Timeout");
                $fclose(result_file);
                mem_inst.dump_memory();
                $finish;
            end
        end
    end
endmodule

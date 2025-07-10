module testbench;
    // Clock and reset
    reg clk = 0;
    always #5 clk = ~clk;

    reg resetn = 0;
    initial begin
        // Start dumping VCD
        $dumpfile("output/waveform.vcd");       // Name of the VCD file
        $dumpvars(0, uut);         
        #10 resetn = 1;
    end

    //File to record if test was able to run to completion
    integer result_file;
    initial result_file = $fopen("output/test_result.txt", "w");

    // Trap signal
    wire trap;

    // Memory interface
    wire        cpu_mem_valid;
    wire        cpu_mem_instr;
    wire [31:0] cpu_mem_addr;
    wire [31:0] cpu_mem_wdata;
    wire [3:0]  cpu_mem_wstrb;
    wire [31:0] mem_rdata;
    wire        mem_ready;
    wire [31:0] pc;

      // Instantiate CPU
    // picorv32 
    //#(
    //     .ENABLE_TRACE(1),
    //     .PROGADDR_RESET(32'h00000000)
    // ) uut (
    picorv32 uut(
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
        .clk   (clk),
        .resetn(resetn),
        .valid (cpu_mem_valid),
        .instr (cpu_mem_instr),
        .addr  (cpu_mem_addr),
        .wdata (cpu_mem_wdata),
        .wstrb (cpu_mem_wstrb),
        .rdata (mem_rdata),
        .ready (mem_ready)
    );

    // Cycle counter
    integer cycle_count = 0;

    always @(posedge clk) begin
        $display("Time: %0t, PC = 0x%h", $time, pc);
        if (resetn) begin
            cycle_count <= cycle_count + 1;
            if (trap) begin
                $display("Trap triggered at cycle %0d, stopping simulation.", cycle_count);
                $fdisplay(result_file, "Finished");
                $fclose(result_file);
                mem_inst.dump_memory();
                $finish;
            end else if (cycle_count == 40000) begin
                $display("Cycle limit reached, stopping simulation.");
                $fdisplay(result_file, "Timeout");
                $fclose(result_file);
                mem_inst.dump_memory();
                $finish;
            end
        end
        // if (cpu_mem_wstrb) begin
        //     $display("WRITE at %08x = %08x wstrb = %b", cpu_mem_addr, cpu_mem_wdata, cpu_mem_wstrb);
        // end
        // if (!cpu_mem_wstrb) begin
        //     $display("READ  at %08x -> %08x", cpu_mem_addr, mem_rdata);
        // end
    end
endmodule

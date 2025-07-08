module testbench;
    // Clock and reset
    reg clk = 0;
    always #5 clk = ~clk;

    reg resetn = 0;
    initial begin
        #100 resetn = 1;
    end

    initial begin
        // Start dumping VCD
        $dumpfile("output/waveform.vcd");       // Name of the VCD file
        $dumpvars(0, uut);         

        #100 resetn = 1;
    end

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
        if (resetn) begin
            cycle_count <= cycle_count + 1;
            if (trap) begin
                $display("Trap triggered at cycle %0d, stopping simulation.", cycle_count);
                mem_inst.dump_memory();
                $finish;
            end else if (cycle_count == 40000) begin
                mem_inst.dump_memory();
                $display("Cycle limit reached, stopping simulation.");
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

module test_div;

    reg clk = 0;
    always #5 clk = ~clk;

    reg resetn;
    reg start;
    reg instr_div;
    reg instr_rem;
    reg [31:0] pcpi_rs1;
    reg [31:0] pcpi_rs2;

    reg [31:0] dividend;
    reg [62:0] divisor;
    reg [31:0] quotient;
    reg [31:0] quotient_msk;
    reg running;
    reg outsign;

    reg pcpi_ready;
    reg pcpi_wr;
    reg [31:0] pcpi_rd;

    // start pulse detection
    wire pcpi_wait, pcpi_wait_q;
    reg pcpi_wait_r, pcpi_wait_q_r;
    assign pcpi_wait = instr_div || instr_rem;
    assign pcpi_wait_q = pcpi_wait_r;

    wire start_trigger = pcpi_wait && !pcpi_wait_q;

    always @(posedge clk) begin
        pcpi_wait_r <= pcpi_wait;
        pcpi_wait_q_r <= pcpi_wait_q;
    end

    always @(posedge clk) begin
        pcpi_ready <= 0;
        pcpi_wr <= 0;
        pcpi_rd <= 'bx;

        if (!resetn) begin
            running <= 0;
        end else if (start_trigger) begin
            running <= 1;
            dividend <= (instr_div || instr_rem) && pcpi_rs1[31] ? -pcpi_rs1 : pcpi_rs1;
            divisor  <= ((instr_div || instr_rem) && pcpi_rs2[31] ? -pcpi_rs2 : pcpi_rs2) << 31;
            outsign  <= (instr_div && (pcpi_rs1[31] != pcpi_rs2[31]) && |pcpi_rs2) ||
                        (instr_rem && pcpi_rs1[31]);
            quotient <= 0;
            quotient_msk <= 1 << 31;
            $display("[%0t] START: dividend = %0d, divisor = %0d", $time, dividend, divisor >> 31);
        end else if (!quotient_msk && running) begin
            running <= 0;
            pcpi_ready <= 1;
            pcpi_wr <= 1;
            if (instr_div)
                pcpi_rd <= outsign ? -quotient : quotient;
            else
                pcpi_rd <= outsign ? -dividend : dividend;

            $display("[%0t] DONE: quotient = %0d, result = %0d", $time, quotient, pcpi_rd);
        end else if (running) begin
            $display("[%0t] STEP: dividend = %h, divisor = %h, quotient = %h, mask = %h",
                     $time, dividend, divisor, quotient, quotient_msk);

            if (divisor <= dividend) begin
                dividend <= dividend - divisor;
                quotient <= quotient | quotient_msk;
                $display("    -> Subtracted: new dividend = %h, new quotient = %h",
                         dividend - divisor, quotient | quotient_msk);
            end else begin
                $display("    -> Skipped subtraction");
            end
            divisor <= divisor >> 1;
            quotient_msk <= quotient_msk >> 1;
        end
    end

    // =============================
    // Test sequence
    // =============================
    initial begin
        $display("==== Test 1: 3 / 3 ====");
        resetn = 0; instr_div = 0; instr_rem = 0;
        pcpi_rs1 = 32'd3;
        pcpi_rs2 = 32'd3;
        #10 resetn = 1; instr_div = 1; start = 1;
        #10 start = 0;

        wait(running == 1);
        wait(running == 0);
        #10;

        $display("Result: %0d / %0d = %0d", pcpi_rs1, pcpi_rs2, pcpi_rd);

        $display("==== Test 2: X input ====");
        resetn = 0; instr_div = 0; instr_rem = 0;
        pcpi_rs1 = 32'bxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx;
        pcpi_rs2 = 32'd3;
        #10 resetn = 1; instr_div = 1; start = 1;
        #10 start = 0;

        wait(running == 1);
        wait(running == 0);
        #10;

        $display("Result with X input: %h / %d = %h", pcpi_rs1, pcpi_rs2, pcpi_rd);

        $finish;
    end

endmodule

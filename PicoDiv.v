module div_test;

    reg clk = 0;
    reg resetn = 0;
    reg start = 0;
    reg instr_div = 0, instr_rem = 0;
    reg [31:0] pcpi_rs1, pcpi_rs2;

    reg [31:0] dividend;
    reg [62:0] divisor;
    reg [31:0] quotient = 'bx;
    reg [31:0] quotient_msk;
    reg running;
    reg outsign;

    reg [31:0] pcpi_rd;

    always #5 clk = ~clk;

    initial begin
        $display("==== Test 1: Valid signed division ====");
        resetn = 0; start = 0; instr_div = 0; instr_rem = 0;
        pcpi_rs1 = 32'd123123;
        pcpi_rs2 =  32'd4;
        #10 resetn = 1; instr_div = 1; start = 1;
        #10 start = 0;

       wait(running == 1);
        wait(running == 0); // Wait until done
        $display("RS1 = %0d, RS2 = %0d => Result (DIV) = %0d", pcpi_rs1, pcpi_rs2, pcpi_rd);

        $display("==== Test 2: X in RS1 ====");
        resetn = 0; instr_div = 0; start = 0;
        pcpi_rs1 = 32'bxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx;
        pcpi_rs2 = 32'd3;
        #10 resetn = 1; instr_div = 1; start = 1;
        #10 start = 0;

        wait(running == 0);
        $display("RS1 = %h, RS2 = %0d => Result (DIV with X) = %h", pcpi_rs1, pcpi_rs2, pcpi_rd);

        $display("==== Test 3: X in RS2 ====");
        resetn = 0; instr_div = 0; start = 0;
        pcpi_rs1 =  32'sd3;
        pcpi_rs2 = 32'bxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx;
        #10 resetn = 1; instr_div = 1; start = 1;
        #10 start = 0;

        wait(running == 0);
        $display("RS1 = %h, RS2 = %0d => Result (DIV with X) = %h", pcpi_rs1, pcpi_rs2, pcpi_rd);


        $display("==== Test 4: X/X ====");
        resetn = 0; instr_div = 0; start = 0;
        pcpi_rs1 = 32'bxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx;
        pcpi_rs2 = 32'bxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx;
        #10 resetn = 1; instr_div = 1; start = 1;
        #10 start = 0;

        wait(running == 0);
        $display("RS1 = %h, RS2 = %0d => Result (DIV with X) = %h", pcpi_rs1, pcpi_rs2, pcpi_rd);

        $finish;
    end

    always @(posedge clk) begin
		pcpi_rd <= 'bx;
        if (!resetn) begin
            running <= 0;
        end else if (start) begin
            running <= 1;
            dividend <=  (instr_div || instr_rem) && pcpi_rs1[31] ? -pcpi_rs1 : pcpi_rs1;;
            divisor <= ((instr_div || instr_rem) && pcpi_rs2[31] ? -pcpi_rs2 : pcpi_rs2) << 31;
            outsign <= (instr_div && (pcpi_rs1[31] != pcpi_rs2[31]) && |pcpi_rs2) || (instr_rem && pcpi_rs1[31]);
            quotient <= 0;
            quotient_msk <= 1 << 31;
        end else if (running && quotient_msk == 0) begin
            running <= 0;
            if (instr_div )
                pcpi_rd <= outsign ? -quotient : quotient;
            else 
                pcpi_rd <= outsign ? -dividend : dividend;
        end else begin
            $display("[%0t] Running division step:", $time);
            $display("    Dividend      = %h", dividend);
            $display("    Divisor       = %h", divisor);
            $display("    Quotient      = %h", quotient);
            $display("    Quotient Mask = %h", quotient_msk);
            if (divisor <= dividend) begin
                dividend <= dividend - divisor;
                quotient <= quotient | quotient_msk;
            end
            divisor <= divisor >> 1;
            quotient_msk <= quotient_msk >> 1;
        end
    end

endmodule

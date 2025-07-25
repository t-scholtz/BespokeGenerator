// File: x_cmp_tb.v
`timescale 1ns / 1ps

module x_cmp_tb;

    reg clk = 0;
    reg [3:0] in1 = 0;
    reg [3:0] in2 = 0;
    wire flag;

    // Instantiate DUT (Design Under Test)
    x_cmp dut (
        .clk(clk),
        .in1(in1),
        .in2(in2),
        .flag(flag)
    );

    // Clock generation: 10ns period
    always #5 clk = ~clk;

    initial begin
        $display("Time | in1   | in2   | in1>=in2 | flag");
        $display("----------------------------------------");

        // Apply 'x' values to test unknown handling
        in1 = 4'bxxxx;
        in2 = 4'bxxxx;

        #50;

        in1 = 4'b0101;
        in2 = 4'b0011;

        #50;

        in1 = 4'bxxxx;
        in2 = 4'b0101;

        #50;

        in1 = 4'b1100;
        in2 = 4'bxxxx;

        #50;

        $finish;
    end

    always @(posedge clk) begin
        $display("%4t | %b | %b | %b     | %b", $time, in1, in2, (in1 >= in2), flag);
    end

endmodule

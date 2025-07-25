// File: x_cmp.v
module x_cmp (
    input clk,
    input [3:0] in1,
    input [3:0] in2,
    output reg flag
);

    initial begin
        flag = 0;
    end

    always @(posedge clk) begin
        // Only toggle if comparison is true (won't happen if x involved)
        if (in1 > in2) begin
            flag <= ~flag;
        end
    end

endmodule

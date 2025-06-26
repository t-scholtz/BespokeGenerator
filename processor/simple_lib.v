// Basic Gates
module NOT_ (input A, output Y); assign Y = ~A; endmodule
module AND_ (input A, B, output Y); assign Y = A & B; endmodule
module ANDNOT_ (input A, B, output Y); assign Y = A & ~B; endmodule
module OR_  (input A, B, output Y); assign Y = A | B; endmodule
module ORNOT_  (input A, B, output Y); assign Y = A | ~B; endmodule
module NAND_ (input A, B, output Y); assign Y = ~(A & B); endmodule
module NOR_  (input A, B, output Y); assign Y = ~(A | B); endmodule
module XOR_ (input A, B, output Y); assign Y = A ^ B; endmodule
module XNOR_ (input A, B, output Y); assign Y = ~(A ^ B); endmodule
module MUX_ (input A, B, S, output Y); assign Y = S ? B : A; endmodule

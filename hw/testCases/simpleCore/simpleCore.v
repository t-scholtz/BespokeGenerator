`timescale 1ns / 1ps

`define FETCH     2'b00
`define DECODE     2'b01
`define LOAD_WAIT 2'b10
`define EXECUTE   2'b11

// Enhanced processor with condition bit usage
// 8-bit instruction words: [3-bit opcode][1-bit condition][4-bit data]
// Instruction Set:
// 000: LOAD reg, addr    - Load from memory (condition: 0=top 4 bits, 1=bottom 4 bits)
// 001: STORE reg, addr   - Store to memory (condition: 0=top 4 bits, 1=bottom 4 bits)
// 010: ADD/SUB           - Arithmetic (condition: 0=ADD, 1=SUB)
// 011: AND/OR            - Logic (condition: 0=AND, 1=OR)
// 100: BRANCH reg, addr  - Conditional jump (condition: 0=compare A, 1=compare B)
// 101: JMP addr          - Unconditional jump
// 110: MOV result->reg   - Move result (condition: 0=to A, 1=to B)
// 111: EBRAK             - Signal that reach end of intruction list
module simple_cpu(
    input clk,
    input reset,
    output reg [3:0] mem_addr,
    output reg [4:0] mem_data_in,
    output reg mem_write_enable,
    output reg trap,
    input [7:0] mem_data_out
);
    // Internal registers (using 4-bit for cleaner nibble operations)
    reg [3:0] pc = 0;           // Program counter
    reg [3:0] reg_a = 0;        // Data register A (4-bit)
    reg [3:0] reg_b = 0;        // Data register B (4-bit)
    reg [3:0] reg_result = 0;   // Result register (4-bit)
    
    // Instruction decode - decode during fetch
    reg [7:0] instruction_reg;
    wire [2:0] opcode = instruction_reg[7:5];        // 3-bit opcode
    wire condition = instruction_reg[4];             // Condition bit
    wire [3:0] address = instruction_reg[3:0];       // 4-bit address/data
    
    // State machine
    reg [1:0] current_state = `FETCH;
    
    // Processor execution
    always @(posedge clk) begin
        if (reset) begin
            pc <= 0;
            reg_a <= 0;
            reg_b <= 0;
            reg_result <= 0;
            mem_write_enable <= 0;
            current_state <= `FETCH;
            mem_addr <= 0;
            instruction_reg <= 0;
            mem_data_in <= 0;
            trap <= 0;
        end else begin
            mem_write_enable <= 0;  // Default: no memory write
            
            case (current_state)
                `FETCH: begin
                    mem_addr <= pc;
                    current_state <= `DECODE;
                end

                `DECODE: begin
                    instruction_reg <= mem_data_out;
                    
                    if (mem_data_out[7:5] == 3'b000) begin  // LOAD instruction
                        mem_addr <= mem_data_out[3:0];  // Set data address for next cycle
                        current_state <= `LOAD_WAIT;
                    end else begin
                        current_state <= `EXECUTE;
                    end
                end
                
                `LOAD_WAIT: begin
                    current_state <= `EXECUTE;
                end
                
                `EXECUTE: begin
                    // Execute: Process the instruction
                    case (opcode)
                        3'b000: begin                              // LOAD reg, addr
                            if (condition == 0) begin
                                // Load from top 4 bits [7:4]
                                reg_a <= mem_data_out[7:4];
                            end else begin
                                // Load from bottom 4 bits [3:0]  
                                reg_b <= mem_data_out[3:0];
                            end
                            pc <= pc + 1;
                        end
                        3'b001: begin                              // STORE reg, addr
                            mem_addr <= address;
                            if (condition == 0) begin
                                // Store to top 4 bits
                                mem_data_in <= {reg_result, condition};
                            end else begin
                                // Store to bottom 4 bits
                                mem_data_in <= {reg_result, condition};
                            end
                            mem_write_enable <= 1;
                            pc <= pc + 1;
                        end
                        3'b010: begin                              // ADD/SUB
                            if (condition == 0)
                                reg_result <= reg_a + reg_b;       // ADD
                            else
                                reg_result <= reg_a - reg_b;       // SUB
                            pc <= pc + 1;
                        end
                        3'b011: begin                              // AND/OR
                            if (condition == 0)
                                reg_result <= reg_a & reg_b;       // AND
                            else
                                reg_result <= reg_a | reg_b;       // OR
                            pc <= pc + 1;
                        end
                        3'b100: begin                              // BRANCH reg, addr
                            if ((condition == 0 && reg_result == reg_a) || 
                                (condition == 1 && reg_result == reg_b)) begin
                                pc <= address;
                            end else begin
                                pc <= pc + 1;
                            end
                        end
                        3'b101: begin                              // JMP addr
                            pc <= address;
                        end
                        3'b110: begin                              // MOV result -> reg
                            if (condition == 0)
                                reg_a <= reg_result;
                            else
                                reg_b <= reg_result;
                            pc <= pc + 1;
                        end
                        3'b111: begin                              // EBREAK
                            trap <= 1;
                            pc <= pc + 1;
                        end
                    endcase
                    current_state <= `FETCH;
                end
            endcase
        end
    end
endmodule
import msvcrt
import sys

def inst_2_str(instruction: int, immediate: int, pos: int) -> str:
    if instruction & 0x1F:
        string = [
            "---", "INC", "POP", "NIP", "SWP", "ROT", "DUP", "OVR", "EQU", "NEQ", "GTH", "LTH", "JMP", "JCN", "JSR", "STH",
            "LDZ", "STZ", "LDR", "STR", "LDA", "STA", "DEI", "DEO", "ADD", "SUB", "MUL", "DIV", "AND", "ORA", "EOR", "SFT"
            ][instruction & 0x1F]
        if instruction & 0x20:
            string += '2'
        if instruction & 0x40:
            string += 'r'
        if instruction & 0x80:
            string += 'k'
    else:
        string = ["BRK", "JCI", "JMI", "JSI", "LIT", "LIT2", "LITr", "LIT2r"][instruction >> 5]
    return f"{pos:04x}: {string} {hex(immediate)}"

BANKS = 0x10

mem = bytearray([0] * (0x10000 * BANKS))

stack = bytearray([0] * 0x100)
sp = 0
return_stack = bytearray([0] * 0x100)
return_sp = 0
def push(val: int, short_mode: bool=False, return_mode: bool=False):
    global sp, return_sp
    if return_mode:
        if short_mode:
            return_stack[return_sp] = (val >> 8) & 0xFF
            return_stack[(return_sp + 1) & 0xFF] = val & 0xFF
            return_sp = (return_sp + 2) & 0xFF
        else:
            return_stack[return_sp] = val & 0xFF
            return_sp = (return_sp + 1) & 0xFF
    else:
        if short_mode:
            stack[sp] = (val >> 8) & 0xFF
            stack[(sp + 1) & 0xFF] = val & 0xFF
            sp = (sp + 2) & 0xFF
        else:
            stack[sp] = val & 0xFF
            sp = (sp + 1) & 0xFF

def popbytes(quantity: int, return_mode: bool=False, keep_mode: bool=False) -> bytearray:
    global sp, return_sp
    if return_mode:
        pop_sp = return_sp
        return_sp = (return_sp - quantity) & 0xFF
        result = return_stack[return_sp:return_sp+quantity]
        result.extend(return_stack[0:quantity-len(result)])
        if keep_mode:
            return_sp = pop_sp
        return result
    else:
        pop_sp = sp
        sp = (sp - quantity) & 0xFF
        result = stack[sp:sp+quantity]
        result.extend(stack[0:quantity-len(result)])
        if keep_mode:
            sp = pop_sp
        return result

with open(sys.argv[1], "rb") as file:
    rom = file.read()
    mem[0x100:0x100+len(rom)] = rom

def sign_byte(byte: int) -> int:
    return (byte ^ 0x80) - 0x80

def execUXN(pc: int, device_input_handler, device_output_handler):
    short_mode, return_mode, keep_mode = False, False, False
    def immediate2():
        nonlocal pc
        pc += 2
        return mem[pc-2] << 8 | mem[pc-1]
    def rel_jump(dist):
        nonlocal pc
        pc = (pc + dist) & 0xFFFF
    def pop_byte() -> int:
        global sp, return_sp
        if return_mode:
            a = return_stack[return_sp-1]
            if not keep_mode:
                return_sp -= 1
        else:
            a = stack[sp-1]
            if not keep_mode:
                sp -= 1
        return a
    def pop_short() -> int:
        global sp, return_sp
        if return_mode:
            a = return_stack[return_sp-2] << 8 | return_stack[return_sp-1]
            if not keep_mode:
                return_sp -= 2
        else:
            a = stack[sp-2] << 8 | stack[sp-1]
            if not keep_mode:
                sp -= 2
        return a
    def pop_a() -> int:
        global sp, return_sp
        if short_mode:
            return pop_short()
        else:
            return pop_byte()
    def pop_ab() -> tuple[int, int]:
        global sp, return_sp
        if return_mode:
            if short_mode:
                a = return_stack[return_sp-4&0xFF] << 8 | return_stack[return_sp-3&0xFF]
                b = return_stack[return_sp-2&0xFF] << 8 | return_stack[return_sp-1&0xFF]
                if not keep_mode:
                    return_sp -= 4
            else:
                a, b = return_stack[return_sp-2&0xFF], return_stack[return_sp-1&0xFF]
                if not keep_mode:
                    return_sp -= 2
        else:
            if short_mode:
                a = stack[sp-4&0xFF] << 8 | stack[sp-3&0xFF]
                b = stack[sp-2&0xFF] << 8 | stack[sp-1&0xFF]
                if not keep_mode:
                    sp -= 4
            else:
                a, b = stack[sp-2&0xFF], stack[sp-1&0xFF]
                if not keep_mode:
                    sp -= 2
        return a, b
    def pop_abc() -> tuple[int, int, int]:
        global sp, return_sp
        if return_mode:
            if short_mode:
                a = return_stack[return_sp-6&0xFF] << 8 | return_stack[return_sp-5&0xFF]
                b = return_stack[return_sp-4&0xFF] << 8 | return_stack[return_sp-3&0xFF]
                c = return_stack[return_sp-2&0xFF] << 8 | return_stack[return_sp-1&0xFF]
                if not keep_mode:
                    return_sp -= 6
            else:
                a, b, c = return_stack[return_sp-3&0xFF], return_stack[return_sp-2&0xFF], return_stack[return_sp-1&0xFF]
                if not keep_mode:
                    return_sp -= 3
        else:
            if short_mode:
                a = stack[sp-6&0xFF] << 8 | stack[sp-5&0xFF]
                b = stack[sp-4&0xFF] << 8 | stack[sp-3&0xFF]
                c = stack[sp-2&0xFF] << 8 | stack[sp-1&0xFF]
                if not keep_mode:
                    sp -= 6
            else:
                a, b, c = stack[sp-3&0xFF], stack[sp-2&0xFF], stack[sp-1&0xFF]
                if not keep_mode:
                    sp -= 3
        return a, b, c
    def push_more(*items):
        for item in items:
            push(item, short_mode, return_mode)
    def mem_val(addr: int) -> int:
        if short_mode:
            bh, bl = mem[addr:addr+2]
            return (bh << 8) | bl
        else:
            return mem[addr]
    def jmp(by):
        nonlocal pc
        if short_mode:
            pc = by
        else:
            pc += sign_byte(by)

    def mode_instructions():
        nonlocal short_mode
        match instruction & 0x1F:
            case 0x1: # INC
                push(pop_a() + 1, short_mode, return_mode)
            case 0x2: # POP
                pop_a()
            case 0x3: # NIP
                a, b = pop_ab()
                push(b, short_mode, return_mode)
            case 0x4: # SWP
                a, b = pop_ab()
                push_more(b, a)
            case 0x5: # ROT
                a, b, c = pop_abc()
                push_more(b, c, a)
            case 0x6: # DUP
                val = pop_a()
                push_more(val, val)
            case 0x7: # OVR
                a, b = pop_ab()
                push_more(a, b, a)
            case 0x8: # EQU
                a, b = pop_ab()
                push(1 if a==b else 0, False, return_mode)
            case 0x9: # NEQ
                a, b = pop_ab()
                push(1 if a!=b else 0, False, return_mode)
            case 0xA: # GTH
                a, b = pop_ab()
                push(1 if a>b else 0, False, return_mode)
            case 0xB: # LTH
                a, b = pop_ab()
                push(1 if a<b else 0, False, return_mode)
            case 0xC: # JMP
                jmp(pop_a())
            case 0xD: # JCN
                if short_mode:
                    cond, addrh, addrl = popbytes(3, return_mode, keep_mode)
                    addr = addrh << 8 | addrl
                else:
                    cond, addr = popbytes(3, return_mode, keep_mode)
                if cond:
                    jmp(addr)
            case 0xE: # JSR
                push(pc, True, not return_mode)
                jmp(pop_a())
            case 0x0F: # STH
                push(pop_a(), short_mode, not return_mode)
            case 0x10: # LDZ
                push(mem_val(pop_byte()), short_mode, return_mode)
            case 0x11: # STZ
                if short_mode:
                    valh, vall, addr = popbytes(3, return_mode, keep_mode)
                    mem[addr:addr+2] = valh, vall
                else:
                    val, addr = popbytes(2, return_mode, keep_mode)
                    mem[addr] = val
            case 0x12: # LDR
                push(mem_val(pc + sign_byte(pop_byte())), short_mode, return_mode)
            case 0x13: # STR
                if short_mode:
                    valh, vall, addr = popbytes(3, return_mode, keep_mode)
                    addr = pc + sign_byte(addr)
                    mem[addr: addr+2] = valh, vall
                else:
                    val, addr = popbytes(2, return_mode, keep_mode)
                    addr = pc + sign_byte(addr)
                    mem[addr] = val
            case 0x14: # LDA
                addr = pop_short()
                push(mem_val(addr), short_mode, return_mode)
            case 0x15: # STA
                if short_mode:
                    valh, vall, addrh, addrl = popbytes(4, return_mode, keep_mode)
                    addr = (addrh << 8) | addrl
                    mem[addr:addr+2] = valh, vall
                else:
                    val, addrh, addrl = popbytes(3, return_mode, keep_mode)
                    mem[(addrh << 8) | addrl] = val
            case 0x16: # DEI
                short_mode = False
                push(device_input_handler(pop_a()), short_mode, return_mode)
            case 0x17: # DEO
                if short_mode:
                    valh, vall, dev = popbytes(3, return_mode, keep_mode)
                    device_output_handler(dev, (valh << 8) | vall)
                else:
                    val, dev = popbytes(2, return_mode, keep_mode)
                    device_output_handler(dev, val)
            case 0x18: # ADD
                a, b = pop_ab()
                push(a+b, short_mode, return_mode)
            case 0x19: # SUB
                a, b = pop_ab()
                push(a-b, short_mode, return_mode)
            case 0x1A: # MUL
                a, b = pop_ab()
                push(a*b, short_mode, return_mode)
            case 0x1B: # DIV
                a, b = pop_ab()
                push(a//b, short_mode, return_mode)
            case 0x1C: # AND
                a, b = pop_ab()
                push(a&b, short_mode, return_mode)
            case 0x1D: # ORA
                a, b = pop_ab()
                push(a|b, short_mode, return_mode)
            case 0x1E: # EOR
                a, b = pop_ab()
                push(a^b, short_mode, return_mode)
            case 0x1F: # SFT
                if short_mode:
                    ah, al, shift = popbytes(3, return_mode, keep_mode)
                    push(((ah << 8) | al) >> (shift & 0x0F) << (shift >> 4), True, return_mode)
                else:
                    a, shift = popbytes(2, return_mode, keep_mode)
                    push(a >> (shift & 0x0F) << (shift >> 4), False, return_mode)
            case _:
                pass
                raise ValueError(f"Not implemented: {inst_2_str(instruction, 0, inst_addr)}")

    while True:
        instruction = mem[pc]
        inst_addr = pc
        pc += 1
        if instruction & 0x1F:
            short_mode = bool(instruction & 0x20)
            return_mode = bool(instruction & 0x40)
            keep_mode = bool(instruction & 0x80)
            mode_instructions()
        else:
            match instruction >> 5:
                case 0: # BRK
                    return
                case 1: # JCI
                    short_mode, return_mode, keep_mode = False, False, False
                    if pop_a():
                        rel_jump(immediate2())
                    else:
                        pc += 2
                case 2: # JMI
                    rel_jump(immediate2())
                case 3: # JSI
                    push(pc + 2, True, True)
                    rel_jump(immediate2())
                case 4: # LIT
                    push(mem[pc])
                    pc += 1
                case 5: # LIT2
                    push(immediate2(), True)
                case 6: # LITr
                    push(mem[pc], False, True)
                    pc += 1
                case 7: # LIT2r
                    push(immediate2(), True, True)

        # print(inst_2_str(instruction, 0, inst_addr))
        # print(f"{popbytes(16, False, True)}: {sp}")


console_vector = -1
console_char = 0
console_type = 1 if len(sys.argv) > 2 else 0

file_name = ""
file_len = 0
file_handle = None
file_success = 0

running = True

def input_handler(dev: int) -> int:
    match dev:
        case 0x12: # console/read
            return console_char
        case 0x17: # console/type
            return console_type
        case 0xA2: #file/success
            return file_success
        case 0xA3: #file/success (low)
            return file_success & 0xFF
        case _:
            raise ValueError(f"Unimplemented device input: {hex(dev)}")

def output_handler(dev: int, value: int):
    global console_vector, file_name, file_len, file_handle, file_success, sp, return_sp, running
    match dev:
        case 0x2: # system/expansion
            length = int.from_bytes(mem[value+1:value+3])
            bank = int.from_bytes(mem[value+3:value+5])
            addr = int.from_bytes(mem[value+5:value+7]) | (bank << 16)
            match mem[value]:
                case 0:
                    val = mem[value+7]
                    # print(f"save {hex(val)} to {hex(addr)} len {length}")
                    mem[addr:addr+length] = [val] * length
                case 1:
                    dst_bank = int.from_bytes(mem[value+7:value+9])
                    dst_addr = int.from_bytes(mem[value+9:value+11]) | (dst_bank << 16)
                    mem[dst_addr:dst_addr+length] = mem[addr:addr+length]
                case _:
                    raise ValueError(f"Unimplemented expansion operation: {hex(mem[value])}")
        case 0x4:
            sp = value & 0xFF
        case 0x5:
            return_sp = value & 0xFF
        case 0x6:
            print(f"metadata:\n{str(mem[value:mem.find(0, value + 1)], encoding="utf-8")}\n")
        case 0x8|0xA|0xC:
            pass
        case 0xE: # system/debug
            if value:
                print(f"{popbytes(16, False, True)}: {sp}")
        case 0xF: # system/state
            if value:
                running = False
                print(f"UXN exited with code: {value&0x7F}")
        case 0x10: # console/vector
            console_vector = value
        case 0x18: # console/write
            print(chr(value), end="", flush=True)
        case 0x19: # console/error
            print(chr(value), end="", flush=True)
        case 0xA8: # file/name
            file_name = str(mem[value:mem.find(0, value)], encoding="utf-8")
            # print(f"{file_name = }")
            open(file_name, "a").close()
            file_handle = open(file_name, "rb+")
            file_handle.seek(0)
        case 0xAA: # file/length
            file_len = value
            # print(f"{file_len = }")
        case 0xAC: # file/read
            data: bytes = file_handle.read(file_len)
            # print(f"read {data} from {file_name}")
            file_success = len(data)
            mem[value:value+file_success] = data
        case 0xAE: # file/write
            file_handle.write(mem[value:value+file_len])
        case _:
            raise ValueError(f"Device not implemented: {hex(dev)} ({hex(value)})")

execUXN(0x100, input_handler, output_handler)

if console_vector > -1:
    if len(sys.argv) > 2:
        before = False
        for arg in sys.argv[2:]:
            if before:
                console_type = 3
                console_char = 0x0A
                execUXN(console_vector, input_handler, output_handler)
            before = True
            console_type = 2
            for char in arg:
                console_char = ord(char)
                execUXN(console_vector, input_handler, output_handler)
        console_type = 4
        console_char = 0x0A
        execUXN(console_vector, input_handler, output_handler)
    console_type = 1
    while running:
        console_char = int.from_bytes(msvcrt.getch())
        # print(console_char)
        execUXN(console_vector, input_handler, output_handler)

print()
if file_handle is not None:
    file_handle.close()

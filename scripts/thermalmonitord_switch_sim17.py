#!/usr/bin/env python3
# thermalmonitord_switch_sim17.py — 17.7 thermalmonitord (build/17/thermalmonitord.17-stock)
# の createNewProduct スイッチツリーをエミュレートする。18 用
# scripts/thermalmonitord_switch_sim.py を 17 に適応させたもの。相違点:
#   - ツリー入口は 0x100013330 (ldr w8,[x0,#0x10] は 0x100013344)、DEFAULT は 0x100013f70。
#   - case ブロックは adrp+add ではなく `adr x8, #classref; nop; b 0x100013f5c`。
#   - `cmp w8, #imm, lsl #12` (0x100013a40) を扱う。
# 使い方: python3 scripts/thermalmonitord_switch_sim17.py [binary]
# 検証ログ: build/17/logs/thermalmonitord17-sim.log (2026-12-31)。
import struct, sys
import sys as _s2
b=open(_s2.argv[1] if len(_s2.argv)>1 else 'build/17/thermalmonitord.17-stock','rb').read()
BASE=0x100000000
START=0x100013348
END=0x100013f78
DEFAULT=0x100013f70
CASEJOIN=0x100013f5c
def get32(va): return struct.unpack_from('<I', b, va-BASE)[0]
def sx(v,bits): return v-(1<<bits) if v & (1<<(bits-1)) else v
def run(h, trace=False):
    regs={8: h & 0xffffffff}
    flags={'N':0,'Z':0,'C':0,'V':0}
    pc=START; steps=0
    while steps<20000:
        steps+=1
        w=get32(pc)
        if (w & 0x7c000000)==0x14000000:  # B
            imm=sx(w & 0x3ffffff, 26); pc=pc+imm*4; continue
        if (w & 0xff000010)==0x54000000:  # B.cond
            imm19=sx((w>>5)&0x7ffff, 19); cond=w&0xf
            taken=False
            if cond==0x0: taken=flags['Z']==1
            elif cond==0x1: taken=flags['Z']==0
            elif cond==0x2: taken=flags['C']==1
            elif cond==0x3: taken=flags['C']==0
            elif cond==0x4: taken=flags['N']==1
            elif cond==0x5: taken=flags['N']==0
            elif cond==0x6: taken=flags['V']==1
            elif cond==0x7: taken=flags['V']==0
            elif cond==0x8: taken=flags['C']==1 and flags['Z']==0
            elif cond==0x9: taken=flags['C']==0 or flags['Z']==1
            elif cond==0xa: taken=flags['N']==flags['V']
            elif cond==0xb: taken=flags['N']!=flags['V']
            elif cond==0xc: taken=flags['Z']==0 and flags['N']==flags['V']
            elif cond==0xd: taken=flags['Z']==1 or flags['N']!=flags['V']
            elif cond==0xe: taken=True
            else: raise Exception(f'cond 0xf at {pc:#x}')
            tgt=pc+imm19*4
            if trace: print(f'{pc:#x} b.cond{cond:x} -> {tgt:#x} taken={taken} (w8={regs[8]:#x})')
            if taken:
                if tgt==DEFAULT: return ('DEFAULT', pc, steps)
                pc=tgt
            else: pc+=4
            continue
        if (w & 0x9f000000)==0x90000000:  # ADRP
            nxt=get32(pc+4)
            addimm=None
            if (nxt & 0xff000000)==0x91000000: addimm=(nxt>>10)&0xfff
            return ('CASEBLOCK-ADRP', pc, addimm)
        if (w & 0x7f000000)==0x10000000:  # ADR
            imm=sx(((w>>5)&0x7ffff)<<2 | ((w>>29)&0x3), 21)
            return ('CASEBLOCK-ADR', pc, pc+imm)
        if (w & 0x7f800000)==0x52800000:  # MOVZ w
            rd=w&0x1f; imm16=(w>>5)&0xffff; shift=((w>>21)&0x3)*16
            regs[rd]=(imm16<<shift)&0xffffffff; pc+=4; continue
        if (w & 0x7f800000)==0x72800000:  # MOVK w
            rd=w&0x1f; imm16=(w>>5)&0xffff; shift=((w>>21)&0x3)*16
            regs[rd]=(regs.get(rd,0) & ~(0xffff<<shift)) | (imm16<<shift)
            regs[rd]&=0xffffffff; pc+=4; continue
        if (w & 0x7f000000)==0x6b000000:  # CMP reg
            rn=(w>>5)&0x1f; rm=(w>>16)&0x1f
            a=regs.get(rn,0); bb=regs.get(rm,0)
            res=(a-bb)&0xffffffff
            flags['Z']=1 if res==0 else 0; flags['N']=1 if res&0x80000000 else 0; flags['C']=1 if a>=bb else 0
            pc+=4; continue
        if (w & 0x7f000000)==0x6b000000: pass
        # CMP immediate: 0x71000000 mask 0x7f000000? cmp w8,#imm,lsl#12 -> 0x71000000 family
        if (w & 0x7f800000)==0x71000000:
            rn=(w>>5)&0x1f; imm=(w>>10)&0xfff; shift=12 if (w>>22)&1 else 0
            a=regs.get(rn,0); bb=(imm<<shift)&0xffffffff
            res=(a-bb)&0xffffffff
            flags['Z']=1 if res==0 else 0; flags['N']=1 if res&0x80000000 else 0; flags['C']=1 if a>=bb else 0
            pc+=4; continue
        if w==0xd503201f: pc+=4; continue  # nop
        raise Exception(f'unhandled insn {w:#010x} at {pc:#x}')
    raise Exception('too many steps')
models={'D101AP':0xca4090,'D111AP':0xca4fe0,'D10AP':0x35a84,'D11AP':0x35ac5,'J171AP':0xdc41a0,'J172AP':0xe0bff0,'J120AP':0xd77850,'N112AP':0xec58b0,'D20AP':0x36bc8,'D21AP':0x36c09}
for m,h in models.items():
    r=run(h)
    print(m, hex(h), (r[0], hex(r[1]), r[2]) if len(r)==3 and isinstance(r[1],int) and r[0]=='DEFAULT' else (r[0], hex(r[1]), hex(r[2])) if len(r)==3 else r)
print('N112 trace:')
print(run(0xec58b0, trace=True))

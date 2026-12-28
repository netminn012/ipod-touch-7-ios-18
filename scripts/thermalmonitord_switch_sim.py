import struct
import sys as _s
b=open(_s.argv[1] if len(_s.argv)>1 else 'build/15-files/thermalmonitord/thermalmonitord.18-n112-patched','rb').read()
BASE=0x100000000
START=0x100011960  # after ldr w8,[x0,#0x10] in createNewProduct
END=0x100012814
DEFAULT=0x10001280c
def get32(va): return struct.unpack_from('<I', b, va-BASE)[0]
def sign_extend(v, bits):
    return v-(1<<bits) if v & (1<<(bits-1)) else v
def run(h, trace=False):
    regs={8: h & 0xffffffff}
    flags={'N':0,'Z':0,'C':0,'V':0}
    pc=START
    steps=0
    while steps<10000:
        steps+=1
        w=get32(pc)
        # B (unconditional)
        if (w & 0x7c000000)==0x14000000:
            imm=sign_extend(w & 0x3ffffff, 26)
            pc=pc+imm*4
            if trace: print(f'{pc:#x} b')
            continue
        # B.cond
        if (w & 0xff000010)==0x54000000:
            imm19=sign_extend((w>>5)&0x7ffff, 19)
            cond=w&0xf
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
                if tgt==DEFAULT:
                    return ('DEFAULT', pc, steps)
                pc=tgt
            else:
                pc+=4
            continue
        # ADRP -> reached a case block
        if (w & 0x9f000000)==0x90000000:
            nxt=get32(pc+4)
            addimm=None
            if (nxt & 0xff000000)==0x91000000:
                addimm=(nxt>>10)&0xfff
            return ('CASEBLOCK', pc, addimm)
        # MOVZ w (0x52800000)
        if (w & 0x7f800000)==0x52800000:
            rd=w&0x1f; imm16=(w>>5)&0xffff; shift=((w>>21)&0x3)*16
            regs[rd]=(imm16<<shift)&0xffffffff
            pc+=4; continue
        # MOVK w (0x72800000)
        if (w & 0x7f800000)==0x72800000:
            rd=w&0x1f; imm16=(w>>5)&0xffff; shift=((w>>21)&0x3)*16
            regs[rd]=(regs.get(rd,0) & ~(0xffff<<shift)) | (imm16<<shift)
            regs[rd]&=0xffffffff
            pc+=4; continue
        # CMP (register) 32-bit: sf=0, op=0, S=1, 0101011... 0x6b000000 mask 0x7f000000? use 0x6b000000/0x7f000000
        if (w & 0x7f000000)==0x6b000000:
            rn=(w>>5)&0x1f; rm=(w>>16)&0x1f
            a=regs.get(rn,0); bb=regs.get(rm,0)
            res=(a-bb)&0xffffffff
            flags['Z']=1 if res==0 else 0
            flags['N']=1 if res & 0x80000000 else 0
            flags['C']=1 if a>=bb else 0
            # V: signed overflow of a-bb
            sa=1 if a & 0x80000000 else 0; sb=1 if bb & 0x80000000 else 0; sr=1 if res & 0x80000000 else 0
            flags['V']=1 if (sa!=sb and sr!=sa) else 0
            pc+=4; continue
        # CMP (immediate) 32-bit: 0x71000000 mask 0x7f000000, rd=31
        if (w & 0x7f000000)==0x71000000:
            rn=(w>>5)&0x1f; imm12=(w>>10)&0xfff; shift=12 if ((w>>22)&1) else 0
            a=regs.get(rn,0); bb=(imm12<<shift)&0xffffffff
            res=(a-bb)&0xffffffff
            flags['Z']=1 if res==0 else 0
            flags['N']=1 if res & 0x80000000 else 0
            flags['C']=1 if a>=bb else 0
            sa=1 if a & 0x80000000 else 0; sb=1 if bb & 0x80000000 else 0; sr=1 if res & 0x80000000 else 0
            flags['V']=1 if (sa!=sb and sr!=sa) else 0
            pc+=4; continue
        # SUBS w (immediate) used? 0x71000000 covers adds/subs with rd=31? SUBS imm is 0x71000000 too (op=1,S=1) - same encoding family; cmp is SUBS with Rd=31.
        # LDR w8,[x0,#0x10] at START already handled (we set regs[8]); skip it
        if pc==START:
            pc+=4; continue
        raise Exception(f'unhandled insn {w:#010x} at {pc:#x}')
    raise Exception('too many steps')
import sys
sys.path.insert(0,'scripts')
from thermalmonitord_hash import model_hash
for m in ('D101AP','D111AP','D10AP','D11AP','J171AP','J172AP','J120AP','N112AP','D20AP','D21AP'):
    h=model_hash(m)
    print(m, hex(h), run(h))
print('--- N112AP trace ---')
print(run(model_hash('N112AP'), trace=True))

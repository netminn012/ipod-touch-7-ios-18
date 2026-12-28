# Reconstructed hash from sub_10002e9cc (0x10002ee14-0x10002ee50):
#   h=0; toggle=1
#   for i,c in enumerate(model):
#       h = h + (int8)c   if i even   (toggle==1 first)
#       h = h * (int8)c   if i odd
#   (32-bit wraparound, w-registers)
M=0xffffffff
def model_hash(s):
    h=0; toggle=1
    for ch in s.encode():
        c=ch if ch<128 else ch-256  # sxtb
        if toggle==1: h=(h+c)&M
        else: h=(h*c)&M
        toggle^=1
    return h
if __name__ == '__main__':
    for m in ('D101AP','D111AP','D10AP','D11AP','J171AP','J172AP','J120AP','N112AP','D20AP','D21AP'):
        print(m, hex(model_hash(m)))

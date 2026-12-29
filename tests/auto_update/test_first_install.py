# One-time install from stock, using the knob once; the host swaps the offered file.
from sim import *
def host(d):
    if d.image(FB) and d.image(FB).name=='v1/bootloader': d.files={'AUTOUPDT.CFG':b'3.44-ig1','flashfloppy-3.44-ig1.upd':upd('v1')}; d.held=False; d.user=False
    elif d.image(MAIN) and d.image(MAIN).kind=='bl_update': d.held=False
d=Dev('stock',('stock','shugart'),{'flashfloppy-bootloader-3.44-ig1.upd':upd('v1','bl_update')},held=True,user=True,on_reset=host)
r=d.power_on(); print(r,d.image(FB).name,' '.join(d.log)); assert r==O and d.image(FB).name=='v1/bootloader'
d.files=OFFER; d.on_reset=None; r=d.power_on(); print(r); assert r==N

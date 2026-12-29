# Cut power at every flash operation of a hands-free update; then power on again.
from sim import *
import collections
from multiprocessing import Pool
def one(a):
    boot,cut=a
    d=Dev(boot,A,OFFER,cut_at=cut); r1=d.power_on()
    v=d.flash[MAIN-FB:MAIN-FB+4]!=b'\xff'*4
    if r1!='POWER CUT': return cut,r1,None
    # with the host present, and with nothing plugged in
    import copy; e=copy.copy(d); e.flash=bytearray(d.flash); e.files={}; e.fs_ready=None
    return cut,d.power_on(),e.power_on()
if __name__=='__main__':
    n=Dev('v1',A,OFFER); n.power_on(); print('flash operations in one update:',n.ops)
    with Pool(8) as p: rs=p.map(one,[('v1',i) for i in range(1,n.ops+2)],chunksize=4)
    print(collections.Counter((b,c) for a,b,c in rs))
    bad=[r for r in rs if r[1]!=N or r[2] not in (None,'WAITING FOR USB')]
    print('bad:',bad[:5]); sys.exit(bool(bad))

from sim import *
fails=0
def ck(name,got,want,d,extra=True):
    global fails; ok=got==want and extra; fails+=not ok
    print(('ok   ' if ok else 'FAIL ')+name,'->',got,'' if ok else f'(want {want})',' '.join(d.log)[:150])
d=Dev('v1',A,{}); ck('no marker: normal start',d.power_on(),O,d,d.writes==0)
d=Dev('v1',A,{'AUTOUPDT.CFG':b'3.44-ig1\n'}); ck('same version offered',d.power_on(),O,d,d.writes==0)
d=Dev('v1',A,{'flashfloppy-3.44-ig2.upd':upd('v2')}); ck('.upd only, no marker',d.power_on(),O,d,d.writes==0)
d=Dev('v1',A,OFFER); ck('hands-free update',d.power_on(),N,d); ck('  next power-on',d.power_on(),N,d)
BACK={'AUTOUPDT.CFG':b'3.44-ig1','flashfloppy-3.44-ig1.upd':upd('v1')}
d=Dev('v1',A,OFFER,later=[OFFER,BACK]); ck('second update without power-off',d.power_on(),O,d,d.log.count('PRG')==2)
d=Dev('stock',A,{'AUTOUPDT.CFG':b'3.44-ig1'},later=[OFFER,OFFER]); ck('OLD bootloader, version matched before: no loop',d.power_on(),O,d,d.writes==0 and d.log.count('reset')<=3)
d=Dev('v1',A,OFFER,usb_link=False); ck('usb-link = no: not updated',d.power_on(),O,d,d.writes==0)
d=Dev('v1',A,{'AUTOUPDT.CFG':b'9.99','flashfloppy-3.44-ig2.upd':upd('v2')}); ck('marker never matches: no loop',d.power_on(),N,d,d.log.count('PRG')==1)
bad=bytearray(upd('v2')); bad[40000]^=1
d=Dev('v1',A,{**OFFER,'flashfloppy-3.44-ig2.upd':bytes(bad)}); ck('damaged file: old firmware kept',d.power_on(),O,d,d.writes==0)
d=Dev('v1',A,{'AUTOUPDT.CFG':b'3.44-ig2'}); ck('marker but no file',d.power_on(),O,d,d.writes==0)
d=Dev('v1',A,{**OFFER,'flashfloppy-x.upd':b'x'*2000}); ck('two update files',d.power_on(),O,d,d.writes==0)
d=Dev('stock',A,OFFER); ck('OLD bootloader + new main: no loop',d.power_on(),O,d,d.writes==0)
d=Dev('v1',('stock','shugart'),OFFER); ck('new bootloader + stock main',d.power_on(),'RUNNING stock/shugart',d,d.writes==0)
d=Dev('v1',None,{'flashfloppy-3.44-ig2.upd':upd('v2')}); ck('no firmware, plain stick: waits as today',d.power_on(),'WAITING FOR BUTTONS',d,d.writes==0)
d=Dev('v1',None,{'flashfloppy-3.44-ig2.upd':upd('v2')},user=True); ck('  then buttons pressed',d.power_on(),N,d)
d=Dev('v1',A,{'flashfloppy-3.44-ig2.upd':upd('v2')},held=True,user=True); r=d.power_on(3); ck('knob held at power-on (3 passes)',r,'RESET LOOP',d,d.image(MAIN).name=='v2/shugart')
def gone(d):
    if d.log.count('reset')==2: d.fs_ready=None
d=Dev('v1',A,OFFER,on_reset=gone); ck('host vanishes after request: back to old firmware',d.power_on(),'WAITING FOR USB',d,d.writes==0 and d.t>600 and d.last=='v1/shugart')
d=Dev('v1',None,{}); d.fs_ready=None; ck('no firmware, no stick',d.power_on(),'WAITING FOR USB',d)
d=Dev('v1',A,OFFER,rd_err=60); ck('USB read error while writing',d.power_on(),'WAITING FOR BUTTONS',d); ck('  after power cycle',d.power_on(),N,d)
print('FAILS',fails); sys.exit(fails>0)

import sys,random,fnmatch,struct
from unicorn import *; from unicorn.arm_const import *
from elftools.elf.elffile import ELFFile
import os
S=os.environ['WORK']+'/'
FB,MAIN,END=0x08000000,0x08008000,0x0801f800
class Img:
    def __init__(s,d,t):
        p=S+f'{d}/out/stm32f105/prod/{t}/target'
        s.name=f'{d}/{t}'; s.kind=t; s.bin=open(p+'.bin','rb').read(); s.sym={}
        for y in ELFFile(open(p+'.elf','rb')).get_section_by_name('.symtab').iter_symbols():
            if y.name and y['st_shndx']!='SHN_UNDEF': s.sym.setdefault(y.name,y['st_value']&~1 if y['st_info']['type']=='STT_FUNC' else y['st_value'])
I={(d,t):Img(d,t) for d in('stock','v1','v2') for t in('bootloader','shugart','bl_update')}
NOP='stm32_init link_init get_reset_cause time_init console_init board_init console_crash_on_input display_init speaker_init floppy_init usbh_msc_init usbh_msc_buffer_set board_get_rotary set_rotary_exti timer_init timer_set banner floppy_ribbon_is_reversed fpec_init maybe_show_version check_buttons lcd_write lcd_sync lcd_clear lcd_backlight display_setting canary_init canary_check led_7seg_write_string led_7seg_display_setting floppy_cancel floppy_arena_teardown'.split()
class PowerCut(Exception): pass
class Dev:
    def __init__(s,boot,main,files,**k):
        s.flash=bytearray(b'\xff'*0x20000); s.put(FB,I[boot,'bootloader'].bin)
        if main: s.put(MAIN,I[main].bin)
        s.files=files; s.fs_ready=k.get('fs_ready',1.0); s.user=k.get('user',False); s.held=k.get('held',False)
        s.cut_at=k.get('cut_at'); s.rd_err=k.get('rd_err'); s.ops=0; s.log=[]; s.installs=0; s.on_reset=k.get('on_reset'); s.usb_link=k.get('usb_link',True); s.writes=0; s.later=k.get('later',[])
        s.ram=None
    def put(s,a,b): s.flash[a-FB:a-FB+len(b)]=b
    def image(s,a):
        for i in I.values():
            if (i.kind=='bootloader')==(a==FB) and s.flash[a-FB:a-FB+len(i.bin)]==i.bin: return i
    def power_on(s,maxboots=12):
        s.ram=bytearray(random.Random(1).randbytes(0x10000)); s.t=0.0
        for n in range(maxboots):
            im=s.image(FB)
            if not im: return 'BRICKED'
            r=s.run(im,FB)
            if r=='main':
                im=s.image(MAIN)
                if not im: return 'CORRUPT MAIN EXECUTED'
                r=s.run(im,MAIN)
            if r!='reset': return r
            s.t=0.0 if False else s.t
            if s.on_reset: s.on_reset(s)
        return 'RESET LOOP'
    def cstr(s,u,a):
        b=b''
        while (c:=bytes(u.mem_read(a,1)))!=b'\0': b+=c; a+=1
        return b.decode('latin1')
    def run(s,im,base):
        s.last=im.name
        u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS); u.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M3)
        u.mem_map(FB,0x20000); u.mem_write(FB,bytes(s.flash)); u.mem_map(0x20000000,0x10000); u.mem_write(0x20000000,bytes(s.ram))
        for a,l in((0x40000000,0x40000),(0x50000000,0x40000),(0xe0000000,0x100000)): u.mem_map(a,l)
        u.mem_write(0xe000ed00,struct.pack('<I',0x412fc231))
        res=[None]; y=im.sym; R=lambda n:u.reg_read(UC_ARM_REG_R0+n); s.pos={}
        def stop(r): res[0]=r; u.emu_stop()
        def ret(v=None):
            if v is not None: u.reg_write(UC_ARM_REG_R0,v&0xffffffff)
            u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR)|1)
        def power():
            s.ops+=1
            if s.cut_at is not None and s.ops==s.cut_at: s.cut_at=None; stop('POWER CUT'); return True
        def h(n):
            if n=='usbh_msc_init' and 'ff_cfg' in y and not s.usb_link: u.mem_write(y['ff_cfg']+78,b'\0') # offset of usb_link
            if n in NOP: return ret(0)
            if n=='system_reset': s.log.append('reset'); return stop('reset')
            if n=='floppy_main':
                if s.later: s.files=s.later.pop(0); return ret(0) # USB device connects again
                return stop('RUNNING '+im.name)
            if n=='wait_buttons':
                if s.user: return ret()
                return stop('WAITING FOR BUTTONS')
            if n=='board_get_buttons': return ret(4 if s.held else 0)
            if n=='delay_ms': s.t+=R(0)/1e3; return ret()
            if n=='time_now': s.t+=1e-5; return ret(int(s.t*9e6))
            if n=='usbh_msc_process': s.t+=.005; return ret()
            if n=='msg_display': s.log.append(s.cstr(u,R(0))); return ret()
            if n=='cancel_call':
                c=R(0); sp=struct.unpack('<I',u.mem_read(c,4))[0]; assert sp; u.mem_write(c,bytes(4)); s.log.append('cancel')
                u.reg_write(UC_ARM_REG_SP,sp); u.reg_write(UC_ARM_REG_R0,0xffffffff); return u.reg_write(UC_ARM_REG_PC,y['do_cancel']|1)
            if n=='f_mount': 
                s.t+=.001
                if s.t>600: return stop('WAITING FOR USB')
                return ret(0 if s.fs_ready is not None and s.t>=s.fs_ready else 1)
            if n=='f_open':
                if s.fs_ready is None: return ret(3)
                f=s.cstr(u,R(1)); m=[k for k in s.files if k.lower()==f.lower()]
                if not m: return ret(4)
                p=R(0); u.mem_write(p,bytes(544)); u.mem_write(p+12,struct.pack('<I',len(s.files[m[0]]))); s.pos[p]=[m[0],0]; return ret(0)
            if n in('f_close','f_closedir'): return ret(0)
            if n=='f_lseek': s.pos[R(0)][1]=R(1); return ret(0)
            if n=='f_read':
                f=s.pos[R(0)]; d=s.files[f[0]][f[1]:f[1]+R(2)]; s.reads=getattr(s,'reads',0)+1
                if s.rd_err and f[0].endswith('.upd') and s.reads>=s.rd_err: s.rd_err=None; u.mem_write(R(3),bytes(4)); return ret(1)
                u.mem_write(R(1),d); u.mem_write(R(3),struct.pack('<I',len(d))); f[1]+=len(d); return ret(0)
            if n in('f_findfirst','f_findnext'):
                dp,fno=R(0),R(1)
                if n=='f_findfirst': s.find=sorted(k for k in s.files if fnmatch.fnmatch(k.lower(),s.cstr(u,R(3)).lower()))
                nm=s.find.pop(0) if s.find else ''; u.mem_write(fno+30,nm.encode()+b'\0'); return ret(0)
            if n=='fpec_page_erase':
                if power(): return
                a=R(0)&~2047; s.put(a,b'\xff'*2048); u.mem_write(a,b'\xff'*2048); return ret()
            if n=='fpec_write':
                src,l,a=R(0),R(1),R(2); d=bytes(u.mem_read(src,l)); s.writes+=1
                assert all(x==0xff for x in s.flash[a-FB:a-FB+l]),'write to non-erased flash'
                if power(): d=d[:l//2]
                s.put(a,d); u.mem_write(a,d)
                return None if res[0] else ret()
        names=NOP+'system_reset floppy_main wait_buttons board_get_buttons delay_ms time_now usbh_msc_process msg_display f_mount f_open f_close f_closedir f_lseek f_read f_findfirst f_findnext fpec_page_erase fpec_write cancel_call'.split()
        for n in names:
            if n in y: u.hook_add(UC_HOOK_CODE,lambda uc,a,sz,n:h(n),n,y[n],y[n])
        if base==FB: u.hook_add(UC_HOOK_CODE,lambda uc,a,sz,x:stop('main'),None,MAIN,MAIN+0x18000)
        cancel=[False]
        def intr(uc,no,x): cancel[0]=True; u.emu_stop()
        u.hook_add(UC_HOOK_INTR,intr)
        def bad(uc,ac,a,sz,v,x): s.log.append(f'bad mem {a:x} pc {u.reg_read(UC_ARM_REG_PC):x}'); return False
        u.hook_add(UC_HOOK_MEM_INVALID,bad)
        sp,pc=struct.unpack('<II',s.flash[base-FB:base-FB+8]); u.reg_write(UC_ARM_REG_SP,sp)
        for _ in range(9):
            u.emu_start(pc|1,0,timeout=20_000_000)
            if res[0] or not cancel[0]: break
            cancel[0]=False; c=struct.unpack('<I',u.mem_read(y['exc_cancel'],4))[0]
            sp=struct.unpack('<I',u.mem_read(c,4))[0]; u.mem_write(c,bytes(4)); u.mem_write(y['exc_cancel'],bytes(4))
            u.reg_write(UC_ARM_REG_SP,sp); u.reg_write(UC_ARM_REG_R0,0xffffffff); pc=y['do_cancel']
        s.ram=bytearray(u.mem_read(0x20000000,0x10000))
        return res[0] or 'HUNG pc=%x'%u.reg_read(UC_ARM_REG_PC)
upd=lambda d,t='shugart':open(S+f'{d}-{t}.upd','rb').read()
OFFER={'AUTOUPDT.CFG':b'3.44-ig2\r\n','flashfloppy-3.44-ig2.upd':upd('v2')}
A=('v1','shugart'); N='RUNNING v2/shugart'; O='RUNNING v1/shugart'

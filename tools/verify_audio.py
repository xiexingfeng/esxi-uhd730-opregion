"""Read transient A6 ACPI evidence; no PCI/MMIO writes."""
from pathlib import Path
import ctypes as c,struct,sys

def decode(raw):
    if len(raw)!=96 or raw[:4]!=b'OPA6' or raw[10:24]!=b'OP10VMAUDIO003' or sum(raw)%256 or struct.unpack_from('<I',raw,4)[0]!=96:raise ValueError('Invalid OPA6 table')
    status,stage,reason,cb,ca,bb,db,fb,dc,ba,da,fa,fc,fa2,rb=struct.unpack_from('<15I',raw,36)
    print('status', {1:'SKIPPED',2:'CLOCK_VERIFIED_HANDOFF',3:'FAILED_RESTORED'}.get(status,'UNEXPECTED'), 'stage',stage,'reason',reason)
    print('PCI command',hex(cb),'->',hex(ca),'rollback',rb)
    print('BIOS request',hex(bb),'->',hex(ba),'driver',hex(db),'->',hex(da),'fuse',hex(fb),'->',hex(fa),'DC',hex(dc))
    print('AUD_FREQ_CNTRL',hex(fc),'->',hex(fa2))
    if status==2 and (stage!=8 or cb or ca or bb or db or fb!=0x88000000 or dc or ba&0x2a!=0x2a or da&0x15!=0x15 or fa&0x07000000!=0x07000000 or fc not in (0,0x8010) or fa2!=0x8010):raise ValueError('Invalid positive evidence')
    if status==3 and rb!=1:raise ValueError('Rollback not verified')
    if status not in (1,2,3):raise ValueError('Unexpected result')
    print('Pre-OS handoff evidence only; Windows audio object and physical output must be checked separately.')
if __name__=='__main__':
    if sys.argv[1:]==['--mock']:
        print('MOCK ONLY');raw=(Path.cwd()/'opa6.bin').read_bytes()
    else:
        get=c.windll.kernel32.GetSystemFirmwareTable
        args=(int.from_bytes(b'ACPI','big'),int.from_bytes(b'OPA6','little'));buf=c.create_string_buffer(96)
        if get(*args,buf,96)!=96:sys.exit('No OPA6 snapshot in this boot')
        raw=buf.raw
    decode(raw)

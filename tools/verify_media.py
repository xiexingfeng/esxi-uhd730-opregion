"""Independently read ZIP media, boot catalog and FAT boot file; no writes."""
from pathlib import Path
from io import BytesIO
from struct import unpack_from
from hashlib import sha256
from zlib import crc32
from zipfile import ZipFile
import pycdlib

def u16(b,o):return unpack_from('<H',b,o)[0]
def u32(b,o):return unpack_from('<I',b,o)[0]
def u64(b,o):return unpack_from('<Q',b,o)[0]
def fat_efi(v,large):
    bps=u16(v,11);spc=v[13];res=u16(v,14);fats=v[16];roots=u16(v,17)
    assert bps==512 and spc==1 and fats==2 and v[510:512]==b'\x55\xaa'
    fs=u32(v,36) if large else u16(v,22);f0=res*bps;f1=(res+fs)*bps
    fat=v[f0:f1];assert fat==v[f1:f1+len(fat)]
    root_off=(res+fs*fats)*bps;rootlen=(roots*32+bps-1)//bps*bps
    data_off=root_off+rootlen
    def chain(c):
        seen=set();buf=bytearray()
        while True:
            assert c>=2 and c not in seen and data_off+(c-1)*bps<=len(v)
            seen.add(c);a=data_off+(c-2)*bps;buf.extend(v[a:a+bps])
            if large:n=u32(fat,c*4)&0xfffffff;end=0xffffff8
            else:n=u16(fat,c*3//2);n=(n>>4) if c&1 else (n&0xfff);end=0xff8
            if n>=end:return bytes(buf)
            c=n
    def get(d,name,attr):
        for i in range(0,len(d)-31,32):
            e=d[i:i+32]
            if e[0]==0:break
            if e[:11]==name:
                assert e[11]&0x10==attr;c=u16(e,26)|(u16(e,20)<<16);return c,u32(e,28)
        raise AssertionError(name)
    d=chain(u32(v,44)) if large else v[root_off:root_off+rootlen]
    c,_=get(d,b'EFI        ',16);c,_=get(chain(c),b'BOOT       ',16);c,n=get(chain(c),b'BOOTX64 EFI',0);return chain(c)[:n]

def iso_efi(raw):
    iso=pycdlib.PyCdlib();iso.open_fp(BytesIO(raw));out=BytesIO();iso.get_file_from_iso_fp(out,iso_path='/EFI.IMG;1');iso.close()
    img=out.getvalue();cat=u32(raw,17*2048+71)*2048
    assert raw[cat+1]==0xef and raw[cat+32]==0x88
    off=u32(raw,cat+40)*2048;assert raw[off:off+len(img)]==img
    return fat_efi(img,False)

def disk_efi(flat,desc):
    assert b'RW 131072 VMFS "OP10V-flat.vmdk"' in desc and b'createType="vmfs"' in desc
    assert len(flat)==131072*512 and flat[510:512]==b'\x55\xaa' and flat[450]==0xee
    def gpt(lba):
        h=bytearray(flat[lba*512:lba*512+92]);assert h[:8]==b'EFI PART' and u64(h,24)==lba
        saved=u32(h,16);h[16:20]=bytes(4);assert crc32(h)==saved
        table=u64(h,72)*512;n=u32(h,80)*u32(h,84);a=flat[table:table+n];assert crc32(a)==u32(h,88)
        return a
    a=gpt(1);assert a==gpt(131071)
    assert a[:16]==bytes.fromhex('28732ac11ff8d211ba4b00a0c93ec93b')
    first,last=u64(a,32),u64(a,40);assert 34<=first<=last<131039
    return fat_efi(flat[first*512:(last+1)*512],True)

if __name__=='__main__':
    base=Path.cwd();efi=(base/'BOOTX64.EFI').read_bytes()
    for kind in ('ISO','VMDK'):
        with ZipFile(base/f'OpRegion10-P2V-{kind}.zip') as z:
            assert z.testzip() is None and {'README.md','LICENSE','docs/AUDIO.md','docs/EN.md','docs/BUILD.md','docs/RECOVERY.md','docs/DESIGN.md','CHANGELOG.md'}.issubset(z.namelist())
            got=iso_efi(z.read('OpRegion10-P2V.iso')) if kind=='ISO' else disk_efi(z.read('OP10V-flat.vmdk'),z.read('OP10V.vmdk'))
            assert got==efi,kind
            print('PASS',kind,'ZIP and boot file byte-identical',sha256(got).hexdigest())

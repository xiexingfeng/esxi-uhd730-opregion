typedef unsigned long long U;
typedef unsigned int D;
typedef unsigned short W;
typedef unsigned char B;
typedef void *P;
typedef struct {
  D a;
  W b, c;
  B d[8];
} Guid;
static Guid pci = {0x4cf5b200,
                   0x68b8,
                   0x4ca5,
                   {0x9e, 0xec, 0xb2, 0x3e, 0x3f, 0x50, 0x02, 0x9a}};
typedef struct {
  D type, pad;
  U start, virt, pages, attrs;
} Desc;
typedef struct {
  P before[2]; U (*mem)(P,D,B,U,U,P); U (*mw)(P,D,B,U,U,P); P moreMem[2];
  U (*read)(P, D, D, U, P);
  U (*write)(P,D,D,U,P); P more[6];
  U (*loc)(P, U *, U *, U *, U *);
} IO;
typedef struct {
  P reset;
  U (*print)(P, const W *);
} Out;
typedef struct {
  P reset;
  U (*read)(P, P);
  P event;
} In;
typedef struct {
  U header[3];
  P first[2];
  U (*alloc)(D, D, U, U *);
  U (*drop)(U, U);
  U (*map)(U *, P, U *, U *, D *);
  P pool;
  U (*release)(P);
  P create, timer;
  U (*wait)(U, P *, U *);
  P events[6];
  U (*handle)(P, Guid *, P *);
  P pre[5];
  U (*load)(B, P, P, P, U, P *);
  U (*start)(P, U *, W **);
  P rest[4]; U (*stall)(U); P rest2[7];
  U (*find)(D, Guid *, P, U *, P **);
  U (*locate)(Guid *, P, P *);
} BS;
typedef struct {
  P first[6];
  In *in;
  P handle;
  Out *out;
  P rest[3];
  BS *bs;
} ST;
#define OFF(t, m, n) _Static_assert(__builtin_offsetof(t, m) == n, #m)
OFF(ST, bs, 96);
OFF(BS, find, 312);
OFF(BS, handle, 152);
OFF(IO, read, 48);
OFF(IO, loc, 112);
static Out *con;
static U buf[32768];
static void put(const W *s) { con->print(con, s); }
static void hex(U x, int n) {
  W s[18];
  s[n] = 0;
  while (n) {
    D v = x & 15;
    s[--n] = v < 10 ? '0' + v : 'A' + v - 10;
    x >>= 4;
  }
  put(s);
}
static const B sample[8192] = {
#include "profile.inc"
};

OFF(BS, load, 200);
OFF(BS, start, 208);
static int ready;
static Guid fs = {
    0x964e5b22, 0x6459, 0x11d2, {0x8e, 0x39, 0, 0xa0, 0xc9, 0x69, 0x72, 0x3b}};
static Guid dp = {
    0x09576e91, 0x6d3f, 0x11d2, {0x8e, 0x39, 0, 0xa0, 0xc9, 0x69, 0x72, 0x3b}};
static B path[4096];
static W file[] = L"\\EFI\\Microsoft\\Boot\\bootmgfw.efi";
// Require complete NVS coverage before reading the allocated region.
static int verify(BS *bs) {
  U n = sizeof(buf), key, stride = 0;
  D ver;
  if (bs->map(&n, buf, &key, &stride, &ver) || stride < 40 || n > sizeof(buf) ||
      n % stride)
    return 0;
  for (U page = 0x654d5000; page <= 0x654d7000; page += 4096) {
    int ok = 0;
    for (U off = 0; off < n; off += stride) {
      Desc *m = (Desc *)((B *)buf + off);
      if (m->type == 10 && page >= m->start &&
          (page - m->start) / 4096 < m->pages)
        ok = 1;
    }
    if (!ok)
      return 0;
  }
  volatile B *ptr = (volatile B *)0x654d5018;
  for (U j = 0; j < 8192; j++)
    if (ptr[j] != sample[j])
      return 0;
  return 1;
}

OFF(BS, locate, 320);
static Guid acpi = {0xffe06bdd,
                    0x6107,
                    0x46a6,
                    {0x7b, 0xb2, 0x5a, 0x9c, 0x7e, 0xc5, 0x27, 0x5c}};
typedef struct {
  U (*install)(P, P, U, U *);
} Table;
OFF(IO,mem,16); OFF(IO,mw,24); OFF(IO,write,56); OFF(BS,stall,248);
#include "audio_init.inc"
static B report[8232] = {'O', 'P', '1', '0', 40,  32,  0,    0,    1,    0,
                         'O', 'P', '1', '0', 'V', 'M', 'O',  'P',  'R',  'E',
                         'G', 'I', 'O', 'N', 1,   0,   0,    0,    'P',  '2',
                         'V', 'M', 1,   0,   0,   0,   0x18, 0x50, 0x4d, 0x65};
// Export a diagnostic snapshot, never a live pointer, to Windows.
static int publish(BS *bs) {
  Table *t = 0;
  U key = 0;
  if (bs->locate(&acpi, 0, (P *)&t) || !t)
    return 0;
  volatile B *mem = (volatile B *)0x654d5018;
  for (U j = 0; j < 8192; j++) {
    B x = mem[j];
    if (x != sample[j])
      return 0;
    report[40 + j] = x;
  }
  report[9] = 0;
  B sum = 0;
  for (U j = 0; j < sizeof(report); j++)
    sum += report[j];
  report[9] = (B)(0 - sum);
  return !t->install(t, report, sizeof(report), &key);
}
// Find the first partition with a loadable Windows Boot Manager.
static void boot(BS *bs, P image) {
  P *h = 0;
  U count = 0;
  if (bs->find(2, &fs, 0, &count, &h)) {
    put(L"No EFI filesystems\r\n");
    return;
  }
  for (U i = 0; i < count; i++) {
    B *src = 0;
    if (bs->handle(h[i], &dp, (P *)&src) || !src)
      continue;
    U j = 0;
    int disk = 0;
    while (j < 3900 && src[j] != 127) {
      U len = src[j + 2] + 256 * src[j + 3];
      if (len < 4 || j + len > 3900) {
        j = 4000;
        break;
      }
      if (src[j] == 4 && src[j + 1] == 1)
        disk = 1;
      j += len;
    }
    if (!disk || j >= 3900 || src[j + 1] != 255)
      continue;
    for (U k = 0; k < j; k++)
      path[k] = src[k];
    path[j++] = 4;
    path[j++] = 4;
    path[j++] = 4 + sizeof(file);
    path[j++] = 0;
    for (U k = 0; k < sizeof(file); k++)
      path[j++] = ((B *)file)[k];
    path[j++] = 127;
    path[j++] = 255;
    path[j++] = 4;
    path[j] = 0;
    P child = 0;
    U r = bs->load(0, image, path, 0, 0, &child);
    if (r) {
      put(L"Boot manager load: ");
      hex(r, 16);
      put(L"\r\n");
      continue;
    }
    bs->release(h);
    if (!verify(bs)) {
      put(L"NVS recheck failed\r\n");
      return;
    }
    if (!publish(bs) || !verify(bs)) {
      put(L"P2V REPORT FAILED - do not install\r\n");
      return;
    }
    put(L"P2V OP10 SNAPSHOT OK / 8192 VERIFIED - starting Windows\r\n");
    if(!clock_seed(bs)){put(L"A6 rollback failed - power off VM now\r\n");return;}
    r = bs->start(child, 0, 0);
    seed_returned();
    put(L"Windows returned ");
    hex(r, 16);
    put(L"\r\n");
    return;
  }
  bs->release(h);
  put(L"No loadable Windows Boot Manager\r\n");
}
static void inspect(BS *bs, D a, IO *io, D sub, D rev) {
  if (!a || a == 0xffffffffU || (U)a + 8192 > 0x100000000ULL) {
    put(L"INVALID ASLS / not usable\r\n");
    return;
  }
  U n = sizeof(buf), key, stride = 0;
  D ver;
  U status = bs->map(&n, buf, &key, &stride, &ver);
  if (status || stride < sizeof(Desc) || n > sizeof(buf) || n % stride) {
    put(L"MAP ERROR ");
    hex(status, 16);
    put(L"\r\n");
    return;
  }
  int free = 1;
  for (U page = a & 0xfffff000U; page < (U)a + 8192; page += 4096) {
    Desc *hit = 0;
    for (U off = 0; off < n; off += stride) {
      Desc *m = (Desc *)((B *)buf + off);
      if (page >= m->start && (page - m->start) / 4096 < m->pages) {
        hit = m;
        break;
      }
    }
    put(L"Page ");
    hex(page, 8);
    if (!hit) {
      put(L" absent\r\n");
      free = 0;
      continue;
    }
    put(L" type=");
    hex(hit->type, 2);
    put(L" base=");
    hex(hit->start, 8);
    put(L" pages=");
    hex(hit->pages, 8);
    put(L"\r\n");
    if (hit->type != 7)
      free = 0;
  }
  put(free ? L"Map: ALL CONVENTIONAL (snapshot only)\r\n"
           : L"Map: NOT ALL FREE - DO NOT OVERWRITE\r\n");

  if (!free || a != 0x654d5018 || sub != 0x46921849 || (rev & 255) != 12) {
    put(L"P2 STOP: map or identity mismatch\r\n");
    return;
  }
  U base = 0x654d5000;
  status = bs->alloc(2, 10, 3, &base); // AllocateAddress, EfiACPIMemoryNVS
  if (status) {
    put(L"P2 allocate failed ");
    hex(status, 16);
    put(L"\r\n");
    return;
  }
  D now = 0;
  int good = 0;
  if (base == 0x654d5000 && !io->read(io, 2, 252, 1, &now) && now == a) {
    volatile B *mem = (volatile B *)base;
    for (U j = 0; j < 12288; j++)
      mem[j] = 0;
    for (U j = 0; j < 8192; j++)
      mem[j + 24] = sample[j];
    good = 1;
    for (U j = 0; j < 8192; j++)
      if (mem[j + 24] != sample[j])
        good = 0;
    if (good && verify(bs)) {
      ready = 1;
      put(L"P2 PASS: 3 NVS pages + 8192 bytes retained\r\n");
      return;
    }
    for (U j = 0; j < 12288; j++)
      mem[j] = 0;
  }
  if (bs->drop(base, 3))
    put(L"P2 RELEASE FAILED - power off test VM\r\n");
  else
    put(L"P2 FAIL: address or readback\r\n");
}
U efi_main(P image, ST *st) {
  (void)image;
  con = st->out;
  BS *bs = st->bs;
  put(L"\r\nP2V Audio A6 / NVS + Windows Boot Manager / hex\r\n");
  P *list = 0;
  U n = 0;
  int found = 0;
  U r = bs->find(2, &pci, 0, &n, &list);
  if (r) {
    put(L"PCI protocol unavailable ");
    hex(r, 16);
    put(L"\r\n");
  } else {
    for (U i = 0; i < n; i++) {
      IO *io = 0;
      D id, sub = 0, rev = 0, a;
      if (bs->handle(list[i], &pci, (P *)&io) || !io ||
          io->read(io, 2, 0, 1, &id))
        continue;
      if (id==0x7ad08086 && !io->read(io,2,44,1,&sub) && !io->read(io,2,8,1,&rev))retain(io,id,sub,rev);
      if(id!=0x46928086)continue;
      found++;
      U s, b, d, f;
      put(L"8086:4692 ");
      if (!io->loc(io, &s, &b, &d, &f)) {
        hex(s, 4);
        put(L":");
        hex(b, 2);
        put(L":");
        hex(d, 2);
        put(L".");
        hex(f, 1);
      }
      if (!io->read(io, 2, 0x2c, 1, &sub)) {
        put(L" SUB=");
        hex(sub, 8);
      }
      if (!io->read(io, 2, 8, 1, &rev)) {
        put(L" REV=");
        hex(rev, 2);
      }
      put(L"\r\n");
      r = io->read(io, 2, 0xfc, 1, &a);
      if (r) {
        put(L"ASLS read error ");
        hex(r, 16);
        put(L"\r\n");
        continue;
      }
      put(L"ASLS[FC]=");
      hex(a, 8);
      put(L" size=2000\r\n");
      if(a==0x654d5018)retain(io,id,sub,rev);
      inspect(bs, a, io, sub, rev);
    }
    if (list)
      bs->release(list);
    if (!found)
      put(L"NO UHD730 exposed through EFI PCI IO\r\n");
  }
  if (ready && found == 1)
    boot(bs, image);
  put(L"Photograph this screen. Enter returns to firmware.\r\n");
  if (st->in) {
    U index;
    W k[2];
    while (!bs->wait(1, &st->in->event, &index)) {
      if (!st->in->read(st->in, k) && k[1] == 13)
        break;
    }
  }
  return 0;
}

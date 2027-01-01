/* A6: one-boot, guarded BIOS requests for PW1/2/3, then seed audio clock.
 * Independent from A5. Only exact known devices, no HDA MMIO, no bus mastering.
 * Do not touch live Windows hardware or modify the baseline OpRegion. */
static IO *gdev,*adev;static int gc,ac;
static void retain(IO*io,D id,D sub,D rev){if(id==0x46928086&&sub==0x46921849&&(rev&255)==12){gdev=io;gc++;}if(id==0x7ad08086&&sub==0x18971849&&(rev&255)==17){adev=io;ac++;}}
typedef struct{B hdr[36];D status,stage,reason,cmd_before,cmd_after,bios_before,driver_before,fuse_before,dc_before,bios_after,driver_after,fuse_after,clock_before,clock_after,rollback;} Snap;
static Snap s={{'O','P','A','6',96,0,0,0,1,0,'O','P','1','0','V','M','A','U','D','I','O','0','0','3',1,0,0,0,'P','2','V','M',1}};
_Static_assert(sizeof(Snap)==96,"snapshot");
static int cfg(IO*i,D o,D*v){return !i->read(i,2,o,1,v);}
static int mm(D o,D*v){return !gdev->mem(gdev,2,0,o,1,v)&&*v!=0xffffffffU;}
static int mw(D o,D v){return !gdev->mw(gdev,2,0,o,1,&v);}
static int readydev(IO*i,D id,D sub,D rev,D bar){D v=0,ptr=0,cap=0;if(!i||!cfg(i,0,&v)||v!=id||!cfg(i,44,&v)||v!=sub||!cfg(i,8,&v)||(v&255)!=rev||!cfg(i,4,&v)||(v&65535)!=0||!(v&0x100000)||!cfg(i,16,&v)||v!=bar||!cfg(i,20,&v)||v||!cfg(i,0x34,&ptr))return 0;for(int k=0;k<32;k++){ptr&=0xfc;if(ptr<0x40||ptr>0xf8||!cfg(i,ptr,&cap))return 0;if((cap&255)==1)return cfg(i,ptr+4,&v)&&!(v&3);ptr=cap>>8;}return 0;}
static int mse(W value){D v=0;for(int i=0;i<2;i++){gdev->write(gdev,1,4,1,&value);if(cfg(gdev,4,&v)&&(v&65535)==value){s.cmd_after=value;return 1;}}return 0;}
static int waitpw(BS*bs,D state,D fuse){D a=0,b=0;for(int i=0;i<100;i++){if(!mm(0x45404,&a)||!mm(0x42000,&b))return 0;if((a&state)==state&&(b&fuse)==fuse)return 1;if(bs->stall(10))return 0;}return 0;}
static D request_mask;static int clock_touched;
static int undo(void){D v=0,dr=0;int ok=1;if(clock_touched){if(!mm(0x45404,&dr)||(dr&0x15)!=0x15||!mw(0x65900,s.clock_before)||!mm(0x65900,&v)||v!=s.clock_before)ok=0;}
 for(int k=2;k>=0;k--){D bit=2u<<(2*k);if(request_mask&bit){if(!mm(0x45400,&v)||!mw(0x45400,v&~bit)||!mm(0x45400,&v)||(v&bit)){ok=0;break;}else request_mask&=~bit;}}
 s.rollback=ok?1:2;return ok;}
static int publish6(BS*bs){Table*t=0;U key=0;if(bs->locate(&acpi,0,(P*)&t)||!t)return 0;B*p=(B*)&s;B sum=0;s.hdr[9]=0;for(U j=0;j<sizeof(s);j++)sum+=p[j];s.hdr[9]=(B)(0-sum);return !t->install(t,&s,sizeof(s),&key);}
static int clock_seed(BS*bs){D a=0,b=0,debug=0,kvm=0,pin=0,verify=0; s.status=1; // skip
 if(gc!=1||ac!=1||!gdev||!gdev->mem||!gdev->mw||!gdev->write||!bs->stall||!readydev(gdev,0x46928086,0x46921849,12,0xee000004)||!readydev(adev,0x7ad08086,0x18971849,17,0xed100004)){s.reason=1;goto report;}
 s.stage=1;s.cmd_before=0;
 if(!mse(2)){s.reason=2;goto restore_mse;}
 s.stage=2;
 if(!mm(0x45400,&s.bios_before)||!mm(0x45404,&s.driver_before)||!mm(0x42000,&s.fuse_before)||!mm(0x45504,&s.dc_before)||!mm(0x45408,&kvm)||!mm(0x4540c,&debug)){s.reason=3;goto restore_mse;}
 if(s.bios_before||s.driver_before||s.dc_before||kvm||debug||s.fuse_before!=0x88000000U){s.reason=4;goto restore_mse;}
 for(int i=0;i<3;i++){
  D bit=2u<<(2*i),state=1u<<(2*i),fuse=1u<<(26-i);s.stage=3+i;
  if(!mm(0x45400,&a)||(a&0xaaaaaaaaU)!=request_mask){s.reason=5;goto failure;}
  request_mask|=bit; // include attempted bit even on failed write
  if(!mw(0x45400,a|bit)||!mm(0x45400,&b)||(b&0xaaaaaaaaU)!=request_mask||!waitpw(bs,state,fuse)){s.reason=6;goto failure;}
 }
 s.stage=6;
 if(!mm(0x45404,&s.driver_after)||(s.driver_after&0x15)!=0x15||!mm(0x42000,&s.fuse_after)||(s.fuse_after&0x07000000)!=0x07000000||!mm(0x45400,&s.bios_after)||(s.bios_after&0xaaaaaaaaU)!=0x2a||!mm(0x65900,&s.clock_before)||!mm(0x48414,&pin)){s.reason=7;goto failure;}
 if((s.clock_before!=0&&s.clock_before!=0x8010)||(pin!=0&&pin!=0x80000000U)){s.reason=8;goto failure;}
 if(!mm(0x65900,&verify)||verify!=s.clock_before||!mm(0x45404,&verify)||(verify&0x15)!=0x15){s.reason=9;goto failure;}
 s.stage=7;
 if(s.clock_before==0){clock_touched=1;if(!mw(0x65900,0x8010)||!mm(0x65900,&s.clock_after)||s.clock_after!=0x8010){s.reason=10;goto failure;}}
 else{s.clock_after=s.clock_before;s.reason=12;}
 s.status=2;s.stage=8;
 // Retain BIOS requests and seeded clock for Windows; restore temporary PCI MSE.
 if(!mse(0)){s.status=4;if(mse(2)){undo();mse(0);}return 0;}
 if(publish6(bs)){put(L"OPA6 audio clock seeded / BIOS request held\r\n");return 1;}
 // ACPI publish failed: roll back before any OS handoff.
 if(!mse(2)){s.status=4;return 0;}
 s.reason=11;goto failure;
 failure:s.status=3;if(!undo()){s.status=4;mse(0);return 0;}
 restore_mse:if(!mse(0)){s.status=4;return 0;}
 report:if(publish6(bs))put(L"OPA6 skipped/restored\r\n");return 1;
}
/* If Windows Boot Manager returns after successful handoff, avoid guessing which
   registers it has modified. Power off and restart from the original P2V disk. */
static void seed_returned(void){if(s.status==2)put(L"A6 Windows returned: power off VM / remove ISO\r\n");}

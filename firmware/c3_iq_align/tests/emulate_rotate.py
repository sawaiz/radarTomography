"""Run the linked C3 timing routines under Unicorn RV32IMC with synthetic peripherals.

Usage: python emulate_rotate.py build/rotate-cycle/rotation.elf
Needs unicorn 2.1.4 and pyelftools. No board, RF, boot ROM or RTOS.
"""
import argparse
from pathlib import Path
import struct
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_RISCV, UC_MODE_RISCV32, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn import riscv_const as rv

MASK = (1 << 32) - 1
STACK = 0x3fcfe000
OUTPUT = STACK + 128
EXIT = 0x403ff000
CTRL = 0x60033d5c
ROUTE = 0x60033d90
OWNER = 0x600c1020
PLANS = {16:(400,1<<16),40:(120,1<<15),80:(32,0),'80-late':(16,0)}
INITIAL = 0x12345005


def require(ok, message):
    if not ok:
        raise AssertionError(message)


class Machine:
    def __init__(self, symbols, sections):
        self.cpu = uc = Uc(UC_ARCH_RISCV, UC_MODE_RISCV32)
        self.symbols = symbols
        for base, size in [(0x40380000,0x80000), (0x3fc80000,0x80000),
                           (0x42000000,0x100000), (0x3c000000,0x100000),
                           (0x60000000,0x100000)]:
            uc.mem_map(base,size)
        for addr, data in sections:
            uc.mem_write(addr,data)
        uc.hook_add(UC_HOOK_CODE,self.instruction)
        uc.hook_add(UC_HOOK_MEM_WRITE,self.store,begin=0x60000000,end=0x600fffff)

    def store(self,uc,access,address,size,value,_):
        require(size==4,'unexpected MMIO width')
        self.writes.append((address,value & MASK))

    def instruction(self,uc,pc,size,_):
        if pc==self.symbols['xQueueGenericSend']:
            queue=uc.reg_read(rv.UC_RISCV_REG_A0)
            item=uc.reg_read(rv.UC_RISCV_REG_A1)
            require(queue in (1,2),'unknown queue')
            self.events.append((queue,bytes(uc.mem_read(item,32 if queue==1 else 16))))
            uc.reg_write(rv.UC_RISCV_REG_A0,1)
            uc.reg_write(rv.UC_RISCV_REG_PC,uc.reg_read(rv.UC_RISCV_REG_RA))
            return
        if pc==self.symbols['esp_timer_get_time']:
            uc.reg_write(rv.UC_RISCV_REG_A0,self.wall & MASK)
            uc.reg_write(rv.UC_RISCV_REG_A1,self.wall >> 32)
            uc.reg_write(rv.UC_RISCV_REG_PC,uc.reg_read(rv.UC_RISCV_REG_RA))
            return
        if size==4:
            ins=int.from_bytes(uc.mem_read(pc,4),'little')
            if ins & 0xfffff07f == 0x7e202073:  # C3 machine PCCR read
                rd=(ins >> 7) & 31
                uc.reg_write(rv.UC_RISCV_REG_X0+rd,self.counter & MASK)
                self.counter += self.step
                self.reads += 1
                uc.reg_write(rv.UC_RISCV_REG_PC,pc+4)

    def call(self,which,args):
        uc=self.cpu
        uc.reg_write(rv.UC_RISCV_REG_SP,STACK)
        uc.reg_write(rv.UC_RISCV_REG_RA,EXIT)
        for i,arg in enumerate(args):
            uc.reg_write(rv.UC_RISCV_REG_A0+i,arg & MASK)
        uc.emu_start(self.symbols[which],EXIT,count=30000)
        require(uc.reg_read(rv.UC_RISCV_REG_PC)==EXIT,'instruction budget exceeded')
        require(uc.reg_read(rv.UC_RISCV_REG_SP)==STACK,'stack imbalance')
        return uc.reg_read(rv.UC_RISCV_REG_A0)

    def callbacks(self):
        self.cpu.mem_write(self.symbols['markers'],struct.pack('<I',1))
        self.cpu.mem_write(self.symbols['completions'],struct.pack('<I',2))
        src=b'ABCDEF'
        dst=b'\xff'*6
        self.counter=0xfffffff0
        self.wall=(1<<32)+33
        self.step=0
        self.reads=0
        self.events=[]
        self.writes=[]
        self.cpu.mem_write(OUTPUT,struct.pack('<III',OUTPUT+16,OUTPUT+24,0))
        self.cpu.mem_write(OUTPUT+16,src)
        for prefix,length,address in [(b'RL02',8,dst),(b'RL01',7,dst),
                                      (b'RL01',8,src),(b'RL01',8,dst)]:
            self.cpu.mem_write(OUTPUT+24,address)
            self.cpu.mem_write(OUTPUT+32,prefix+b'1234')
            self.call('marker_received',[OUTPUT,OUTPUT+32,length])
            if address!=dst or length!=8 or prefix!=b'RL01':
                require(not self.events,'accepted non-marker')
        require(len(self.events)==1,'missing or duplicate marker')
        queue,item=self.events.pop()
        require(queue==1 and struct.unpack_from('<qI',item)==(self.wall,self.counter)
                and item[16:26]==b'1234'+src,'marker field mismatch')
        for status in [0,1]:
            self.call('packet_sent',[0,status])
            require(len(self.events)==1,'missing completion')
            queue,item=self.events.pop()
            require(queue==2 and struct.unpack_from('<qI',item)==
                    (-1 if status else self.wall,self.counter),'bad TX completion')
        require(not self.writes,'callback touched radio registers')
        print('PASS callbacks: 4 marker cases and 2 send completions')

    def run(self,tx,name,delta,step,skew,expected,goal,rate):
        # A target near zero forces cycle rollover. Wall time crosses 32 bits too.
        deadline=(1<<32)+10
        self.wall=deadline+skew
        self.counter=goal+delta
        self.step=step
        self.writes=[]
        self.reads=0
        if tx:
            sent=deadline-self.interval
            result=self.call('rotate_tx_due',[sent,sent>>32,goal-self.interval*160])
        else:
            lead,bits=PLANS[rate]
            control=0x80000000 | 16380 | bits
            self.cpu.mem_write(self.symbols['snapshot_late_us'],struct.pack('<I',min(150,lead)))
            self.cpu.mem_write(self.symbols['snapshot_at'], struct.pack('<QI',deadline,goal))
            self.cpu.mem_write(OUTPUT,b'\xff'*8)
            result=self.call('dump_trigger',[INITIAL,control,OUTPUT])
        tag=f'{"TX" if tx else "RX"} {name} target={goal:#x}'
        require(result==expected,f'{tag}: returned {result}, expected {expected}')
        order=[]
        if not tx and expected:
            order=[(CTRL,0),(ROUTE,0xc2040),(OWNER,(INITIAL & ~7)|10),
                   (CTRL,control),(CTRL,control | (1<<19)),(CTRL,control)]
            require(self.reads>=2 and self.counter-step>=goal,tag+' early launch')
        if not tx:
            stamp=int.from_bytes(self.cpu.mem_read(OUTPUT,8),'little')
            require(stamp==(self.wall if expected else (1<<64)-1),tag+' timestamp')
        require(self.writes==order,f'{tag}: unexpected MMIO {self.writes}')
        if name=='stalled':
            require(self.reads==3202,tag+' unexpected spin count')


def load(path):
    with path.open('rb') as file:
        elf=ELFFile(file)
        require(elf.elfclass==32 and elf['e_machine']=='EM_RISCV','expected RISC-V ELF32')
        syms={s.name.split('.')[0]:s['st_value'] for s in elf.get_section_by_name('.symtab').iter_symbols()
              if s.name and s['st_value']}
        sections=[(s['sh_addr'],s.data()) for s in elf.iter_sections()
                  if s['sh_flags'] & 2 and s['sh_type']=='SHT_PROGBITS'
                  and 0x3c000000<=s['sh_addr']<0x42100000]
    for fn in ['rotate_tx_due','dump_trigger']:
        require(0x40380000<=syms[fn]<0x403a0000,fn+' outside C3 IRAM')
    return Machine(syms,sections)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf',type=Path)
    parser.add_argument('--interval-us',type=int,choices=(20000,30000),default=30000)
    args=parser.parse_args()
    machine=load(args.elf)
    machine.interval=args.interval_us
    machine.callbacks()
    # Initial delta in CPU cycles, increment per read, wall offset in us, accept.
    cases=[('guard',-3200,8,-20,True),('early',-3201,8,-20,False),
           ('ordinary',-2320,9,-14,True),('edge',-1,1,0,True),
           ('on-time',0,4,0,True),('last-valid',23998,1,149,True),
           ('late',24000,1,149,False),('stale-wall',-1,4,150,False),
           ('interrupted',-50,24100,0,False),('stalled',-10,0,0,False),
           ('clock-mismatch',-310000,1,-15,False)]
    for rate in [*PLANS,None]:
        tx=rate is None
        # Keep the wall timer unchanged. Read PCCR 15 us before the deadline.
        interval=args.interval_us if tx else args.interval_us-PLANS[rate][0]
        cutoff=150 if tx else min(150,PLANS[rate][0])
        probes=[(name,delta,step,min(skew,cutoff-1) if name=='last-valid' else skew,ok)
                for name,delta,step,skew,ok in cases]
        if not tx:
            probes.append(('lead-expired',-1,4,cutoff,False))
        for ppm,ok in [(-10000,False),(0,True),(10000,False)]:
            delta=round((interval-15)*160*(1+ppm/1e6))-interval*160
            probes.append((f'{ppm}ppm',delta,8,-15,ok))
        for goal in [7,0x7fffffff,0xfffffff0]:
            for case in probes:
                machine.run(tx,*case,goal,rate)
        print(f'PASS {"TX" if tx else f"RX {rate} MS/s"}: {3*len(probes)} linked deadline cases')


if __name__=='__main__':
    main()

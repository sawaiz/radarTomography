"""One simulation supervisor. Wait for any earlier run before resuming missing scenes."""
from pathlib import Path
import os,subprocess,sys,time,shutil
from arm_queue import log

def active():
    check = subprocess.run(['powershell.exe','-NoProfile','-Command',
        "Get-CimInstance Win32_Process -Filter \"Name = 'python.exe'\" -ErrorAction Stop | Where-Object { $_.CommandLine -match 'run16[.]py|a16_arm_fdtd[.]py' } | Select-Object -ExpandProperty ProcessId"],
        capture_output=True,text=True,check=True)
    return bool(check.stdout.strip())

if __name__=='__main__':
    os.chdir(Path(__file__).parent)
    log('Supervisor',os.getpid(),sys.executable)
    earlier=Path('../arm16_fdtd_v1')
    if active():
        log('Waiting on prior openEMS process')
        while active():time.sleep(60)
        time.sleep(20)
        while active():time.sleep(60)
    for name in ['arm','empty','muscle']:
        for path in [Path(name+'_p128/column.npz'),Path(name+'.log')]:
            if (earlier/(name+'_p128/column.npz')).is_file() and (earlier/path).exists() and not path.exists():
                path.parent.mkdir(exist_ok=True)
                shutil.copyfile(earlier/path,path)
    sys.exit(subprocess.call([sys.executable,'arm_queue.py']))

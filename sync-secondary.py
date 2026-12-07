#!/usr/bin/python3
import pathlib,subprocess
root=pathlib.Path(__file__).resolve().parent
p=subprocess.run(['ssh','-F','/dev/null','-i',str(root/'secondary-sync-key'),'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+str(root/'secondary-known-hosts'),'-o','ConnectTimeout=10','eruin@192.168.0.5'],input=(root/'conf/AdGuardHome.yaml').read_bytes(),capture_output=True,text=False,timeout=30)
if p.returncode: raise SystemExit('Secondary DNS synchronization failed (SSH/configuration); primary unchanged')
print(p.stdout.decode().strip())

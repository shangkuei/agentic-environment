#!/usr/bin/env python3
"""Render reviewed headless service files; never install or start an OS service."""
from pathlib import Path
import argparse, getpass, json, plistlib, shutil, re
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--source',type=Path,required=True)
p.add_argument('--state',type=Path,required=True)
p.add_argument('--node',type=Path)
p.add_argument('--user',default=getpass.getuser())
p.add_argument('--output',type=Path)
a=p.parse_args()
if a.user=='root' or not re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}',a.user):raise SystemExit('Expected a non-root portable service username')
source=a.source.expanduser().resolve(strict=True);state=a.state.expanduser().resolve()
node=a.node or Path(shutil.which('node') or '')
if not node.is_file():raise SystemExit('Provide an existing Node executable')
node=node.resolve();script=source/'scripts/serve-self-hosted.mjs'
if not script.is_file():raise SystemExit('Expected a planning source checkout')
for value in [str(source),str(state),str(node),a.user]:
 if any(c in value for c in '\r\n\x00'):raise SystemExit('Invalid path/user')
env={'PLANNING_DB_PATH':str(state/'planning.sqlite'),'PLANNING_ACCESS_KEY_FILE':str(state/'access.key'),'PLANNING_HOST':'127.0.0.1','PLANNING_PORT':'4174','PLANNING_MODE':'rehearsal'}
plan={'source':str(source),'node':str(node),'state':str(state),'user':a.user,'environment':env,'installsService':False,'startsService':False,'createsCredentials':False}
if a.output:
 a.output.mkdir(parents=True,exist_ok=False)
 plist={'Label':'app.agentic-planner','ProgramArguments':[str(node),str(script)],'WorkingDirectory':str(source),'UserName':a.user,'RunAtLoad':True,'KeepAlive':{'SuccessfulExit':False},'ThrottleInterval':5,'EnvironmentVariables':env,'StandardOutPath':str(state/'service.log'),'StandardErrorPath':str(state/'service-error.log')}
 (a.output/'app.agentic-planner.plist').write_bytes(plistlib.dumps(plist))
 quote=lambda x:json.dumps(x.replace('%','%%'))
 unit='[Unit]\nDescription=Agentic planning service\nAfter=network.target\n\n[Service]\nType=simple\nUser='+a.user+'\nWorkingDirectory='+quote(str(source))+'\nExecStart='+quote(str(node))+' '+quote(str(script))+'\nRestart=on-failure\nRestartSec=5\nUMask=0077\n'
 unit+=''.join('Environment='+quote(k+'='+v)+'\n' for k,v in env.items())
 unit+='\n[Install]\nWantedBy=multi-user.target\n'
 (a.output/'agentic-planner.service').write_text(unit)
 (a.output/'review.json').write_text(json.dumps(plan,indent=2)+'\n')
 plan['renderedTo']=str(a.output.resolve())
print(json.dumps(plan,indent=2))

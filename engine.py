"""Local Android development workflows; no automatic cloud access."""
import json
import os
import re
import selectors
import shutil
import signal
import subprocess
import time
import uuid
from pathlib import Path

EXCLUDED = {"build", ".gradle", ".git", ".venv", ".kotlin", "__pycache__"}
MODES = {"check", "mirror", "logcat", "script", "all", "build", "compile", "apk",
         "git_status", "git_diff", "git_log", "github_status"}
TASK = re.compile(r":(?:[A-Za-z0-9_.-]+:)*assemble[A-Za-z0-9_]+\Z")
COMPONENT = re.compile(r"[A-Za-z0-9_.$]+\Z")

def locate(name):
    found = shutil.which(name)
    if found:
        return found
    roots = [os.getenv("ANDROID_SDK_ROOT"), os.getenv("ANDROID_HOME"), str(Path.home()/"Android/Sdk")]
    for root in filter(None, roots):
        sdk = Path(root)
        versions = sorted((sdk/"build-tools").glob("*"), key=lambda p: tuple(map(int, re.findall(r"\d+", p.name))), reverse=True)
        for candidate in [sdk/"platform-tools"/name, *(v/name for v in versions)]:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
    if name == "gradle":
        for candidate in sorted((Path.home()/".local/opt").glob("gradle-*/bin/gradle"), reverse=True):
            if os.access(candidate, os.X_OK):
                return str(candidate)
    raise RuntimeError("Missing tool: "+name)

def phones(output):
    return [x[0] for line in output.splitlines() if len(x:=line.split())>2 and x[1]=="device"
            and not x[0].startswith("emulator-") and any(v.startswith("usb:") for v in x[2:])]

def copy_snapshot(source, target, stop, exclude=()):
    """Publish a private snapshot only on success; preserve symlinks without following."""
    source, target = Path(source).resolve(strict=True), Path(target).absolute()
    parent = target.parent.resolve()
    if not source.is_dir() or source == parent or source in parent.parents or target.exists() or target.is_symlink():
        raise RuntimeError("Unsafe or existing snapshot destination")
    parent.mkdir(parents=True, exist_ok=True)
    staging = parent/(".partial-"+uuid.uuid4().hex)
    staging.mkdir(mode=0o700)
    def check():
        if stop.is_set():
            raise RuntimeError("Cancelled")
    def copyfile(src, dst):
        with open(src, "rb") as inp, open(dst, "xb") as out:
            while True:
                check()
                block = inp.read(1024*1024)
                if not block: break
                out.write(block)
        shutil.copystat(src,dst,follow_symlinks=False)
        return dst
    try:
        shutil.copytree(source, staging, symlinks=True, dirs_exist_ok=True,
                        ignore=lambda _, names: [n for n in names if n in exclude],
                        copy_function=copyfile)
        os.chmod(staging,0o700)
        check()
        if target.exists() or target.is_symlink():
            raise RuntimeError("Snapshot destination already exists")
        staging.rename(target)
    finally:
        if staging.exists(): shutil.rmtree(staging)

def outputs(root, task):
    parts=task.strip(":").split(":")
    if any(p in (".","..") for p in parts): raise RuntimeError("Invalid module path")
    module=root.joinpath(*parts[:-1]).resolve()
    if module != root and root not in module.parents: raise RuntimeError("Module outside project")
    result={}
    for meta in module.glob("build/outputs/apk/**/output-metadata.json"):
        if root not in meta.resolve().parents: continue
        data=json.loads(meta.read_text())
        if "assemble"+data.get("variantName","").lower()!=parts[-1].lower(): continue
        for item in data.get("elements",[]):
            if item.get("filters"): continue
            apk=(meta.parent/item["outputFile"]).resolve()
            if meta.parent.resolve() in apk.parents and root in apk.parents and apk.is_file() and apk.suffix==".apk":
                st=apk.stat()
                result[apk]=(st.st_mtime_ns,st.st_ctime_ns,st.st_size,st.st_ino)
    return result

class Engine:
    def __init__(self, emit, stop):
        self.emit,self.stop=emit,stop

    def run(self,args,cwd=None,timeout=3600,capture=True):
        if self.stop.is_set(): raise RuntimeError("Cancelled")
        # Never print the pasted script or environment values as command arguments.
        self.emit("$ "+(str(args[0])+" [script]" if "-c" in args and "bash" in str(args[0]) else str(args[0])))
        proc=subprocess.Popen(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              start_new_session=True)
        data=bytearray()
        pending=b""
        deadline=time.monotonic()+timeout
        def emit_line(line): self.emit(line.decode("utf-8",errors="replace"))
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout,selectors.EVENT_READ)
                while selector.get_map():
                    if self.stop.is_set() or time.monotonic()>deadline:
                        raise RuntimeError("Cancelled or timed out")
                    for key,_ in selector.select(.1):
                        block=os.read(key.fd,65536)
                        if not block:
                            selector.unregister(key.fileobj); break
                        if capture:
                            if len(data)+len(block)>4*1024*1024:
                                raise RuntimeError("Command output exceeds capture limit")
                            data.extend(block)
                        pending+=block
                        lines=pending.split(b"\n")
                        pending=lines.pop()
                        for line in lines: emit_line(line)
                        if len(pending)>65536:
                            emit_line(pending);pending=b""
                if pending: emit_line(pending)
            while proc.poll() is None:
                if self.stop.wait(.1) or time.monotonic()>deadline: raise RuntimeError("Cancelled or timed out")
            if proc.returncode: raise RuntimeError("Command failed: "+str(proc.returncode))
        finally:
            if proc.poll() is None:
                try: os.killpg(proc.pid,signal.SIGTERM)
                except ProcessLookupError: pass
                try: proc.wait(2)
                except subprocess.TimeoutExpired:
                    try: os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError: pass
                    proc.wait()
            proc.stdout.close()
        return data.decode("utf-8",errors="replace")

    def execute(self,mode,root,script="",apk=None,task=":app:assembleDebug"):
        if mode not in MODES: raise RuntimeError("Unknown operation")
        root=Path(root).resolve()
        if mode in ("script","build","all","compile") and not any((root/x).is_file() for x in ("settings.gradle","settings.gradle.kts")):
            raise RuntimeError("Select a Gradle project")
        if mode in ("build","all","compile") and (not TASK.fullmatch(task) or any(p in (".","..") for p in task.split(":"))):
            raise RuntimeError("Invalid Gradle assemble task")
        if mode=="script" and not script.strip(): raise RuntimeError("Empty script")
        commands={"git_status":["status","--short","--branch"],"git_diff":["diff","--stat"],"git_log":["log","-15","--oneline"]}
        if mode in commands:
            self.run([locate("git"),"-C",str(root)]+commands[mode]);return
        if mode=="github_status":
            self.run([locate("gh"),"repo","view","--json","nameWithOwner,visibility,url"],cwd=root,timeout=30);return
        if mode not in ("script","compile"):
            adb=locate("adb")
            devices=phones(self.run([adb,"devices","-l"]))
            if len(devices)!=1: raise RuntimeError("Connect exactly one authorized USB phone")
            serial=devices[0];prefix=[adb,"-s",serial]
            if self.run(prefix+["get-state"]).strip()!="device": raise RuntimeError("USB device not ready")
        if mode=="check": return
        if mode=="logcat":
            self.run(prefix+["logcat","-v","threadtime"],timeout=86400,capture=False);return
        if mode=="mirror":
            self.run([locate("scrcpy"),"-s",serial],timeout=86400,capture=False);return
        if mode in ("script","all") and script.strip():
            dest=Path.home()/".local/share/droidforge/backups"/(root.name+"-"+uuid.uuid4().hex)
            copy_snapshot(root,dest,self.stop,EXCLUDED)
            self.emit("Source backup: "+str(dest))
            self.run(["/bin/bash","-e","-c",script],cwd=root,capture=False)
        if mode in ("all","build","compile"):
            before=outputs(root,task) if mode!="compile" else {}
            gradle=["/bin/bash",str(root/"gradlew")] if (root/"gradlew").is_file() else [locate("gradle")]
            self.run(gradle+[task,"--console=plain","--no-daemon","--rerun-tasks"],cwd=root,capture=False)
            if mode=="compile": return
            candidates=[p for p,signature in outputs(root,task).items() if before.get(p)!=signature]
            if len(candidates)!=1: raise RuntimeError("Expected one newly generated universal APK; select APK manually")
            apk=candidates[0]
        if mode in ("all","build","apk"):
            apk=Path(apk).resolve(strict=True)
            if not apk.is_file() or apk.suffix.lower()!=".apk": raise RuntimeError("Select an APK file")
            info=self.run([locate("aapt2"),"dump","badging",str(apk)])
            pkg=re.search(r"^package: name='([^']+)'",info,re.M)
            act=re.search(r"^launchable-activity: name='([^']+)'",info,re.M)
            if not pkg or not act or not COMPONENT.fullmatch(pkg[1]) or not COMPONENT.fullmatch(act[1]):
                raise RuntimeError("No launchable activity")
            if phones(self.run([adb,"devices","-l"]))!=[serial]: raise RuntimeError("USB device changed")
            if "Success" not in self.run(prefix+["install","-r",str(apk)],timeout=300).splitlines():
                raise RuntimeError("Install not confirmed")
            result=self.run(prefix+["shell","am","start","-W","-n",pkg[1]+"/"+act[1]])
            if "Status: ok" not in result or re.search(r"^Error",result,re.M): raise RuntimeError("Launch not confirmed")

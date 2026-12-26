"""Bounded, read-only discovery; never executes a project's Gradle files."""
from pathlib import Path
import os
from engine import locate, phones

def is_project(path):
    path=Path(path)
    return path.is_dir() and any((path / x).is_file() for x in ("settings.gradle","settings.gradle.kts"))

def discover_projects(roots, limit=30, depth=3, budget=800):
    found=[]
    seen=set()
    remaining=budget
    for base in roots:
        base=Path(base).expanduser()
        if not base.is_dir(): continue
        try:
            for folder, dirs, _ in os.walk(base,followlinks=False):
                remaining-=1
                if remaining<0: return found
                path=Path(folder)
                if path!=base and len(path.relative_to(base).parts)>=depth: dirs.clear()
                dirs[:]=sorted(d for d in dirs if not d.startswith(".") and d not in ("build","node_modules","Android","venv"))
                if is_project(path):
                    key=path.resolve()
                    if key not in seen:
                        found.append(key);seen.add(key)
                    dirs.clear()
                    if len(found)>=limit:return found
        except OSError: continue
    return found

def inspect_environment(engine):
    tools={}
    for name in ("adb","aapt2","java","gradle","scrcpy","git","gh"):
        try: tools[name]=locate(name)
        except RuntimeError: tools[name]=None
    devices=[]
    error=None
    if tools["adb"]:
        try: devices=phones(engine.run([tools["adb"],"devices","-l"],timeout=10))
        except (RuntimeError,OSError) as exc: error=str(exc)
    return tools,devices,error

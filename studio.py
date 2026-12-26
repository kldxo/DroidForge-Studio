import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import threading, queue, json, subprocess
from engine import Engine, copy_snapshot
class Studio(tk.Tk):
    def __init__(self):
        super().__init__(); self.title("DroidForge Studio"); self.geometry("1050x740"); self.minsize(940,540)
        self.configfile=Path.home()/".config/droidforge/settings.json"
        try: saved=json.loads(self.configfile.read_text())
        except (OSError,ValueError): saved={}
        if not isinstance(saved,dict): saved={}
        self.rootpath=tk.StringVar(value=saved.get("project",str(Path.home())))
        self.task=tk.StringVar(value=saved.get("task",":app:assembleDebug"))
        self.status=tk.StringVar(value="جاهز / Ready"); self.events=queue.Queue(maxsize=1000); self.dropped=0; self.stop=threading.Event(); self.busy=False
        style=ttk.Style(self);style.theme_use("clam")
        style.configure("TFrame",background="#17212b");style.configure("TLabel",background="#17212b",foreground="#e6edf3")
        outer=ttk.Frame(self,padding=16);outer.pack(fill="both",expand=True)
        ttk.Label(outer,text="DROIDFORGE  /  ANDROID WORKBENCH",font=("Sans",19,"bold")).pack(anchor="w")
        top=ttk.Frame(outer);top.pack(fill="x",pady=12)
        ttk.Entry(top,textvariable=self.rootpath).pack(side="left",fill="x",expand=True)
        self.buttons=[]
        self.button(top,"المشروع",self.choose)
        self.button(top,"فحص USB",lambda:self.start("check"))
        self.button(top,"تثبيت APK",self.apk)
        ttk.Label(outer,text="Gradle task").pack(anchor="w")
        ttk.Entry(outer,textvariable=self.task).pack(fill="x")
        panes=ttk.Panedwindow(outer,orient="vertical");panes.pack(fill="both",expand=True,pady=10)
        self.editor=self.panel(panes,"سكربت تحديث Bash",False)
        self.log=self.panel(panes,"سجل التنفيذ",True)
        actions=ttk.Frame(outer);actions.pack(fill="x")
        for label,mode in [("تحديث وبناء وتشغيل","all"),("بناء وتشغيل","build"),("سكربت فقط","script"),("عرض الهاتف","mirror")]:
            self.button(actions,label,lambda m=mode:self.start(m))
        self.button(actions,"النسخ الاحتياطية",self.backups)
        tools=ttk.Frame(outer);tools.pack(fill="x",pady=4)
        for label,mode in [("بناء فقط","compile"),("Logcat","logcat"),("Git status","git_status"),("Git diff","git_diff"),("Git log","git_log"),("GitHub","github_status")]:
            self.button(tools,label,lambda m=mode:self.start(m))
        self.button(tools,"استعادة نسخة",self.restore)
        self.cancel=ttk.Button(actions,text="إيقاف",command=self.stop.set,state="disabled");self.cancel.pack(side="left",padx=3)
        ttk.Button(actions,text="نسخ السجل",command=self.copy).pack(side="right")
        ttk.Label(outer,textvariable=self.status).pack(anchor="w",pady=8)
        self.protocol("WM_DELETE_WINDOW",self.close);self.after(80,self.poll)
    def panel(self,panes,title,readonly):
        frame=ttk.Frame(panes);panes.add(frame,weight=1)
        ttk.Label(frame,text=title).pack(anchor="w")
        text=tk.Text(frame,bg="#0d141c",fg="#dce8f0",insertbackground="white",font=("Monospace",11),wrap="none",height=10)
        bar=ttk.Scrollbar(frame,command=text.yview);bar.pack(side="right",fill="y");text.configure(yscrollcommand=bar.set);text.pack(fill="both",expand=True)
        if readonly:text.configure(state="disabled")
        return text
    def button(self,parent,label,fn):
        b=ttk.Button(parent,text=label,command=fn);b.pack(side="left",padx=3);self.buttons.append(b)
    def choose(self):
        path=filedialog.askdirectory(initialdir=self.rootpath.get())
        if path:self.rootpath.set(path)
    def apk(self):
        path=filedialog.askopenfilename(filetypes=[("Android package","*.apk")])
        if path:self.start("apk",path)
    def backups(self):
        path=Path.home()/".local/share/droidforge/backups";path.mkdir(parents=True,exist_ok=True)
        try:subprocess.Popen(["xdg-open",str(path)])
        except OSError as e:messagebox.showerror("Backups",str(e))
    def restore(self):
        import shutil
        base=Path.home()/".local/share/droidforge/backups"
        if not base.is_dir(): messagebox.showinfo("الاستعادة","لا توجد نسخ احتياطية"); return
        src=filedialog.askdirectory(initialdir=base)
        if not src:return
        source=Path(src).resolve()
        if source.parent!=base.resolve():messagebox.showerror("الاستعادة","اختر نسخة مباشرة من مجلد النسخ");return
        parent=filedialog.askdirectory()
        if not parent:return
        target=Path(parent).resolve()/(source.name+"-restored")
        if target.exists() or source in target.parents:messagebox.showerror("الاستعادة","مسار غير صالح أو موجود");return
        self.busy=True; self.stop.clear()
        for b in self.buttons:b.configure(state="disabled")
        self.status.set("استعادة النسخة"); self.cancel.configure(state="normal")
        def worker():
            try:
                copy_snapshot(source,target,self.stop)
                self.events.put(("log",str(target)));msg="تمت الاستعادة"
            except Exception as exc:
                self.events.put(("log",str(exc)));msg="فشلت الاستعادة أو أُلغيت"
            self.events.put(("done",msg))
        threading.Thread(target=worker,daemon=True).start()
    def copy(self):
        self.clipboard_clear();self.clipboard_append(self.log.get("1.0","end-1c"))
    def emit(self,msg):
        try:self.events.put_nowait(("log",msg))
        except queue.Full:self.dropped+=1
    def start(self,mode,apk=None):
        if self.busy:return
        script=self.editor.get("1.0","end-1c")
        if mode in ("all","script","build","compile") and not messagebox.askyesno("تأكيد التنفيذ","سيتم تشغيل سكربتات Bash أو Gradle بصلاحيات حسابك. تابع فقط إذا كنت تثق بالمشروع والسكربت."):return
        root,task=self.rootpath.get(),self.task.get()
        try:
            self.configfile.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            self.configfile.write_text(json.dumps({"project":root,"task":task}))
        except OSError as e:messagebox.showerror("Settings",str(e));return
        self.busy=True;self.stop.clear();self.dropped=0;self.status.set("جارٍ التنفيذ")
        for b in self.buttons:b.configure(state="disabled")
        self.cancel.configure(state="normal")
        self.log.configure(state="normal");self.log.delete("1.0","end");self.log.configure(state="disabled")
        def worker():
            try:Engine(self.emit,self.stop).execute(mode,root,script,apk,task);msg="اكتملت العملية"
            except Exception as e: self.events.put(("log",str(e)));msg="فشل التنفيذ أو أُلغي"
            self.events.put(("done",msg))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        for _ in range(300):
            try:kind,msg=self.events.get_nowait()
            except queue.Empty:break
            if kind=="log":
                self.log.configure(state="normal");self.log.insert("end",msg+"\n")
                if int(self.log.index("end-1c").split(".")[0])>5000:self.log.delete("1.0","501.0")
                self.log.see("end");self.log.configure(state="disabled")
            else:
                self.busy=False;self.status.set(msg+(f" — {self.dropped} سطر لم يُعرض" if self.dropped else ""));self.cancel.configure(state="disabled")
                for b in self.buttons:b.configure(state="normal")
        self.after(80,self.poll)
    def close(self):
        if self.busy:self.stop.set();self.status.set("جارٍ الإيقاف؛ أغلق بعد انتهاء العملية")
        else:self.destroy()
if __name__=="__main__":Studio().mainloop()

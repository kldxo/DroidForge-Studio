"""DroidForge Studio 0.4 — native GTK4 desktop workbench."""
import json
import queue
import threading
import subprocess
from pathlib import Path
import gi
gi.require_version("Gtk","4.0")
gi.require_version("Adw","1")
gi.require_version("GtkSource","5")
from gi.repository import Gtk, Adw, GtkSource, Gdk, GLib, Gio
from engine import Engine, copy_snapshot
from discovery import discover_projects, inspect_environment, is_project

# Original inline SVG assets, avoiding a dependency on a desktop icon theme.
ICONS={
 "folder":'<path d="M3 6h7l2 2h9v12H3z"/>',
 "phone":'<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M10 18h4"/>',
 "play":'<path d="m8 4 12 8-12 8z"/>',
 "build":'<path d="m4 19 8-8m-2-5 4-3 6 6-3 4-5-2z"/>',
 "terminal":'<path d="m4 6 6 6-6 6m9 0h7"/>',
 "stop":'<rect x="5" y="5" width="14" height="14" rx="2"/>',
 "backup":'<path d="M4 6h16v15H4zM2 3h20v3H2zM9 10h6"/>',
 "git":'<path d="M7 3v13m0-5 10-5m0 0v10"/><circle cx="7" cy="3" r="2"/><circle cx="7" cy="19" r="2"/><circle cx="17" cy="6" r="2"/>',
 "refresh":'<path d="M20 11a8 8 0 1 0-2 6M20 4v7h-7"/>',
 "copy":'<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V4H4v12h4"/>',
}
CSS=b"""
window { background: #0b1016; color: #edf2f7; }
.droid-shell { background: #0b1016; }
.droid-side { background: #141b24; padding: 14px; border-radius: 14px; }
.droid-card { background: #18212b; padding: 12px; border-radius: 12px; }
.droid-brand { font-size: 20px; font-weight: 800; color: #edf2f7; }
.droid-section { font-size: 13px; font-weight: 700; color: #b8c7d8; }
.droid-subtle { color: #aab8c7; }
.droid-action { padding: 9px; border-radius: 8px; }
.droid-primary { background: #285f65; color: #fff; }
.droid-status { background: #141b24; padding: 10px; border-radius: 10px; }
textview, textview text { font-family: monospace; }
"""
L={
"project":("Project","المشروع"),"choose":("Choose project","اختيار المشروع"),
"discover":("Discover projects","اكتشاف المشاريع"),"task":("Gradle assemble task","مهمة بناء Gradle"),
"device":("USB device","هاتف USB"),"refresh":("Refresh tools and devices","فحص الأدوات والهواتف"),
"check":("Check phone","فحص الهاتف"),"apk":("Install APK","تثبيت APK"),
"mirror":("Mirror phone","عرض الهاتف"),"logcat":("Logcat","سجل Logcat"),
"compile":("Build only","بناء فقط"),"build":("Build & run","بناء وتشغيل"),
"all":("Update, build & run","تحديث وبناء وتشغيل"),"script":("Run script only","تنفيذ السكربت فقط"),
"backups":("Backups","النسخ الاحتياطية"),"restore":("Restore copy","استعادة نسخة"),
"git_status":("Git status","حالة Git"),"git_diff":("Git diff","تغييرات Git"),
"git_log":("Git log","سجل Git"),"github_status":("GitHub info","معلومات GitHub"),
"editor":("Bash update script","سكربت تحديث Bash"),"log":("Execution log","سجل التنفيذ"),
"stop":("Stop","إيقاف"),"copy":("Copy log","نسخ السجل"),"ready":("Ready","جاهز"),
"running":("Working…","جارٍ التنفيذ…"),"done":("Completed","اكتملت العملية"),
"failed":("Failed or cancelled","فشلت العملية أو أُلغيت"),
"stopping":("Stopping…","جارٍ الإيقاف…"),"none":("No project selected","لم يُحدد مشروع"),
"no_devices":("No authorized USB phone","لا يوجد هاتف USB مصرح به"),
"not_checked":("Not checked","لم يُفحص"),"tools":("Tools","الأدوات"),
"deploy":("Deployment","التثبيت والتشغيل"),"source":("Source & Git","المصدر و Git"),
"confirm":("Confirm trusted execution","تأكيد التنفيذ الموثوق"),
"warning":("Bash and Gradle run with your account permissions. Continue only if you trust the project and script.","يعمل Bash وGradle بصلاحيات حسابك. تابع فقط إذا كنت تثق بالمشروع والسكربت."),
"cancel":("Cancel","إلغاء"),"continue":("Continue","متابعة"),
"select":("Select","اختيار"),"error":("Error","خطأ"),
"no_projects":("No Gradle projects found in the scanned folders.","لم يُعثر على مشاريع Gradle في المجلدات المفحوصة."),
"invalid":("Choose a folder containing settings.gradle or settings.gradle.kts.","اختر مجلداً يحتوي ملف settings.gradle أو settings.gradle.kts."),
"restore_from":("Choose a backup","اختر نسخة احتياطية"),"restore_to":("Choose a destination parent","اختر المجلد الأب للاستعادة"),
"invalid_backup":("Select a direct child of the backups directory.","اختر نسخة مباشرة من مجلد النسخ الاحتياطية."),
"copied":("Log copied","تم نسخ السجل"),
}

def picture(name):
    svg='<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#d9e8f1" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+ICONS[name]+'</svg>'
    # Gdk.Texture accepts encoded image bytes; SVG support varies with loader.
    try:
        from gi.repository import GdkPixbuf
        loader=GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.write(svg.encode());loader.close()
        return Gtk.Image.new_from_paintable(Gdk.Texture.new_for_pixbuf(loader.get_pixbuf()))
    except Exception:
        return Gtk.Image.new_from_icon_name("applications-development-symbolic")

class Studio(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app,title="DroidForge Studio",default_width=1080,default_height=740)
        self.configfile=Path.home()/".config/droidforge/settings.json"
        try: saved=json.loads(self.configfile.read_text())
        except (OSError,ValueError): saved={}
        if not isinstance(saved,dict):saved={}
        self.language="ar" if saved.get("language")=="ar" else "en"
        root=str(saved.get("project",""))
        self.events=queue.Queue(maxsize=1000);self.stop=threading.Event()
        self.busy=False;self.dropped=0;self.buttons=[];self.translated=[];self.dialogs=[]
        self.device_count=None;self.device_error=None;self.tools={};self.status_key="ready"
        shell=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12);shell.add_css_class("droid-shell")
        self.set_content(shell)
        bar=Adw.HeaderBar()
        brand=Gtk.Label(label="DroidForge Studio  0.4.0");brand.add_css_class("droid-brand");bar.set_title_widget(brand)
        self.lang=Gtk.Button(label="العربية / EN");self.lang.connect("clicked",self.switch_language);bar.pack_end(self.lang)
        shell.append(bar)
        body=Gtk.Box(spacing=12,margin_start=16,margin_end=16);body.set_vexpand(True);shell.append(body)
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC);scroll.set_size_request(248,-1)
        body.append(scroll)
        side=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8);side.add_css_class("droid-side");scroll.set_child(side)
        self.heading(side,"project")
        self.button(side,"choose","folder",lambda:self.choose_project())
        self.button(side,"discover","refresh",lambda:self.find_projects())
        self.heading(side,"deploy")
        for key,icon in [("compile","build"),("build","play"),("all","play"),("script","terminal"),("apk","phone"),("check","phone"),("mirror","phone"),("logcat","terminal")]:
            b=self.button(side,key,icon,lambda k=key:self.choose_apk() if k=="apk" else self.start(k))
            if key=="all":b.add_css_class("droid-primary")
        self.heading(side,"source")
        for key,icon in [("backups","backup"),("restore","backup"),("git_status","git"),("git_diff","git"),("git_log","git"),("github_status","git")]:
            self.button(side,key,icon,lambda k=key:self.open_backups() if k=="backups" else self.restore() if k=="restore" else self.start(k))
        work=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10);work.set_hexpand(True);body.append(work)
        card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6);card.add_css_class("droid-card");work.append(card)
        self.heading(card,"project")
        self.project=Gtk.Entry(text=root if is_project(root) else "");self.project.set_direction(Gtk.TextDirection.LTR);self.project.set_hexpand(True);card.append(self.project)
        self.heading(card,"task")
        self.task=Gtk.Entry(text=str(saved.get("task",":app:assembleDebug")));self.task.set_direction(Gtk.TextDirection.LTR);card.append(self.task)
        status=Gtk.Box(spacing=8);status.add_css_class("droid-card");work.append(status)
        self.device=Gtk.Label(xalign=0,wrap=True);self.device.set_hexpand(True);status.append(self.device)
        self.tool_label=Gtk.Label(xalign=0,wrap=True);self.tool_label.set_hexpand(True);status.append(self.tool_label)
        self.button(status,"refresh","refresh",self.refresh)
        pane=Gtk.Paned(orientation=Gtk.Orientation.VERTICAL);pane.set_vexpand(True);pane.set_wide_handle(True);work.append(pane)
        self.editor=self.text_panel(pane,"editor",True)
        self.log=self.text_panel(pane,"log",False)
        pane.set_position(235)
        bottom=Gtk.Box(spacing=10,margin_start=16,margin_end=16,margin_bottom=12);bottom.add_css_class("droid-status");shell.append(bottom)
        self.status=Gtk.Label(xalign=0);self.status.set_hexpand(True);bottom.append(self.status)
        self.cancel=self.make_button("stop","stop",lambda:self.stop.set());self.cancel.set_sensitive(False);bottom.append(self.cancel)
        bottom.append(self.make_button("copy","copy",self.copy_log))
        self.connect("close-request",self.on_close)
        self.timer=GLib.timeout_add(80,self.poll)
        self.apply_language()

    def tr(self,key):return L[key][self.language=="ar"]
    def heading(self,parent,key):
        label=Gtk.Label(xalign=0);label.add_css_class("droid-section");parent.append(label)
        self.translated.append((label,key))
    def make_button(self,key,icon,fn):
        b=Gtk.Button();b.add_css_class("droid-action")
        row=Gtk.Box(spacing=8);row.append(picture(icon));label=Gtk.Label(xalign=0);row.append(label)
        self.translated.append((label,key));b.set_child(row);b.connect("clicked",lambda *_:fn());return b
    def button(self,parent,key,icon,fn):
        b=self.make_button(key,icon,fn);parent.append(b);self.buttons.append(b);return b
    def text_panel(self,pane,key,editable):
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6);self.heading(box,key)
        buf=GtkSource.Buffer()
        if editable:
            lang=GtkSource.LanguageManager.get_default().get_language("sh")
            if lang:buf.set_language(lang);buf.set_highlight_syntax(True)
        scheme=GtkSource.StyleSchemeManager.get_default().get_scheme("Adwaita-dark") or GtkSource.StyleSchemeManager.get_default().get_scheme("oblivion")
        if scheme:buf.set_style_scheme(scheme)
        view=GtkSource.View.new_with_buffer(buf);view.set_editable(editable);view.set_monospace(True)
        view.set_show_line_numbers(editable);view.set_auto_indent(editable);view.set_direction(Gtk.TextDirection.LTR)
        view.set_wrap_mode(Gtk.WrapMode.NONE);view.set_left_margin(9);view.set_top_margin(6)
        sc=Gtk.ScrolledWindow();sc.set_vexpand(True);sc.set_child(view);box.append(sc)
        if editable:pane.set_start_child(box)
        else:pane.set_end_child(box)
        return view
    def apply_language(self):
        direction=Gtk.TextDirection.RTL if self.language=="ar" else Gtk.TextDirection.LTR
        Gtk.Widget.set_default_direction(direction);self.set_direction(direction)
        for label,key in self.translated:label.set_label(self.tr(key))
        self.project.set_placeholder_text(self.tr("none"));self.status.set_label(self.tr(self.status_key))
        self.update_device()
    def switch_language(self):
        self.language="en" if self.language=="ar" else "ar";self.apply_language()
        try:self.save_settings()
        except OSError as exc:self.dialog(self.tr("error"),str(exc))
    def save_settings(self):
        self.configfile.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        tmp=self.configfile.with_suffix(".tmp")
        tmp.write_text(json.dumps({"project":self.project.get_text(),"task":self.task.get_text(),"language":self.language}))
        tmp.replace(self.configfile)
    def update_device(self):
        if self.device_count is None:msg=self.tr("not_checked")
        elif not self.device_count:msg=self.tr("no_devices")
        else:msg=f"{self.device_count} USB"
        if self.device_error:msg+=" — "+self.device_error
        self.device.set_label(self.tr("device")+": "+msg)
        self.tool_label.set_label(self.tr("tools")+": "+(" / ".join(k for k,v in self.tools.items() if v) or self.tr("not_checked")))
    def dialog(self,title,body,accept=None):
        d=Adw.MessageDialog(transient_for=self,heading=title,body=body)
        d.add_response("cancel",self.tr("cancel"))
        if accept:d.add_response("ok",self.tr("continue"));d.set_response_appearance("ok",Adw.ResponseAppearance.SUGGESTED)
        d.set_close_response("cancel")
        def response(w,r):
            if r=="ok" and accept:accept()
        d.connect("response",response);d.present()
    def pick(self,title,folder,callback,start=None):
        if self.busy:return
        action=Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.OPEN
        d=Gtk.FileChooserNative.new(title,self,action,self.tr("select"),self.tr("cancel"))
        if start and Path(start).is_dir():d.set_current_folder(Gio.File.new_for_path(str(start)))
        if not folder:
            f=Gtk.FileFilter();f.set_name("APK");f.add_pattern("*.apk");d.add_filter(f)
        self.dialogs.append(d)
        def result(w,r):
            file=w.get_file() if r==Gtk.ResponseType.ACCEPT else None
            w.destroy();self.dialogs.remove(w)
            if file and file.get_path():callback(Path(file.get_path()))
        d.connect("response",result);d.show()
    def set_project(self,path):
        if not is_project(path):self.dialog(self.tr("error"),self.tr("invalid"));return
        self.project.set_text(str(path))
        try:self.save_settings()
        except OSError as exc:self.dialog(self.tr("error"),str(exc))
    def choose_project(self):self.pick(self.tr("choose"),True,self.set_project,self.project.get_text() or Path.home())
    def choose_apk(self):self.pick(self.tr("apk"),False,lambda p:self.start("apk",p))
    def find_projects(self):
        def work():
            h=Path.home();return discover_projects([h/"Projects",h/"Downloads",h/"Documents",Path.cwd()])
        self.worker(work,"projects")
    def show_projects(self,paths):
        if not paths:self.dialog(self.tr("discover"),self.tr("no_projects"));return
        d=Adw.MessageDialog(transient_for=self,heading=self.tr("discover"))
        d.add_response("cancel",self.tr("cancel"));d.add_response("select",self.tr("select"))
        options=Gtk.DropDown.new_from_strings([str(p) for p in paths]);d.set_extra_child(options)
        d.connect("response",lambda _,r:self.set_project(paths[options.get_selected()]) if r=="select" else None);d.present()
    def refresh(self):
        self.worker(lambda:inspect_environment(Engine(self.emit,self.stop)),"environment")
    def open_backups(self):
        path=Path.home()/".local/share/droidforge/backups";path.mkdir(parents=True,exist_ok=True,mode=0o700)
        try:subprocess.Popen(["xdg-open",str(path)])
        except OSError as e:self.dialog(self.tr("error"),str(e))
    def restore(self):
        base=Path.home()/".local/share/droidforge/backups"
        def selected(source):
            if source.resolve().parent!=base.resolve():self.dialog(self.tr("error"),self.tr("invalid_backup"));return
            self.pick(self.tr("restore_to"),True,lambda parent:self.worker(lambda:copy_snapshot(source,parent/(source.name+"-restored"),self.stop),"operation"))
        if not base.is_dir():self.dialog(self.tr("error"),self.tr("invalid_backup"));return
        self.pick(self.tr("restore_from"),True,selected,base)
    def get_text(self,view):
        b=view.get_buffer();return b.get_text(b.get_start_iter(),b.get_end_iter(),True)
    def copy_log(self):
        self.get_clipboard().set_content(Gdk.ContentProvider.new_for_value(self.get_text(self.log)));self.status.set_label(self.tr("copied"))
    def emit(self,msg):
        try:self.events.put_nowait(("log",str(msg)))
        except queue.Full:self.dropped+=1
    def start(self,mode,apk=None):
        if self.busy:return
        root=self.project.get_text();task=self.task.get_text();script=self.get_text(self.editor)
        if mode in ("all","script","build","compile","git_status","git_diff","git_log","github_status") and not is_project(root):
            self.dialog(self.tr("error"),self.tr("invalid"));return
        def run():
            try:self.save_settings()
            except OSError as exc:self.dialog(self.tr("error"),str(exc));return
            self.worker(lambda:Engine(self.emit,self.stop).execute(mode,root or Path.home(),script,apk,task),"operation")
        if mode in ("all","script","build","compile"):self.dialog(self.tr("confirm"),self.tr("warning"),run)
        else:run()
    def worker(self,fn,kind):
        if self.busy:return
        self.busy=True;self.stop.clear();self.dropped=0;self.status_key="running"
        self.status.set_label(self.tr("running"));self.log.get_buffer().set_text("")
        for b in self.buttons:b.set_sensitive(False)
        self.cancel.set_sensitive(True)
        def run():
            try:val=fn();self.events.put(("done",(kind,val,None)))
            except Exception as e:self.events.put(("done",(kind,None,str(e))))
        threading.Thread(target=run,daemon=True).start()
    def poll(self):
        buf=self.log.get_buffer()
        for _ in range(200):
            try:kind,value=self.events.get_nowait()
            except queue.Empty:break
            if kind=="log":
                buf.insert(buf.get_end_iter(),value+"\n")
                if buf.get_line_count()>5000:
                    cut=buf.get_start_iter();cut.forward_lines(500);buf.delete(buf.get_start_iter(),cut)
                self.log.scroll_to_iter(buf.get_end_iter(),0.0,False,0,0)
            else:
                op,result,error=value;self.busy=False;self.cancel.set_sensitive(False)
                for b in self.buttons:b.set_sensitive(True)
                self.status_key="failed" if error else "done"
                self.status.set_label(self.tr(self.status_key)+(f" ({self.dropped} omitted)" if self.dropped else ""))
                if error:buf.insert(buf.get_end_iter(),error+"\n")
                elif op=="projects":self.show_projects(result)
                elif op=="environment":
                    self.tools,devices,self.device_error=result;self.device_count=len(devices);self.update_device()
        return GLib.SOURCE_CONTINUE
    def on_close(self,*_):
        if self.busy:self.stop.set();self.status_key="stopping";self.status.set_label(self.tr("stopping"));return True
        GLib.source_remove(self.timer);return False

class App(Adw.Application):
    def __init__(self):super().__init__(application_id="io.droidforge.Studio")
    def do_activate(self):
        if self.get_active_window():self.get_active_window().present();return
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        css=Gtk.CssProvider();css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.window=Studio(self);self.window.present()
        GLib.idle_add(lambda:(self.window.refresh(),GLib.SOURCE_REMOVE)[1])

if __name__=="__main__":App().run(None)

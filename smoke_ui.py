"""Run under xvfb-run on a host with GTK4, Adwaita and GtkSourceView."""
import os, tempfile, time
from pathlib import Path
from unittest.mock import patch
with tempfile.TemporaryDirectory() as tmp:
    os.environ["HOME"]=tmp
    from studio import App, Studio, Gtk, GtkSource, GLib
    app=App()
    assert app.register(None)
    window=Studio(app)
    window.present()
    context=GLib.MainContext.default()
    def flush():
        for _ in range(100):
            while context.pending():context.iteration(False)
            time.sleep(.005)
    flush()
    assert isinstance(window.editor,GtkSource.View)
    assert window.editor.get_buffer().get_language().get_id()=="sh"
    assert window.editor.get_show_line_numbers()
    assert window.language=="en"
    window.switch_language()
    assert window.language=="ar" and window.get_direction()==Gtk.TextDirection.RTL
    assert window.editor.get_direction()==Gtk.TextDirection.LTR
    assert any(label.get_label()=="المشروع" for label,key in window.translated if key=="project")
    window.switch_language()
    window.worker(lambda:42,"operation")
    flush()
    assert not window.busy and window.status_key=="done"
    window.log.get_buffer().set_text("test log")
    window.copy_log()
    window.close()
    flush()
    print("GTK smoke PASS: rendered window, syntax, AR/EN, direction, worker, clipboard")

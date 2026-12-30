"""Drives real Windows apps through the command line. Only uses a new Notepad document."""
import json, os, re, subprocess, sys, tempfile, time

CLI = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "halcyon.py")]
failed = []
sys.stdout.reconfigure(encoding="utf-8")
if not os.environ.get("CI"): sys.exit("This test overwrites and closes Notepad. It runs only on a CI machine.")


def run(*args, steps=None):
    if steps is not None:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f: json.dump(steps, f, ensure_ascii=False)
        args = (*args, "@" + f.name)
    t = time.time(); p = subprocess.run([*CLI, *args], capture_output=True, encoding="utf-8", errors="replace", timeout=90)
    out = p.stdout + p.stderr; print(f"$ {' '.join(args)}  -> {p.returncode}, {time.time() - t:.1f}s\n{out[:2500]}\n", flush=True); return p.returncode, out


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name + "\n", flush=True)
    if not ok: failed.append(name)


c, out = run("look", "--app", "notepad"); check("look lists the text area and the menus", c == 0 and "TextArea" in out and "Menus:" in out)
area = re.search(r'TextArea(?: "([^"]*)")?.*?(?:\{(k\d+)\})?$', out, re.M)
target = {"label": area[1]} if area and area[1] and not area[2] else {"id": area[2]} if area else {}
c, out = run("do", "--app", "notepad", steps=[{"do": "set", **target, "text": "halcyon 翠鸟 1"}]); check("set replaces the text", c == 0 and "翠鸟 1" in out)
c, out = run("do", "--app", "notepad", steps=[{"do": "key", "text": "ctrl+end"}, {"do": "type", "text": " typed 你好 ABC!"}]); check("type and key reach the app", c == 0 and "翠鸟 1 typed 你好 ABC!" in out)
c, out = run("do", "--app", "notepad", steps=[{"do": "type", **target, "text": " more"}]); check("type into a field works in the background", c == 0 and "ABC! more" in out)
c, out = run("do", "--app", "notepad", steps=[{"do": "menu", "text": "Edit"}]); check("menu lists its commands once", c == 0 and "it contains" in out and out.count("Select All") == 1)
c, out = run("do", "--app", "notepad", steps=[{"do": "menu", "text": "Help > About Notepad"}]); check("menu runs a command and the dialog is listed", c == 0 and "About Notepad" in out.split("---")[-1])
c, out = run("do", "--app", "notepad", steps=[{"do": "press", "label": "OK"}]); check("press closes the dialog", c == 0 and 'Button "OK"' not in out.split("---")[-1])
c, out = run("look", "--app", "notepad", "--find", "翠鸟"); check("find works", c == 0 and "TextArea" in out and "Status" not in out)
c, out = run("do", "--app", "notepad", steps=[{"do": "press", "id": "k9999"}]); check("a wrong id is refused", c == 1 and "no longer valid" in out)
c, out = run("do", "--app", "notepad", steps=[{"do": "key", "text": "win+r"}]); check("system shortcuts ask first", c == 3)
c, out = run("look", "--app", "cmd"); check("terminals ask first", c == 3)
c, out = run("look", "--app", "WeChat", "--allow-app", "WeChat"); check("WeChat is refused", c == 2)
c, out = run("look", "--app", "no-such-app"); check("an unknown app is reported", c == 1 and "no app named" in out)
c, out = run("look", "--app", "explorer"); print("(Explorer, for information only)")
subprocess.run(["taskkill", "/f", "/im", "notepad.exe"], capture_output=True)

# A window that is only painted: nothing in it can be reached through UI Automation.
here = os.path.dirname(os.path.abspath(__file__)); painted = os.path.join(tempfile.mkdtemp(), "PaintedApp.exe")
net = os.path.join(os.environ["WINDIR"], "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
print(subprocess.run([net, "/nologo", "/target:winexe", "/out:" + painted, "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", os.path.join(here, "PaintedApp.cs")], capture_output=True, text=True).stdout)
p = subprocess.Popen([painted]); time.sleep(2)
A = ("--app", "PaintedApp"); shot = os.path.join(os.environ.get("RUNNER_TEMP", tempfile.gettempdir()), "painted.png")
c, out = run("look", *A, "--picture", shot); check("painted text is read", c == 0 and 'Seen "Next page"' in out and "ready" in out); check("a painted address is hidden", "fake.user" not in out and "[email-1]" in out)
check("the marked picture is saved", os.path.exists(shot) and os.path.getsize(shot) > 2000)
c, out = run("do", *A, steps=[{"do": "press", "label": "Next page"}]); check("a painted button is pressed", c == 0 and "page 2" in out)
c, out = run("do", *A, steps=[{"do": "press", "label": "Delete"}]); check("a painted Delete asks first", c == 3 and "deleted" not in out)
c, out = run("look", *A); icon = re.search(r"Icon at (\d+),(\d+).*\{(k\d+)\}", out); icons = re.findall(r"Icon at (\d+),(\d+).*?\{(k\d+)\}", out); print("icons:", icons)
icon = next((i for i in icons if int(i[1]) > 45), None)  # below the title bar
check("the icon is found", bool(icon))
if icon:
    c, o = run("do", *A, steps=[{"do": "press", "id": icon[2]}]); check("a nameless icon asks first", c == 3)
    c, o = run("look", *A); c, o = run("do", *A, "--allow-icons", steps=[{"do": "press", "id": icon[2]}]); check("an allowed icon is pressed", c == 0 and "State: icon" in o)
p.kill()
print("failed:", failed) if failed else print("all passed"); sys.exit(bool(failed))

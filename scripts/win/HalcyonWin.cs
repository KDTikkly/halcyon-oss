// halcyon-win: stays running for one Halcyon task and works on apps through UI Automation, mostly in the background.
// One JSON object per line in, one per line out. Element handles are kept, so an action needs no new read of the window.
// C# 5 only: this is compiled on the user's machine with the csc.exe that ships with Windows.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Automation;
using System.Windows.Automation.Text;
using Microsoft.Win32;
using J = System.Collections.Generic.Dictionary<string, object>;
using Rect = System.Windows.Rect;
using Point = System.Windows.Point;
using Draw = System.Drawing;
#if OCR
using System.Runtime.InteropServices.WindowsRuntime;
using System.Threading.Tasks;
#endif

class Oops : Exception {
  public readonly string Via;
  public Oops(string message) : base(message) { }
  public Oops(string message, string via) : base(message) { Via = via; }
}

static class Win32 {
  public delegate bool EnumProc(IntPtr hwnd, IntPtr param);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
  [StructLayout(LayoutKind.Sequential)] public struct LASTINPUTINFO { public uint cbSize, dwTime; }
  [StructLayout(LayoutKind.Sequential)] public struct MOUSEINPUT { public int dx, dy; public uint mouseData, dwFlags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT { public ushort wVk, wScan; public uint dwFlags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Explicit)] public struct INPUTUNION { [FieldOffset(0)] public MOUSEINPUT mi; [FieldOffset(0)] public KEYBDINPUT ki; }
  [StructLayout(LayoutKind.Sequential)] public struct INPUT { public uint type; public INPUTUNION u; }
  [StructLayout(LayoutKind.Sequential)] public struct MSG { public IntPtr hwnd; public uint message; public IntPtr wParam, lParam; public uint time; public int x, y; }

  [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr value);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc proc, IntPtr param);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr parent, EnumProc proc, IntPtr param);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hwnd);
  [DllImport("user32.dll")] public static extern bool IsWindowEnabled(IntPtr hwnd);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hwnd);
  [DllImport("user32.dll")] public static extern bool IsHungAppWindow(IntPtr hwnd);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr hwnd, StringBuilder name, int max);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hwnd, StringBuilder text, int max);
  [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr hwnd, uint cmd);
  [DllImport("user32.dll", EntryPoint = "GetWindowLongW")] public static extern int GetWindowLong(IntPtr hwnd, int index);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hwnd, out RECT rect);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hwnd);
  [DllImport("user32.dll")] public static extern IntPtr GetLastActivePopup(IntPtr hwnd);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr hwnd);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hwnd, int cmd);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hwnd, IntPtr after, int x, int y, int cx, int cy, uint flags);
  [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint from, uint to, bool attach);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern bool PeekMessage(out MSG msg, IntPtr hwnd, uint min, uint max, uint remove);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern bool PostMessage(IntPtr hwnd, uint msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint msg, IntPtr w, string l, uint flags, uint ms, out IntPtr result);
  [DllImport("user32.dll", EntryPoint = "SendMessageTimeoutW")] public static extern IntPtr SendMessageTimeoutInt(IntPtr hwnd, uint msg, IntPtr w, IntPtr l, uint flags, uint ms, out IntPtr result);
  [DllImport("user32.dll")] public static extern bool GetLastInputInfo(ref LASTINPUTINFO info);
  [DllImport("user32.dll", SetLastError = true)] public static extern uint SendInput(uint count, INPUT[] inputs, int size);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool ScreenToClient(IntPtr hwnd, ref POINT lpPoint);
  [DllImport("user32.dll")] public static extern IntPtr ChildWindowFromPointEx(IntPtr hwndParent, POINT pt, uint flags);
  [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hwnd, out RECT rect);
  [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vKey);
  [DllImport("user32.dll")] public static extern int GetSystemMetrics(int index);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern short VkKeyScan(char c);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern uint MapVirtualKey(uint code, uint type);
  [DllImport("kernel32.dll")] public static extern uint GetTickCount();
  [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
  [DllImport("kernel32.dll")] public static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
  [DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr handle);
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern bool QueryFullProcessImageName(IntPtr process, uint flags, StringBuilder path, ref uint size);
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern int GetApplicationUserModelId(IntPtr process, ref uint length, StringBuilder id);
  [DllImport("advapi32.dll", SetLastError = true)] public static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
  [DllImport("user32.dll")] public static extern uint GetDpiForWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr MonitorFromWindow(IntPtr h, uint flags);
  [DllImport("shcore.dll")] public static extern int GetDpiForMonitor(IntPtr monitor, int type, out uint x, out uint y);
  [DllImport("advapi32.dll")] public static extern bool GetTokenInformation(IntPtr token, int cls, out uint info, int size, out int returned);
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr hwnd, int attr, out int value, int size);
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr hwnd, int attr, out RECT value, int size);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hwnd, IntPtr hdc, uint flags);
  [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT p);
  [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr hwnd, uint flags);
  [DllImport("shell32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr ShellExecute(IntPtr hwnd, string verb, string file, string args, string dir, int show);
}

class Proc { public int Pid; public string Path = "", File = "", Description = "", Product = "", Aumid = ""; }
class Win { public IntPtr H; public int Pid, HostPid; public string Cls = "", Title = ""; public bool Tool, Owned, Menu; }
class Info {
  public ControlType Type; public string Role = "", Label = "", Value = "", Id = "";
  public bool Enabled = true, Selected, Secret, Offscreen; public int Hwnd;
}
class Node { public AutomationElement E; public string Role, Label; public bool Row; }
class Target { public string Path, Aumid, Name; public HashSet<string> Exes = new HashSet<string>(StringComparer.OrdinalIgnoreCase); public HashSet<int> Pids = new HashSet<int>(); }
class Entry { public string Name, Aumid; }
class MenuEntry { public AutomationElement E; public Info I; public string Key; }
class Item { public string Kind = "text", Text = ""; public int X, Y, W, H; }
class Shot { public IntPtr H; public Win32.RECT Box; public int W, Ht; public byte[] Pix; public List<Item> Items; } // Pix: BGRA, never written to disk

static class Halcyon {
  const string NeverMsg = "this app must never be automated"; // automation can get these accounts banned
  static readonly string[] Never = { "wechat", "weixin", "wechatappex", "wxwork", "wecom" };
  const string PasswordMsg = "password field; the user must fill it";
  const string CheatMsg = "this game has an anti-cheat, so no input is sent to it";
  const string BusyMsg = "the user is busy at the computer; this step needs the focus and was not done";
  const string AdminMsg = "this app runs as administrator; Halcyon cannot read or control it unless it is run as administrator too";
  const string NoCaptureMsg = "the window cannot be captured";
  const string NoOcrMsg = "no text recognition on this computer";

  static Target app;
  static Shot shot; // the last capture of see
  static List<Node> nodes = new List<Node>();
  static List<string> lines = new List<string>(), menuTitles = new List<string>();
  static readonly Dictionary<int, Proc> procs = new Dictionary<int, Proc>(); // cleared on every request: pids are reused
  static readonly Dictionary<string, FileVersionInfo> versions = new Dictionary<string, FileVersionInfo>(StringComparer.OrdinalIgnoreCase);
  static readonly Dictionary<IntPtr, int> frames = new Dictionary<IntPtr, int>(); // UWP frame -> app pid; a minimized frame loses its CoreWindow
  static readonly HashSet<int> woken = new HashSet<int>();
  static CacheRequest cache;

  // ---------- text ----------
  static string Clean(string s, int n) {
    if (s == null) return "";
    if (s.Length > n * 4) s = s.Substring(0, n * 4);
    StringBuilder b = new StringBuilder();
    foreach (char c in s) {
      if (c == '\u200e' || c == '\u200f' || (c >= '\u202a' && c <= '\u202e') || (c >= '\u2066' && c <= '\u2069') || c == '\ufffc') continue;
      b.Append(c == '\n' || c == '\r' || c == '\t' || c == '\u2028' || c == '\u2029' ? ' ' : c);
    }
    string r = b.ToString().Trim();
    if (r.Length <= n) return r;
    if (char.IsHighSurrogate(r[n - 1])) n--;
    return r.Substring(0, n);
  }
  static string Bare(string s) {
    string l = (s ?? "").Trim().ToLowerInvariant();
    return l.EndsWith(".exe") || l.EndsWith(".app") ? l.Substring(0, l.Length - 4) : l;
  }
  static bool Same(string a, string b) { return string.Equals(a, b, StringComparison.OrdinalIgnoreCase); }
  static string FileOf(string path) {
    if (string.IsNullOrEmpty(path)) return "";
    int i = path.LastIndexOfAny(new char[] { '\\', '/' });
    return path.Substring(i + 1);
  }

  // ---------- apps that are never touched ----------
  static bool BannedName(string name) {
    if (string.IsNullOrEmpty(name)) return false;
    if (name.Contains("微信")) return true; // also covers 企业微信
    return Array.IndexOf(Never, Bare(name)) >= 0;
  }
  static bool BannedAumid(string id) {
    string l = (id ?? "").ToLowerInvariant();
    if (l.Contains("wechat") || l.Contains("weixin") || l.Contains("wxwork") || l.Contains("微信")) return true;
    if (l.Contains("tencent") && l.Contains("wecom")) return true;
    return BannedName(FileOf(l));
  }
  static bool BannedExe(string path) {
    if (string.IsNullOrEmpty(path)) return false;
    if (BannedName(FileOf(path))) return true;
    FileVersionInfo v = Version(path);
    return v != null && (BannedName(v.FileDescription) || BannedName(v.ProductName));
  }
  static bool Banned(Proc p) { return BannedExe(p.Path) || BannedName(p.File) || (p.Aumid.Length > 0 && BannedAumid(p.Aumid)); }

  // ---------- processes and windows ----------
  static FileVersionInfo Version(string path) {
    FileVersionInfo v;
    if (versions.TryGetValue(path, out v)) return v;
    try { v = File.Exists(path) ? FileVersionInfo.GetVersionInfo(path) : null; } catch (Exception) { v = null; }
    versions[path] = v;
    return v;
  }
  static Proc ProcOf(int pid) {
    Proc p;
    if (procs.TryGetValue(pid, out p)) return p;
    p = new Proc(); p.Pid = pid;
    IntPtr h = Win32.OpenProcess(0x1000, false, pid);
    if (h != IntPtr.Zero) {
      try {
        StringBuilder b = new StringBuilder(1024); uint n = 1024;
        if (Win32.QueryFullProcessImageName(h, 0, b, ref n)) p.Path = b.ToString();
        try {
          StringBuilder id = new StringBuilder(512); uint len = 512;
          if (Win32.GetApplicationUserModelId(h, ref len, id) == 0) p.Aumid = id.ToString();
        } catch (EntryPointNotFoundException) { }
      } finally { Win32.CloseHandle(h); }
    }
    p.File = FileOf(p.Path);
    if (p.File.Length == 0) { try { p.File = Process.GetProcessById(pid).ProcessName + ".exe"; } catch (Exception) { } }
    if (p.Path.Length > 0) {
      FileVersionInfo v = Version(p.Path);
      if (v != null) { p.Description = (v.FileDescription ?? "").Trim(); p.Product = (v.ProductName ?? "").Trim(); }
    }
    procs[pid] = p;
    return p;
  }
  /// 1 elevated, 0 not. A token that cannot be opened counts as elevated.
  static bool Elevated(int pid) {
    IntPtr h = Win32.OpenProcess(0x1000, false, pid);
    if (h == IntPtr.Zero) return false;
    try {
      IntPtr token;
      if (!Win32.OpenProcessToken(h, 8, out token)) return Marshal.GetLastWin32Error() == 5;
      try { uint on; int got; return Win32.GetTokenInformation(token, 20, out on, 4, out got) && on != 0; }
      finally { Win32.CloseHandle(token); }
    } finally { Win32.CloseHandle(h); }
  }
  static string ClassOf(IntPtr h) { StringBuilder b = new StringBuilder(256); Win32.GetClassName(h, b, 256); return b.ToString(); }
  static int PidOf(IntPtr h) { uint pid; Win32.GetWindowThreadProcessId(h, out pid); return (int)pid; }
  /// The process an app window belongs to. A UWP window is drawn by ApplicationFrameHost; its CoreWindow child is the app.
  static int RealPid(IntPtr h, string cls) {
    int host = PidOf(h);
    if (cls != "ApplicationFrameWindow") return host;
    int real = 0;
    Win32.EnumProc each = delegate(IntPtr c, IntPtr unused) {
      if (ClassOf(c) != "Windows.UI.Core.CoreWindow") return true;
      int p = PidOf(c);
      if (p == host) return true;
      real = p; return false;
    };
    Win32.EnumChildWindows(h, each, IntPtr.Zero);
    GC.KeepAlive(each);
    if (real != 0) { frames[h] = real; return real; }
    return frames.TryGetValue(h, out real) ? real : host;
  }
  /// Visible top-level windows, front first.
  static List<Win> AllWindows() {
    List<Win> list = new List<Win>();
    Win32.EnumProc each = delegate(IntPtr h, IntPtr unused) {
      try {
        if (!Win32.IsWindowVisible(h)) return true;
        int cloaked = 0;
        try { if (Win32.DwmGetWindowAttribute(h, 14, out cloaked, 4) != 0) cloaked = 0; } catch (DllNotFoundException) { } catch (EntryPointNotFoundException) { }
        if (cloaked != 0) return true;
        string cls = ClassOf(h);
        if (cls == "IME" || cls == "MSCTFIME UI" || cls == "tooltips_class32" || cls == "Shell_TrayWnd" || cls == "Shell_SecondaryTrayWnd" || cls == "Progman" || cls == "WorkerW") return true;
        Win32.RECT r;
        if (!Win32.GetWindowRect(h, out r) || r.Right - r.Left <= 1 || r.Bottom - r.Top <= 1) return true;
        Win w = new Win();
        w.H = h; w.Cls = cls; w.HostPid = PidOf(h); w.Pid = RealPid(h, cls); w.Menu = cls == "#32768";
        StringBuilder t = new StringBuilder(512); Win32.GetWindowText(h, t, 512); w.Title = t.ToString();
        w.Tool = (Win32.GetWindowLong(h, -20) & 0x80) != 0;
        w.Owned = Win32.GetWindow(h, 4) != IntPtr.Zero;
        list.Add(w);
      } catch (Exception) { }
      return true;
    };
    Win32.EnumWindows(each, IntPtr.Zero);
    GC.KeepAlive(each);
    return list;
  }
  static bool IsAppWindow(Win w) { return !w.Menu && !w.Tool && (!w.Owned || w.Title.Length > 0); }
  /// Every window of the target's processes: popup menus first, then front to back.
  static List<Win> AppWindows() {
    List<Win> menus = new List<Win>(), rest = new List<Win>();
    if (app == null) return rest;
    app.Pids.RemoveWhere(delegate(int pid) { Proc p = ProcOf(pid); return p.File.Length == 0 || (p.Path.Length > 0 && !app.Exes.Contains(p.Path)); });
    foreach (Win w in AllWindows()) {
      Proc p = ProcOf(w.Pid);
      if (!app.Pids.Contains(w.Pid) && !(p.Path.Length > 0 && app.Exes.Contains(p.Path))) continue;
      app.Pids.Add(w.Pid);
      (w.Menu ? menus : rest).Add(w);
    }
    menus.AddRange(rest);
    return menus;
  }
  /// The checks that hold for every operation on the target, against the processes as they are now.
  static List<Win> Guard() {
    if (app == null) throw new Oops("open an app first");
    List<Win> ws = AppWindows();
    if (app.Pids.Count == 0) throw new Oops("the app is not running");
    bool me = Elevated(Process.GetCurrentProcess().Id);
    foreach (int pid in app.Pids) {
      if (Banned(ProcOf(pid))) throw new Oops(NeverMsg);
      if (!me && Elevated(pid)) throw new Oops(AdminMsg);
    }
    return ws;
  }
  static bool InFront() {
    IntPtr h = Win32.GetForegroundWindow();
    if (h == IntPtr.Zero || app == null) return false;
    int pid = RealPid(h, ClassOf(h));
    if (app.Pids.Contains(pid)) return true;
    Proc p = ProcOf(pid);
    return p.Path.Length > 0 && app.Exes.Contains(p.Path);
  }

  // ---------- COM shell ----------
  delegate T Work<T>();
  static T Sta<T>(Work<T> work) {
    T result = default(T); Exception error = null;
    Thread t = new Thread(delegate() { try { result = work(); } catch (Exception e) { error = e; } });
    t.SetApartmentState(ApartmentState.STA); t.IsBackground = true; t.Start();
    if (!t.Join(20000)) throw new Oops("the Windows shell did not answer");
    if (error != null) throw new Oops("shell error: " + (error.InnerException ?? error).Message);
    return result;
  }
  static object Com(object o, string name, BindingFlags kind, params object[] args) {
    return o.GetType().InvokeMember(name, kind, null, o, args, CultureInfo.InvariantCulture);
  }
  /// The first entry of shell:AppsFolder that the test accepts, with its shortcut target (may be empty).
  static Entry AppsFolder(Predicate<Entry> test, out string target) {
    string found = "";
    Entry hit = Sta<Entry>(delegate() {
      Type type = Type.GetTypeFromProgID("Shell.Application");
      if (type == null) return null;
      object shell = Activator.CreateInstance(type);
      object folder = Com(shell, "NameSpace", BindingFlags.InvokeMethod, "shell:AppsFolder");
      if (folder == null) return null;
      object items = Com(folder, "Items", BindingFlags.InvokeMethod);
      int count = Convert.ToInt32(Com(items, "Count", BindingFlags.GetProperty));
      for (int i = 0; i < count; i++) {
        object item = Com(items, "Item", BindingFlags.InvokeMethod, i);
        if (item == null) continue;
        Entry e = new Entry();
        e.Name = Com(item, "Name", BindingFlags.GetProperty) as string ?? "";
        e.Aumid = Com(item, "Path", BindingFlags.GetProperty) as string ?? "";
        if (!test(e)) continue;
        try { found = Com(item, "ExtendedProperty", BindingFlags.InvokeMethod, "System.Link.TargetParsingPath") as string ?? ""; } catch (Exception) { }
        return e;
      }
      return null;
    });
    target = found;
    return hit;
  }

  // ---------- resolve, browser, open ----------
  static J Answer(string path, string name, params string[] titles) {
    List<string> t = new List<string>();
    foreach (string s in titles) if (!string.IsNullOrEmpty(s) && !t.Contains(s)) t.Add(s);
    J r = new J();
    r["path"] = path; r["name"] = name; r["title"] = string.Join(" ", t.ToArray());
    return r;
  }
  static J ExeAnswer(string asked, string path) {
    if (BannedExe(path)) throw new Oops(NeverMsg);
    FileVersionInfo v = Version(path);
    string file = FileOf(path), desc = v == null ? "" : (v.FileDescription ?? "").Trim();
    string name = desc.Length > 0 ? desc : Path.GetFileNameWithoutExtension(file);
    return Answer(path, name, asked, name, file, desc, path);
  }
  static string RegValue(RegistryKey root, string key, string value) {
    try {
      using (RegistryKey k = root.OpenSubKey(key)) return k == null ? null : k.GetValue(value) as string;
    } catch (Exception) { return null; }
  }
  static string ResolveLnk(string lnkPath) {
    try {
      Type shellType = Type.GetTypeFromProgID("WScript.Shell");
      if (shellType == null) return "";
      object shell = Activator.CreateInstance(shellType);
      object sc = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { lnkPath });
      if (sc == null) return "";
      object target = sc.GetType().InvokeMember("TargetPath", BindingFlags.GetProperty, null, sc, null);
      return target as string ?? "";
    } catch (Exception) { return ""; }
  }
  static J Resolve(string asked) {
    string q = (asked ?? "").Trim(), want = Bare(q);
    if (want.Length == 0) throw new Oops("no app named " + q);
    if (BannedName(q)) throw new Oops(NeverMsg);
    if (q.IndexOfAny(Path.GetInvalidPathChars()) < 0 && q.ToLowerInvariant().EndsWith(".exe") && Path.IsPathRooted(q) && File.Exists(q))
      return ExeAnswer(q, Path.GetFullPath(q));
    // Running apps: the file name counts first, then the description, then the product name.
    List<Proc> open = new List<Proc>();
    foreach (Win w in AllWindows()) if (IsAppWindow(w)) { Proc p = ProcOf(w.Pid); if (p.Path.Length > 0 && !Same(p.File, "ApplicationFrameHost.exe")) open.Add(p); }
    for (int rank = 0; rank < 3; rank++)
      foreach (Proc p in open) {
        string n = rank == 0 ? p.File : rank == 1 ? p.Description : p.Product;
        if (Bare(n) != want || (rank == 2 && n.IndexOf("Operating System", StringComparison.OrdinalIgnoreCase) >= 0)) continue;
        if (Banned(p)) throw new Oops(NeverMsg);
        // A packaged app cannot be started by its exe path.
        if (p.Aumid.Length > 0) return Answer("appsfolder:" + p.Aumid, p.Description.Length > 0 ? p.Description : q, q, p.Description, p.File, p.Aumid);
        return ExeAnswer(q, p.Path);
      }
    string target = "";
    Entry hit = null;
    try {
      hit = AppsFolder(delegate(Entry e) { return Bare(e.Name) == want || Same(e.Aumid, q) || (e.Aumid.Contains("\\") && Bare(FileOf(e.Aumid)) == want); }, out target);
    } catch (Oops) { } // no usable shell: the exe lookups below still work
    if (hit != null) {
      if (BannedName(hit.Name) || BannedAumid(hit.Aumid) || BannedExe(target)) throw new Oops(NeverMsg);
      string file = target.Length > 0 ? FileOf(target) : hit.Aumid.Contains("\\") ? FileOf(hit.Aumid) : "";
      FileVersionInfo v = target.Length > 0 ? Version(target) : null;
      return Answer("appsfolder:" + hit.Aumid, hit.Name, q, hit.Name, file, v == null ? "" : v.FileDescription, hit.Aumid);
    }
    if (want.IndexOfAny(Path.GetInvalidFileNameChars()) < 0) {
      string key = @"Software\Microsoft\Windows\CurrentVersion\App Paths\" + want + ".exe";
      string[] places = { RegValue(Registry.CurrentUser, key, ""), RegValue(Registry.LocalMachine, key, ""),
        Path.Combine(Environment.SystemDirectory, want + ".exe"), Path.Combine(Environment.GetEnvironmentVariable("SystemRoot") ?? @"C:\Windows", want + ".exe") };
      foreach (string place in places) {
        if (place == null) continue;
        string p = Environment.ExpandEnvironmentVariables(place.Trim().Trim('"'));
        if (p.ToLowerInvariant().EndsWith(".exe") && File.Exists(p)) return ExeAnswer(q, p);
      }
    }
    // Check Desktop shortcuts (.lnk) for launchers and games not registered in App Paths.
    string[] desktops = { Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory) };
    foreach (string dir in desktops) {
      if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir)) continue;
      string[] lnks;
      try { lnks = Directory.GetFiles(dir, "*.lnk"); } catch (Exception) { continue; }
      foreach (string lnk in lnks) {
        if (Bare(Path.GetFileNameWithoutExtension(lnk)) != want) continue;
        string lnkTarget = ResolveLnk(lnk);
        if (string.IsNullOrEmpty(lnkTarget) || !lnkTarget.ToLowerInvariant().EndsWith(".exe") || !File.Exists(lnkTarget)) continue;
        if (BannedName(Path.GetFileNameWithoutExtension(lnk)) || BannedExe(lnkTarget)) throw new Oops(NeverMsg);
        return ExeAnswer(q, Path.GetFullPath(lnkTarget));
      }
    }
    throw new Oops("no app named " + q);
  }
  static J Browser() {
    string id = RegValue(Registry.CurrentUser, @"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice", "ProgId");
    string cmd = id == null ? null : RegValue(Registry.ClassesRoot, id + @"\shell\open\command", "");
    if (cmd == null) cmd = RegValue(Registry.ClassesRoot, @"https\shell\open\command", "");
    if (cmd != null) {
      cmd = Environment.ExpandEnvironmentVariables(cmd.Trim());
      int end = cmd.StartsWith("\"") ? cmd.IndexOf('"', 1) : cmd.ToLowerInvariant().IndexOf(".exe");
      if (end > 0) {
        string path = cmd.StartsWith("\"") ? cmd.Substring(1, end - 1) : cmd.Substring(0, end + 4);
        if (File.Exists(path)) return ExeAnswer("browser", path);
      }
    }
    throw new Oops("no default browser found");
  }
  static J Open(string path, string url) {
    path = path ?? "";
    string aumid = null, display = "", args = null;
    bool packed = path.StartsWith("appsfolder:", StringComparison.OrdinalIgnoreCase);
    if (packed) {
      aumid = path.Substring(11);
      if (aumid.Length == 0 || aumid.IndexOf('"') >= 0) throw new Oops("cannot open: bad app id");
      if (BannedAumid(aumid)) throw new Oops(NeverMsg);
      string target = "";
      Entry e = null;
      try { e = AppsFolder(delegate(Entry x) { return Same(x.Aumid, aumid); }, out target); } catch (Oops) { }
      if (e != null) { display = e.Name; if (BannedName(e.Name) || BannedExe(target)) throw new Oops(NeverMsg); }
    } else {
      if (BannedName(FileOf(path))) throw new Oops(NeverMsg);
      if (!path.ToLowerInvariant().EndsWith(".exe") || !File.Exists(path)) throw new Oops("cannot open: not an app path");
      if (BannedExe(path)) throw new Oops(NeverMsg);
    }
    if (url != null) {
      Uri u;
      if (!Uri.TryCreate(url, UriKind.Absolute, out u) || (u.Scheme != "http" && u.Scheme != "https")) throw new Oops("only http and https addresses can be opened");
      if (packed) throw new Oops("an address needs a browser exe path");
      args = "\"" + u.AbsoluteUri.Replace("\"", "%22").TrimEnd('\\') + "\"";
    }

    HashSet<IntPtr> before = new HashSet<IntPtr>();
    foreach (Win w in AllWindows()) before.Add(w.H);
    // strictness 0: the very exe or app id; 1: same file name or app name; 2: whatever window is new.
    Func<int, Win> find = delegate(int strictness) {
      foreach (Win w in AllWindows()) {
        if (!IsAppWindow(w)) continue;
        Proc p = ProcOf(w.Pid);
        if (Same(p.File, "ApplicationFrameHost.exe")) continue;
        if (packed ? Same(p.Aumid, aumid) : Same(p.Path, path)) return w;
        if (strictness < 1) continue;
        if (!packed && Same(p.File, FileOf(path))) return w;
        if (packed && display.Length > 0 && (Bare(p.Description) == Bare(display) || Bare(p.Product) == Bare(display) || Bare(p.File) == Bare(display))) return w;
        if (strictness > 1 && !before.Contains(w.H)) return w;
      }
      return null;
    };
    procs.Clear();
    Win hit = find(0) ?? find(1);
    if (url != null || hit == null) {
      string file = packed ? "explorer.exe" : path, a = packed ? "\"shell:AppsFolder\\" + aumid + "\"" : args;
      long code = Sta<long>(delegate() { return Win32.ShellExecute(IntPtr.Zero, "open", file, a, packed ? null : Path.GetDirectoryName(path), 4).ToInt64(); }); // 4: show without activating
      if (code <= 32) throw new Oops("cannot open: Windows error " + code);
      Stopwatch clock = Stopwatch.StartNew();
      hit = null;
      while (hit == null && clock.ElapsedMilliseconds < 8000) {
        Pause(60); procs.Clear();
        hit = find(clock.ElapsedMilliseconds < 1500 ? 0 : clock.ElapsedMilliseconds < 4000 ? 1 : 2);
      }
    }
    Target t = new Target();
    t.Path = packed ? null : path; t.Aumid = aumid;
    if (hit != null) {
      Proc p = ProcOf(hit.Pid);
      t.Pids.Add(p.Pid); if (p.Path.Length > 0) t.Exes.Add(p.Path);
      t.Name = display.Length > 0 ? display : p.Description.Length > 0 ? p.Description : Path.GetFileNameWithoutExtension(p.File);
    } else { // no window: a tray app, or one that is still starting
      foreach (Process x in Process.GetProcesses()) {
        Proc p = ProcOf(x.Id);
        if (packed ? Same(p.Aumid, aumid) : Same(p.Path, path)) {
          t.Pids.Add(p.Pid); if (p.Path.Length > 0) t.Exes.Add(p.Path);
          t.Name = display.Length > 0 ? display : p.Description.Length > 0 ? p.Description : Path.GetFileNameWithoutExtension(p.File);
        }
      }
      if (t.Pids.Count == 0) throw new Oops("the app did not start");
    }
    app = t; nodes = new List<Node>(); lines = new List<string>(); shot = null;
    List<Win> ws;
    try { ws = Guard(); } catch (Oops) { app = null; throw; }
    int first = 0; foreach (int id in app.Pids) { first = id; break; }
    J r = new J();
    r["name"] = app.Name; r["pid"] = hit != null ? hit.Pid : first; r["windows"] = ws.FindAll(delegate(Win w) { return !w.Menu; }).Count;
    return r;
  }

  // ---------- reading ----------
  static CacheRequest MakeCache() {
    CacheRequest c = new CacheRequest();
    c.TreeScope = TreeScope.Element | TreeScope.Children;
    c.TreeFilter = Automation.ControlViewCondition;
    c.AutomationElementMode = AutomationElementMode.Full;
    AutomationProperty[] wanted = {
      AutomationElement.NameProperty, AutomationElement.ControlTypeProperty, AutomationElement.IsEnabledProperty, AutomationElement.IsPasswordProperty,
      AutomationElement.AutomationIdProperty, AutomationElement.HelpTextProperty, AutomationElement.LocalizedControlTypeProperty,
      AutomationElement.BoundingRectangleProperty, AutomationElement.IsOffscreenProperty, AutomationElement.NativeWindowHandleProperty,
      AutomationElement.IsKeyboardFocusableProperty, AutomationElement.ProcessIdProperty,
      AutomationElement.IsValuePatternAvailableProperty, ValuePattern.ValueProperty, ValuePattern.IsReadOnlyProperty,
      AutomationElement.IsTogglePatternAvailableProperty, TogglePattern.ToggleStateProperty,
      AutomationElement.IsSelectionItemPatternAvailableProperty, SelectionItemPattern.IsSelectedProperty,
      AutomationElement.IsRangeValuePatternAvailableProperty, RangeValuePattern.ValueProperty,
      AutomationElement.IsExpandCollapsePatternAvailableProperty, ExpandCollapsePattern.ExpandCollapseStateProperty,
      AutomationElement.IsInvokePatternAvailableProperty, AutomationElement.IsScrollItemPatternAvailableProperty,
      AutomationElement.IsScrollPatternAvailableProperty, AutomationElement.IsTextPatternAvailableProperty };
    foreach (AutomationProperty p in wanted) c.Add(p);
    return c;
  }
  static object Prop(AutomationElement e, AutomationProperty p) {
    try { object v = e.GetCachedPropertyValue(p); return v == AutomationElement.NotSupported ? null : v; } catch (Exception) { return null; }
  }
  static string Str(AutomationElement e, AutomationProperty p) { return Prop(e, p) as string ?? ""; }
  static bool Is(AutomationElement e, AutomationProperty p) { object v = Prop(e, p); return v is bool && (bool)v; }
  /// The element with its properties and children read in one round trip, or null when it is gone.
  static AutomationElement Fetch(AutomationElement e) {
    try { return e.GetUpdatedCache(cache); } catch (Exception) { return null; }
  }
  static List<AutomationElement> Kids(AutomationElement fetched) {
    List<AutomationElement> list = new List<AutomationElement>();
    try { foreach (AutomationElement k in fetched.CachedChildren) list.Add(k); } catch (Exception) { }
    return list;
  }
  static Info Read(AutomationElement e) {
    Info i = new Info();
    i.Type = Prop(e, AutomationElement.ControlTypeProperty) as ControlType;
    if (i.Type == null) return i;
    ControlType t = i.Type;
    object enabled = Prop(e, AutomationElement.IsEnabledProperty);
    i.Enabled = !(enabled is bool) || (bool)enabled;
    i.Secret = Is(e, AutomationElement.IsPasswordProperty);
    i.Offscreen = Is(e, AutomationElement.IsOffscreenProperty);
    object hwnd = Prop(e, AutomationElement.NativeWindowHandleProperty);
    if (hwnd is int) i.Hwnd = (int)hwnd;
    i.Id = Str(e, AutomationElement.AutomationIdProperty);
    bool hasValue = Is(e, AutomationElement.IsValuePatternAvailableProperty), readOnly = hasValue && Is(e, ValuePattern.IsReadOnlyProperty);
    bool toggles = Is(e, AutomationElement.IsTogglePatternAvailableProperty);
    string value = "";
    if (hasValue && !i.Secret) value = Str(e, ValuePattern.ValueProperty);
    if (t == ControlType.Window) i.Role = "Window";
    else if (t == ControlType.Button) i.Role = toggles ? "CheckBox" : Is(e, AutomationElement.IsExpandCollapsePatternAvailableProperty) && !Is(e, AutomationElement.IsInvokePatternAvailableProperty) ? "MenuButton" : "Button";
    else if (t == ControlType.SplitButton) i.Role = "MenuButton";
    else if (t == ControlType.HeaderItem) i.Role = "Button";
    else if (t == ControlType.Hyperlink) i.Role = "Link";
    else if (t == ControlType.CheckBox) i.Role = "CheckBox";
    else if (t == ControlType.RadioButton) i.Role = "RadioButton";
    else if (t == ControlType.Edit) {
      object r = Prop(e, AutomationElement.BoundingRectangleProperty);
      i.Role = value.IndexOf('\n') >= 0 || (r is Rect && !((Rect)r).IsEmpty && ((Rect)r).Height > 80) ? "TextArea" : "TextField";
    }
    else if (t == ControlType.Document) { // a web page is a read-only document: only an editable one is a field
      i.Role = !readOnly && (hasValue || (Is(e, AutomationElement.IsTextPatternAvailableProperty) && Is(e, AutomationElement.IsKeyboardFocusableProperty))) ? "TextArea" : "Group";
      if (i.Role == "Group") value = "";
    }
    else if (t == ControlType.ComboBox) i.Role = hasValue && !readOnly ? "ComboBox" : "PopUpButton";
    else if (t == ControlType.MenuItem) i.Role = "MenuItem";
    else if (t == ControlType.Slider || t == ControlType.Spinner) i.Role = "Slider";
    else if (t == ControlType.ListItem || t == ControlType.DataItem || t == ControlType.TreeItem) i.Role = "Row";
    else if (t == ControlType.TabItem) i.Role = "Tab";
    else if (t == ControlType.Image) i.Role = "Image";
    else if (t == ControlType.Text) i.Role = "Text";
    else i.Role = "Group";
    if (string.Equals(Str(e, AutomationElement.LocalizedControlTypeProperty), "heading", StringComparison.OrdinalIgnoreCase)) i.Role = "Heading";

    if (!i.Secret) {
      if (i.Role == "CheckBox" && toggles) { object s = Prop(e, TogglePattern.ToggleStateProperty); value = s is ToggleState && (ToggleState)s == ToggleState.On ? "1" : "0"; }
      else if (i.Role == "RadioButton" && Is(e, AutomationElement.IsSelectionItemPatternAvailableProperty)) value = Is(e, SelectionItemPattern.IsSelectedProperty) ? "1" : "0";
      else if (!hasValue && Is(e, AutomationElement.IsRangeValuePatternAvailableProperty)) {
        object n = Prop(e, RangeValuePattern.ValueProperty);
        if (n is double) value = ((double)n).ToString("0.###", CultureInfo.InvariantCulture);
      }
      else if (!hasValue && (i.Role == "TextArea" || i.Role == "TextField") && Is(e, AutomationElement.IsTextPatternAvailableProperty)) {
        try { value = ((TextPattern)e.GetCurrentPattern(TextPattern.Pattern)).DocumentRange.GetText(400); } catch (Exception) { }
      }
    }
    i.Value = i.Secret ? "(hidden)" : Clean(value, 300);
    i.Selected = i.Role != "RadioButton" && Is(e, AutomationElement.IsSelectionItemPatternAvailableProperty) && Is(e, SelectionItemPattern.IsSelectedProperty);
    if (t == ControlType.TitleBar) return i; // repeats the window title
    i.Label = Clean(Str(e, AutomationElement.NameProperty), 100);
    if (i.Label.Length == 0) i.Label = Clean(Str(e, AutomationElement.HelpTextProperty), 100);
    int number;
    if (i.Label.Length == 0 && i.Role != "Group" && i.Role != "Text" && i.Role != "Image" && i.Role != "Row" && !int.TryParse(i.Id, out number)) i.Label = Clean(i.Id, 100);
    if (i.Role == "Text") { if (i.Label.Length == 0) i.Label = i.Value; i.Value = ""; }
    return i;
  }
  /// The texts of a table or list row that holds nothing to operate, or null when it does.
  static List<string> RowText(AutomationElement fetched) {
    List<string> found = new List<string>(); int count = 0;
    Func<AutomationElement, bool> go = null;
    go = delegate(AutomationElement e) {
      foreach (AutomationElement k in Kids(e)) {
        if (++count > 40) return false;
        AutomationElement f = Fetch(k);
        if (f == null) continue;
        ControlType t = Prop(f, AutomationElement.ControlTypeProperty) as ControlType;
        if (t != ControlType.Text && t != ControlType.Edit && t != ControlType.Image && t != ControlType.Group && t != ControlType.Pane && t != ControlType.Custom) return false;
        if (t == ControlType.Text || t == ControlType.Edit) {
          string v = Is(f, AutomationElement.IsPasswordProperty) ? "" : Clean(Str(f, ValuePattern.ValueProperty), 120);
          if (v.Length == 0) v = Clean(Str(f, AutomationElement.NameProperty), 120);
          if (v.Length > 0 && !found.Contains(v)) found.Add(v);
        }
        if (!go(f)) return false;
      }
      return true;
    };
    return go(fetched) && found.Count > 0 ? found : null;
  }
  static bool Has(string s, string find) { return s.ToLowerInvariant().Contains(find); }
  static bool SystemMenu(Info i) { return i.Id == "SystemMenuBar" || i.Label == "System" || i.Label == "系统" || i.Label == "系統"; }

  class Walk {
    public string Find; public int Limit, Seen; public bool More;
    public Stopwatch Clock = Stopwatch.StartNew();
    public HashSet<int> Tops = new HashSet<int>();
  }
  static void Visit(Walk w, AutomationElement e, int depth, string up, bool top, bool inPage) {
    if (nodes.Count >= w.Limit || w.Seen > 12000 || depth > 80 || w.Clock.ElapsedMilliseconds > 8000) { w.More = true; return; }
    w.Seen++;
    AutomationElement f = Fetch(e);
    if (f == null) return;
    Info i = Read(f);
    if (i.Type == null || i.Type == ControlType.ScrollBar || i.Type == ControlType.Thumb || i.Type == ControlType.Separator) return;
    if (!top && i.Hwnd != 0 && w.Tops.Contains(i.Hwnd)) return; // a dialog is also a child of its owner
    if (i.Type == ControlType.MenuBar && !inPage) { // listed in "menus", not as elements
      if (!SystemMenu(i))
        foreach (AutomationElement k in Kids(f)) {
          string n = Clean(Str(k, AutomationElement.NameProperty), 40);
          if (n.Length > 0 && Prop(k, AutomationElement.ControlTypeProperty) as ControlType == ControlType.MenuItem && !menuTitles.Contains(n)) menuTitles.Add(n);
        }
      return;
    }
    if (i.Role == "Row") {
      if (i.Offscreen && w.Find == null) { w.More = true; return; } // find also searches rows out of view
      List<string> t = RowText(f);
      if (t != null) {
        if (w.Find == null || t.Exists(delegate(string s) { return Has(s, w.Find); })) {
          string label = Clean(t[0], 100);
          Add(f, "Row", label, true, "Row \"" + label + "\"" + (t.Count > 1 ? " = \"" + Clean(string.Join(" | ", t.GetRange(1, t.Count - 1).ToArray()), 300) + "\"" : "") + (i.Selected ? " (selected)" : ""));
        }
        return;
      }
    }
    // Text that only repeats its button or row costs tokens and makes labels ambiguous.
    bool echo = i.Role == "Text" && up.Length > 0 && up.Contains(i.Label);
    bool empty = i.Label.Length == 0 && i.Value.Length == 0;
    bool quiet = i.Role == "Group" || i.Role == "Image" || i.Role == "Row" || i.Role == "Text";
    if (!(empty && quiet) && !echo && (w.Find == null || Has(i.Label, w.Find) || Has(i.Value, w.Find))) {
      string s = i.Role;
      if (i.Role == "Text") s = "Text \"" + i.Label + "\"";
      else {
        if (i.Label.Length > 0) s += " \"" + i.Label + "\"";
        if (i.Value.Length > 0 && i.Value != i.Label) s += " = \"" + i.Value + "\"";
      }
      if (!i.Enabled) s += " (disabled)";
      if (i.Selected) s += " (selected)";
      Add(f, i.Role, i.Label, false, s);
    }
    string context = i.Role == "Button" || i.Role == "Link" || i.Role == "MenuItem" || i.Role == "CheckBox" || i.Role == "RadioButton" || i.Role == "PopUpButton" || i.Role == "MenuButton" || i.Role == "Heading" || i.Role == "Row" || i.Role == "Tab" ? i.Label : i.Role == "Group" ? up : "";
    foreach (AutomationElement k in Kids(f)) {
      Visit(w, k, depth + 1, context, false, inPage || i.Type == ControlType.Document);
      if (nodes.Count >= w.Limit) break;
    }
  }
  static void Add(AutomationElement e, string role, string label, bool row, string line) {
    Node n = new Node(); n.E = e; n.Role = role; n.Label = label; n.Row = row;
    nodes.Add(n); lines.Add(line);
  }
  static AutomationElement FromWindow(IntPtr h) {
    try { return Win32.IsHungAppWindow(h) ? null : AutomationElement.FromHandle(h); } catch (Exception) { return null; }
  }
  static bool Build(string find, int limit) {
    nodes = new List<Node>(); lines = new List<string>(); menuTitles = new List<string>();
    Walk w = new Walk(); w.Find = find; w.Limit = limit;
    List<Win> ws = AppWindows();
    foreach (Win x in ws) w.Tops.Add(x.H.ToInt32());
    // What is in front comes first, so a long list never pushes out a dialog, an open menu or the active window.
    foreach (Win x in ws) {
      AutomationElement e = FromWindow(x.H);
      if (e != null) Visit(w, e, 0, "", true, false);
    }
    return w.More;
  }
  static J Look(string find, int limit, int settle) {
    List<Win> ws = Guard();
    // Chromium and Electron build their tree only once asked, and take a moment.
    bool fresh = false;
    foreach (Win x in ws) if (x.Cls.StartsWith("Chrome_WidgetWin") && woken.Add(x.Pid)) fresh = true;
    if (fresh) {
      int last = -1; Stopwatch s = Stopwatch.StartNew();
      while (s.ElapsedMilliseconds < 2500) { Build(null, 400); if (nodes.Count > 25 && nodes.Count == last) break; last = nodes.Count; Pause(120); }
    }
    bool more = Build(find, limit);
    List<string> before = lines;
    Stopwatch clock = Stopwatch.StartNew();
    while (clock.ElapsedMilliseconds < settle) {
      Pause(45); more = Build(find, limit);
      if (string.Join("\n", lines.ToArray()) == string.Join("\n", before.ToArray())) break;
      before = lines;
    }
    ws = Guard();
    List<string> labels = new List<string>();
    foreach (Node n in nodes) labels.Add(n.Label);
    J r = new J();
    r["elems"] = lines; r["labels"] = labels; r["cut"] = more; r["menus"] = menuTitles;
    r["windows"] = ws.FindAll(delegate(Win w) { return !w.Menu; }).Count; r["front"] = InFront();
    return r;
  }

  // ---------- input ----------
  static uint userTick, ownFrom, ownTo;
  static bool sent;
  static int ownX, ownY;
  static bool ownCursor;
  static string stopPolicy = "hotkey"; // "hotkey" (default v0.5.1: Ctrl+Shift+F12 / Pause only) or "strict" (Esc + cursor move + idle)
  static bool KillHotkeyPressed() {
    bool ctrl = (Win32.GetAsyncKeyState(0x11) & 0x8000) != 0;
    bool shift = (Win32.GetAsyncKeyState(0x10) & 0x8000) != 0;
    bool f12 = (Win32.GetAsyncKeyState(0x7B) & 0x8000) != 0;
    bool pause = (Win32.GetAsyncKeyState(0x13) & 0x8000) != 0;
    return (ctrl && shift && f12) || pause;
  }
  static bool UserWins() {
    if (KillHotkeyPressed()) return true;
    if (stopPolicy != "strict") return false;
    if ((Win32.GetAsyncKeyState(0x1B) & 0x8000) != 0) return true; // strict mode: Esc also yields
    if (ownCursor) {
      Win32.POINT p;
      if (Win32.GetCursorPos(out p) && (Math.Abs(p.X - ownX) > 16 || Math.Abs(p.Y - ownY) > 16)) return true;
    }
    if (sent && UserIdle() < 250) return true;
    return false;
  }
  static void CheckUserWins() { if (UserWins()) throw new Oops("user_wins"); }
  static void MoveCursorOwn(int x, int y) {
    Win32.SetCursorPos(x, y);
    ownX = x; ownY = y; ownCursor = true;
  }
  static void Pause(int ms) { Thread.Sleep(ms); }
  static uint LastInput() {
    Win32.LASTINPUTINFO i = new Win32.LASTINPUTINFO(); i.cbSize = 8;
    return Win32.GetLastInputInfo(ref i) ? i.dwTime : 0;
  }
  /// GetLastInputInfo also counts what this helper sends, so those moments are left out.
  static uint UserIdle() {
    uint last = LastInput();
    if (!(sent && unchecked(last - ownFrom) <= unchecked(ownTo - ownFrom))) userTick = last;
    return unchecked(Win32.GetTickCount() - userTick);
  }
  /// Games with one of these treat automated input as cheating. Nothing here hides from them: the helper sends no input at all.
  static readonly string[] AntiCheat = { "easyanticheat", "battleye", "beclient", "beservice", "hoyokprotect", "mhyprot", "mhypbase", "anticheatexpert", "ace-base", "ace-guard", "gameguard", "tenprotect", "eaanticheat", "xigncode", "faceit", "vgk.sys", "vanguard", "ricochet", "neacsafe", "nethunt", "anticheat", "anti-cheat" };
  static readonly HashSet<string> Shared = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "common", "steamapps", "program files", "program files (x86)", "windows", "system32", "windowsapps", "users", "desktop", "downloads", "documents", "games", "appdata", "local", "programs", "temp" };
  static readonly Dictionary<string, string> guarded = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
  /// The anti-cheat found in the folder of a program or up to three folders above it, or "".
  static string Protection(string exe) {
    string found;
    if (string.IsNullOrEmpty(exe)) return "";
    if (guarded.TryGetValue(exe, out found)) return found;
    found = "";
    try {
      DirectoryInfo d = new FileInfo(exe).Directory;
      for (int up = 0; up < 4 && d != null && d.Parent != null && !Shared.Contains(d.Name) && found.Length == 0; up++, d = d.Parent)
        try {
          foreach (FileSystemInfo f in d.EnumerateFileSystemInfos()) {
            string name = f.Name.ToLowerInvariant();
            foreach (string a in AntiCheat) if (name.Contains(a)) { found = f.Name; break; }
            if (found.Length > 0) break;
          }
        } catch (UnauthorizedAccessException) { } catch (IOException) { }
    } catch (ArgumentException) { } catch (IOException) { } catch (UnauthorizedAccessException) { } catch (NotSupportedException) { }
    guarded[exe] = found;
    return found;
  }
  static void Fair() {
    if (app == null) return;
    foreach (int pid in new List<int>(app.Pids)) if (Protection(ProcOf(pid).Path).Length > 0) throw new Oops(CheatMsg);
  }
  static void Send(List<Win32.INPUT> inputs) {
    Fair();
    SendAny(inputs);
  }
  static void SendAny(List<Win32.INPUT> inputs) { // releases must get through whatever happens
    UserIdle();
    uint from = unchecked(Win32.GetTickCount() - 16);
    uint done = Win32.SendInput((uint)inputs.Count, inputs.ToArray(), Marshal.SizeOf(typeof(Win32.INPUT)));
    ownFrom = from; ownTo = unchecked(Win32.GetTickCount() + 30); sent = true;
    if (done != inputs.Count) throw new Oops("Windows blocked the input");
  }
  static Win32.INPUT Key(int vk, int scan, uint flags) {
    Win32.INPUT i = new Win32.INPUT(); i.type = 1;
    i.u.ki.wVk = (ushort)vk; i.u.ki.wScan = (ushort)scan; i.u.ki.dwFlags = flags;
    return i;
  }
  static Win32.INPUT Mouse(uint flags) { Win32.INPUT i = new Win32.INPUT(); i.type = 0; i.u.mi.dwFlags = flags; return i; }
  static Win32.INPUT VKey(int vk, bool up) {
    bool extended = (vk >= 0x21 && vk <= 0x28) || vk == 0x2D || vk == 0x2E || vk == 0x5B;
    return Key(vk, (int)Win32.MapVirtualKey((uint)vk, 0), (extended ? 1u : 0u) | (up ? 2u : 0u));
  }
  static Win32.INPUT ScanKey(int vk, bool up) {
    int scan = (int)Win32.MapVirtualKey((uint)vk, 0);
    if (scan == 0) return VKey(vk, up);
    bool extended = (vk >= 0x21 && vk <= 0x28) || vk == 0x2D || vk == 0x2E || vk == 0x5B;
    return Key(0, scan, 0x0008u | (extended ? 1u : 0u) | (up ? 2u : 0u));
  }
  static Win32.INPUT MakeKey(int vk, bool up, bool scan) { return scan ? ScanKey(vk, up) : VKey(vk, up); }
  static Win32.INPUT MouseMoveRel(int dx, int dy) {
    Win32.INPUT i = new Win32.INPUT(); i.type = 0;
    i.u.mi.dx = dx; i.u.mi.dy = dy; i.u.mi.dwFlags = 0x0001u;
    return i;
  }
  static void Tap(int vk) { List<Win32.INPUT> l = new List<Win32.INPUT>(); l.Add(VKey(vk, false)); l.Add(VKey(vk, true)); Send(l); }

  static void WaitIdle() {
    Stopwatch clock = Stopwatch.StartNew();
    while (UserIdle() < 1000) { if (clock.ElapsedMilliseconds > 10000) throw new Oops(BusyMsg); Pause(150); }
  }
  /// Taking focus while the user types sends their keys to the wrong app, so wait for a pause.
  static void ToFront() {
    List<Win> ws = Guard();
    if (InFront()) return;
    Win main = ws.Find(IsAppWindow) ?? ws.Find(delegate(Win w) { return !w.Menu; });
    if (main == null) throw new Oops("the app has no window");
    WaitIdle();
    IntPtr h = main.H;
    if (Win32.IsIconic(h)) Win32.ShowWindow(h, 9);
    IntPtr popup = Win32.GetLastActivePopup(h); // a modal dialog takes the focus for its owner
    if (popup != IntPtr.Zero && Win32.IsWindowVisible(popup)) h = popup;
    Win32.MSG msg; Win32.PeekMessage(out msg, IntPtr.Zero, 0, 0, 0); // attaching needs a message queue
    for (int attempt = 0; attempt < 2; attempt++) {
      uint unused, me = Win32.GetCurrentThreadId();
      IntPtr fg = Win32.GetForegroundWindow();
      uint other = fg == IntPtr.Zero ? 0 : Win32.GetWindowThreadProcessId(fg, out unused), its = Win32.GetWindowThreadProcessId(h, out unused);
      bool a = other != 0 && other != me && Win32.AttachThreadInput(me, other, true);
      bool b = its != 0 && its != me && its != other && Win32.AttachThreadInput(me, its, true);
      try { Win32.BringWindowToTop(h); Win32.SetForegroundWindow(h); }
      finally { if (a) Win32.AttachThreadInput(me, other, false); if (b) Win32.AttachThreadInput(me, its, false); }
      for (int i = 0; i < 20; i++) { Pause(40); if (InFront()) { Pause(120); return; } }
    }
    throw new Oops("could not bring the app to the front");
  }

  // ---------- acting ----------
  static Node NodeAt(object index) {
    Guard();
    int i;
    try { i = Convert.ToInt32(index, CultureInfo.InvariantCulture); } catch (Exception) { throw new Oops("no such element"); }
    if (index == null || i < 0 || i >= nodes.Count) throw new Oops("no such element");
    Node n = nodes[i];
    AutomationElement f = Fetch(n.E);
    if (f == null) throw new Oops("stale");
    Info now = Read(f);
    string label = now.Label;
    if (n.Row) { List<string> t = RowText(f); if (t != null) label = Clean(t[0], 100); }
    if (now.Type == null || now.Role != n.Role || label != n.Label) throw new Oops("stale");
    if (!now.Enabled) throw new Oops("it is disabled");
    n.E = f;
    return n;
  }
  /// A call that opens a modal dialog may not return until the dialog closes: after 1.5 s it counts as sent.
  static void Do(ThreadStart call) {
    Exception error = null;
    Thread t = new Thread(delegate() { try { call(); } catch (Exception e) { error = e; } });
    t.SetApartmentState(ApartmentState.MTA); t.IsBackground = true; t.Start();
    if (!t.Join(1500)) return;
    if (error is ElementNotAvailableException) throw new Oops("stale");
    if (error is ElementNotEnabledException) throw new Oops("it is disabled");
    if (error != null) throw new Oops("it did not respond: " + Clean(error.Message, 120));
  }
  static T Pattern<T>(AutomationElement e, AutomationPattern p) where T : class {
    try { object o; return e.TryGetCurrentPattern(p, out o) ? o as T : null; } catch (Exception) { return null; }
  }
  static bool Pressable(AutomationElement e) {
    return Is(e, AutomationElement.IsInvokePatternAvailableProperty) || Is(e, AutomationElement.IsTogglePatternAvailableProperty) || Is(e, AutomationElement.IsSelectionItemPatternAvailableProperty);
  }
  /// Invoke, toggle, select or expand. Null when the element offers none of them.
  static string Act(AutomationElement e) {
    InvokePattern invoke = Pattern<InvokePattern>(e, InvokePattern.Pattern);
    if (invoke != null) { Do(delegate() { invoke.Invoke(); }); return "pressed"; }
    TogglePattern toggle = Pattern<TogglePattern>(e, TogglePattern.Pattern);
    if (toggle != null) { Do(delegate() { toggle.Toggle(); }); return "pressed"; }
    SelectionItemPattern select = Pattern<SelectionItemPattern>(e, SelectionItemPattern.Pattern);
    if (select != null) { Do(delegate() { select.Select(); }); return "selected"; }
    ExpandCollapsePattern expand = Pattern<ExpandCollapsePattern>(e, ExpandCollapsePattern.Pattern);
    if (expand != null) {
      ExpandCollapseState state;
      try { state = expand.Current.ExpandCollapseState; } catch (Exception) { return null; }
      if (state == ExpandCollapseState.LeafNode) return null;
      Do(delegate() { if (state == ExpandCollapseState.Collapsed) expand.Expand(); else expand.Collapse(); });
      return "pressed";
    }
    return null;
  }
  static void Focus(AutomationElement e) {
    ToFront(); // UI Automation focus also activates the window, so it follows the same rule as front
    Do(delegate() { e.SetFocus(); });
  }
  static void Click(AutomationElement e, int count, bool right) {
    ToFront();
    ScrollItemPattern into = Pattern<ScrollItemPattern>(e, ScrollItemPattern.Pattern);
    Point p; int own;
    try {
      if (into != null && e.Current.IsOffscreen) { into.ScrollIntoView(); Pause(120); }
      Rect r = e.Current.BoundingRectangle;
      if (r.IsEmpty || r.Width <= 1 || r.Height <= 1 || e.Current.IsOffscreen) throw new Oops("it has no place on screen");
      p = new Point(r.X + r.Width / 2, r.Y + r.Height / 2);
      own = e.Current.ProcessId;
    } catch (ElementNotAvailableException) { throw new Oops("stale"); }
    int owner;
    try { owner = AutomationElement.FromPoint(p).Current.ProcessId; } catch (Exception) { throw new Oops("something else covers it"); }
    if (owner != own && !app.Pids.Contains(owner)) throw new Oops("something else covers it");
    if (Banned(ProcOf(owner))) throw new Oops(NeverMsg);
    MouseClick((int)p.X, (int)p.Y, count, right);
  }
  static void MouseFlags(string button, out uint down, out uint up) {
    string b = (button ?? "left").Trim().ToLowerInvariant();
    if (b == "middle" || b == "mid") { down = 0x0020u; up = 0x0040u; return; }
    bool right = b == "right";
    bool swapped = Win32.GetSystemMetrics(23) != 0;
    down = right != swapped ? 0x0008u : 0x0002u;
    up = right != swapped ? 0x0010u : 0x0004u;
  }
  static Win32.POINT ResolveWindowPoint(double x, double y, bool norm, out IntPtr winH, out Win32.RECT box) {
    List<Win> ws = Guard();
    Win front = FrontWindow(ws);
    winH = front.H;
    box = Visible(winH);
    int w = box.Right - box.Left, ht = box.Bottom - box.Top;
    if (w <= 1 || ht <= 1) throw new Oops(NoCaptureMsg);
    int lx = norm ? (int)Math.Round(Math.Max(0.0, Math.Min(1000.0, x)) / 1000.0 * Math.Max(0, w - 1)) : Range((int)Math.Round(x), 0, w - 1);
    int ly = norm ? (int)Math.Round(Math.Max(0.0, Math.Min(1000.0, y)) / 1000.0 * Math.Max(0, ht - 1)) : Range((int)Math.Round(y), 0, ht - 1);
    Win32.POINT at = new Win32.POINT();
    at.X = box.Left + lx;
    at.Y = box.Top + ly;
    IntPtr top = Win32.WindowFromPoint(at);
    if (top != IntPtr.Zero) top = Win32.GetAncestor(top, 2); // GA_ROOT
    if (top == IntPtr.Zero || top != winH) throw new Oops("something else covers it");
    Proc owner = ProcOf(RealPid(top, ClassOf(top)));
    if (!app.Pids.Contains(owner.Pid) && !(owner.Path.Length > 0 && app.Exes.Contains(owner.Path))) throw new Oops("something else covers it");
    if (Banned(owner)) throw new Oops(NeverMsg);
    return at;
  }
  // ---------- zero-cursor-steal background input (v0.5.0 / v0.5.1) ----------
  static IntPtr MakeLParam(int x, int y) { return new IntPtr(((y & 0xFFFF) << 16) | (x & 0xFFFF)); }
  static IntPtr KeyLParam(int vk, bool up, bool prevDown) {
    uint scan = Win32.MapVirtualKey((uint)vk, 0) & 0xFFu;
    bool extended = (vk >= 0x21 && vk <= 0x28) || vk == 0x2D || vk == 0x2E || vk == 0x5B;
    uint lp = 1u | (scan << 16) | (extended ? (1u << 24) : 0u);
    if (prevDown || up) lp |= (1u << 30);
    if (up) lp |= (1u << 31);
    return new IntPtr(unchecked((int)lp));
  }
  static void ResolveBgPoint(double x, double y, bool norm, out IntPtr targetH, out int cx, out int cy, out Win32.POINT screenPt) {
    List<Win> ws = Guard();
    Fair();
    Win front = FrontWindow(ws);
    IntPtr winH = front.H;
    Win32.RECT box = Visible(winH);
    int w = box.Right - box.Left, ht = box.Bottom - box.Top;
    if (w <= 1 || ht <= 1) throw new Oops(NoCaptureMsg);
    int lx = norm ? (int)Math.Round(Math.Max(0.0, Math.Min(1000.0, x)) / 1000.0 * Math.Max(0, w - 1)) : Range((int)Math.Round(x), 0, w - 1);
    int ly = norm ? (int)Math.Round(Math.Max(0.0, Math.Min(1000.0, y)) / 1000.0 * Math.Max(0, ht - 1)) : Range((int)Math.Round(y), 0, ht - 1);
    screenPt = new Win32.POINT();
    screenPt.X = box.Left + lx;
    screenPt.Y = box.Top + ly;
    Win32.POINT cpt = screenPt;
    Win32.ScreenToClient(winH, ref cpt);
    IntPtr child = Win32.ChildWindowFromPointEx(winH, cpt, 3u); // CWP_SKIPINVISIBLE | CWP_SKIPDISABLED
    if (child != IntPtr.Zero && child != winH) {
      Proc owner = ProcOf(RealPid(child, ClassOf(child)));
      if (Banned(owner)) throw new Oops(NeverMsg);
      if (app.Pids.Contains(owner.Pid) || (owner.Path.Length > 0 && app.Exes.Contains(owner.Path))) {
        Win32.POINT childPt = screenPt;
        if (Win32.ScreenToClient(child, ref childPt)) {
          targetH = child; cx = childPt.X; cy = childPt.Y;
          return;
        }
      }
    }
    targetH = winH; cx = cpt.X; cy = cpt.Y;
  }
  static void BgMouseMsgs(string button, out uint downMsg, out uint upMsg, out uint dblMsg, out int wMask) {
    string b = (button ?? "left").Trim().ToLowerInvariant();
    if (b == "middle" || b == "mid") { downMsg = 0x0207u; upMsg = 0x0208u; dblMsg = 0x0209u; wMask = 0x0010; return; }
    if (b == "right") { downMsg = 0x0204u; upMsg = 0x0205u; dblMsg = 0x0206u; wMask = 0x0002; return; }
    downMsg = 0x0201u; upMsg = 0x0202u; dblMsg = 0x0203u; wMask = 0x0001;
  }
  static void BgClickXY(double x, double y, bool norm, int count, string button, int holdMs) {
    if (UserWins()) throw new Oops("user_wins");
    IntPtr targetH; int cx, cy; Win32.POINT sp;
    ResolveBgPoint(x, y, norm, out targetH, out cx, out cy, out sp);
    uint downMsg, upMsg, dblMsg; int wMask;
    BgMouseMsgs(button, out downMsg, out upMsg, out dblMsg, out wMask);
    int n = Range(count, 1, 2);
    int hold = Range(holdMs, 10, 2000);
    IntPtr lp = MakeLParam(cx, cy);
    Win32.PostMessage(targetH, 0x0200u, IntPtr.Zero, lp); // WM_MOUSEMOVE
    Pause(15);
    for (int i = 0; i < n; i++) {
      if (UserWins()) throw new Oops("user_wins");
      Win32.PostMessage(targetH, i == 0 ? downMsg : dblMsg, new IntPtr(wMask), lp);
      try { Pause(hold); }
      finally { Win32.PostMessage(targetH, upMsg, IntPtr.Zero, lp); }
      if (i + 1 < n) Pause(35);
    }
    Pause(20);
  }
  static void BgDragXY(double x1, double y1, double x2, double y2, bool norm, string button, int ms, int steps) {
    if (UserWins()) throw new Oops("user_wins");
    IntPtr h1, h2; int x1c, y1c, x2c, y2c; Win32.POINT sp1, sp2;
    ResolveBgPoint(x1, y1, norm, out h1, out x1c, out y1c, out sp1);
    ResolveBgPoint(x2, y2, norm, out h2, out x2c, out y2c, out sp2);
    if (h2 != h1) {
      Win32.POINT endPt = sp2;
      if (Win32.ScreenToClient(h1, ref endPt)) { x2c = endPt.X; y2c = endPt.Y; }
    }
    uint downMsg, upMsg, dblMsg; int wMask;
    BgMouseMsgs(button, out downMsg, out upMsg, out dblMsg, out wMask);
    int dur = Range(ms, 40, 5000);
    int n = Range(steps, 4, 60);
    int stepDelay = Math.Max(5, dur / n);
    bool yielded = false;
    IntPtr startLp = MakeLParam(x1c, y1c), endLp = MakeLParam(x2c, y2c), lastLp = startLp;
    Win32.PostMessage(h1, 0x0200u, IntPtr.Zero, startLp);
    Pause(20);
    Win32.PostMessage(h1, downMsg, new IntPtr(wMask), startLp);
    try {
      Pause(20);
      for (int i = 1; i <= n; i++) {
        if (UserWins()) { yielded = true; break; }
        int mx = x1c + (int)Math.Round((double)(x2c - x1c) * i / n);
        int my = y1c + (int)Math.Round((double)(y2c - y1c) * i / n);
        lastLp = MakeLParam(mx, my);
        Win32.PostMessage(h1, 0x0200u, new IntPtr(wMask), lastLp);
        Pause(stepDelay);
      }
      Pause(20);
    } finally {
      Win32.PostMessage(h1, upMsg, IntPtr.Zero, yielded ? lastLp : endLp);
    }
    if (yielded) throw new Oops("user_wins");
  }
  static void BgMoveXY(double x, double y, bool norm) {
    if (UserWins()) throw new Oops("user_wins");
    IntPtr targetH; int cx, cy; Win32.POINT sp;
    ResolveBgPoint(x, y, norm, out targetH, out cx, out cy, out sp);
    Win32.PostMessage(targetH, 0x0200u, IntPtr.Zero, MakeLParam(cx, cy));
    Pause(10);
  }
  static void BgKeys(string text) {
    List<Win> ws = Guard();
    Fair();
    if (UserWins()) throw new Oops("user_wins");
    Win front = FrontWindow(ws);
    if (InFront() && PasswordFocused()) throw new Oops(SecretMsg);
    string s = (text ?? "").Trim().ToLowerInvariant(), name;
    if (s == "+" || s.EndsWith("++")) { name = "+"; s = s.Substring(0, s.Length - 1).TrimEnd('+'); }
    else { int cut = s.LastIndexOf('+'); name = s.Substring(cut + 1).Trim(); s = cut < 0 ? "" : s.Substring(0, cut); }
    List<int> mods = new List<int>();
    foreach (string part in s.Split(new char[] { '+' }, StringSplitOptions.RemoveEmptyEntries)) {
      int vk = ModVk(part.Trim());
      if (vk == 0) throw new Oops("unknown key " + text);
      if (!mods.Contains(vk)) mods.Add(vk);
    }
    int key = ParseKeyName(name, mods);
    if (key == 0) throw new Oops("unknown key " + text);
    try {
      foreach (int m in mods) Win32.PostMessage(front.H, 0x0100u, new IntPtr(m), KeyLParam(m, false, false));
      Win32.PostMessage(front.H, 0x0100u, new IntPtr(key), KeyLParam(key, false, false));
      Pause(30);
      Win32.PostMessage(front.H, 0x0101u, new IntPtr(key), KeyLParam(key, true, true));
      Pause(30);
    } finally {
      for (int i = mods.Count - 1; i >= 0; i--) Win32.PostMessage(front.H, 0x0101u, new IntPtr(mods[i]), KeyLParam(mods[i], true, true));
    }
  }
  static void BgHoldKeys(string text, int ms) {
    List<Win> ws = Guard();
    Fair();
    if (UserWins()) throw new Oops("user_wins");
    Win front = FrontWindow(ws);
    if (InFront() && PasswordFocused()) throw new Oops(SecretMsg);
    string s = (text ?? "").Trim().ToLowerInvariant();
    if (s.Length == 0) throw new Oops("no key given");
    List<int> vks = new List<int>();
    foreach (string raw in s.Split(new char[] { '+' }, StringSplitOptions.RemoveEmptyEntries)) {
      string part = raw.Trim();
      int vk = ModVk(part);
      if (vk == 0) vk = ParseKeyName(part, vks);
      if (vk == 0) throw new Oops("unknown key " + text);
      if (!vks.Contains(vk)) vks.Add(vk);
    }
    if (vks.Count == 0) throw new Oops("unknown key " + text);
    int hold = Range(ms, 20, 5000);
    bool yielded = false;
    try {
      foreach (int vk in vks) Win32.PostMessage(front.H, 0x0100u, new IntPtr(vk), KeyLParam(vk, false, false));
      Stopwatch clock = Stopwatch.StartNew();
      while (clock.ElapsedMilliseconds < hold) {
        if (UserWins()) { yielded = true; break; }
        long left = hold - clock.ElapsedMilliseconds;
        Pause((int)Math.Min(40L, Math.Max(1L, left)));
        if (clock.ElapsedMilliseconds < hold)
          foreach (int vk in vks) Win32.PostMessage(front.H, 0x0100u, new IntPtr(vk), KeyLParam(vk, false, true));
      }
    } finally {
      for (int i = vks.Count - 1; i >= 0; i--) Win32.PostMessage(front.H, 0x0101u, new IntPtr(vks[i]), KeyLParam(vks[i], true, true));
    }
    if (yielded) throw new Oops("user_wins");
  }
  static void ClickXY(double x, double y, bool norm, int count, string button, int holdMs, bool restore) {
    Guard();
    CheckUserWins();
    ToFront();
    IntPtr winH; Win32.RECT box;
    Win32.POINT at = ResolveWindowPoint(x, y, norm, out winH, out box);
    uint down, up;
    MouseFlags(button, out down, out up);
    int n = Range(count, 1, 2);
    int hold = Range(holdMs, 10, 2000);
    Win32.POINT was = new Win32.POINT(); bool have = restore && Win32.GetCursorPos(out was);
    try {
      MoveCursorOwn(at.X, at.Y);
      Pause(20);
      for (int i = 0; i < n; i++) {
        CheckUserWins();
        List<Win32.INPUT> d = new List<Win32.INPUT>(); d.Add(Mouse(down));
        Send(d);
        try { Pause(hold); }
        finally {
          List<Win32.INPUT> u = new List<Win32.INPUT>(); u.Add(Mouse(up));
          try { SendAny(u); } catch (Oops) { }
        }
        if (i + 1 < n) Pause(35);
      }
      Pause(25);
    } finally {
      ownCursor = false;
      if (have) Win32.SetCursorPos(was.X, was.Y);
    }
  }
  static void DragXY(double x1, double y1, double x2, double y2, bool norm, string button, int ms, int steps) {
    Guard();
    CheckUserWins();
    ToFront();
    IntPtr h1, h2; Win32.RECT b1, b2;
    Win32.POINT p1 = ResolveWindowPoint(x1, y1, norm, out h1, out b1);
    Win32.POINT p2 = ResolveWindowPoint(x2, y2, norm, out h2, out b2);
    if (h1 != h2) throw new Oops("stale");
    uint down, up;
    MouseFlags(button, out down, out up);
    int dur = Range(ms, 40, 5000);
    int n = Range(steps, 4, 60);
    int stepDelay = Math.Max(5, dur / n);
    bool yielded = false;
    Win32.POINT was = new Win32.POINT(); bool have = Win32.GetCursorPos(out was);
    try {
      MoveCursorOwn(p1.X, p1.Y);
      Pause(30);
      List<Win32.INPUT> d = new List<Win32.INPUT>(); d.Add(Mouse(down));
      Send(d);
      try {
        Pause(30);
        for (int i = 1; i <= n; i++) {
          if (!InFront()) break;
          if (UserWins()) { yielded = true; break; }
          int cx = p1.X + (int)Math.Round((double)(p2.X - p1.X) * i / n);
          int cy = p1.Y + (int)Math.Round((double)(p2.Y - p1.Y) * i / n);
          MoveCursorOwn(cx, cy);
          Pause(stepDelay);
        }
        Pause(30);
      } finally {
        List<Win32.INPUT> u = new List<Win32.INPUT>(); u.Add(Mouse(up));
        try { SendAny(u); } catch (Oops) { }
      }
    } finally {
      ownCursor = false;
      if (have && !yielded) Win32.SetCursorPos(was.X, was.Y);
    }
    if (yielded) throw new Oops("user_wins");
  }
  static void MoveXY(double x, double y, bool norm) {
    Guard();
    Fair();
    CheckUserWins();
    ToFront();
    IntPtr winH; Win32.RECT box;
    Win32.POINT at = ResolveWindowPoint(x, y, norm, out winH, out box);
    try {
      MoveCursorOwn(at.X, at.Y);
      Pause(15);
    } finally {
      ownCursor = false;
    }
  }
  static void MoveRel(int dx, int dy, int steps, int ms) {
    Guard();
    CheckUserWins();
    ToFront();
    int tx = Range(dx, -5000, 5000);
    int ty = Range(dy, -5000, 5000);
    int n = Range(steps, 1, 60);
    int dur = Range(ms, 0, 3000);
    int stepDelay = n > 0 ? dur / n : 0;
    int sx = 0, sy = 0;
    for (int i = 1; i <= n; i++) {
      if (!InFront()) break;
      CheckUserWins();
      int nx = (int)Math.Round((double)tx * i / n);
      int ny = (int)Math.Round((double)ty * i / n);
      List<Win32.INPUT> l = new List<Win32.INPUT>(); l.Add(MouseMoveRel(nx - sx, ny - sy));
      Send(l);
      sx = nx; sy = ny;
      if (stepDelay > 0) Pause(stepDelay);
    }
  }
  /// A real click at a point on screen; the pointer goes back afterwards.
  static void MouseClick(int x, int y, int count, bool right) {
    bool swapped = Win32.GetSystemMetrics(23) != 0;
    uint down = right != swapped ? 0x0008u : 0x0002u, up = right != swapped ? 0x0010u : 0x0004u;
    Win32.POINT was; bool have = Win32.GetCursorPos(out was);
    try {
      Win32.SetCursorPos(x, y);
      for (int i = 0; i < count; i++) {
        List<Win32.INPUT> one = new List<Win32.INPUT>(); one.Add(Mouse(down)); one.Add(Mouse(up));
        Send(one); Pause(30);
      }
      Pause(30);
    } finally { if (have) Win32.SetCursorPos(was.X, was.Y); }
  }
  static string Describe(AutomationElement fetched) {
    Info i = Read(fetched);
    return i.Role + " \"" + i.Label + "\"";
  }
  static string Press(Node n, bool climb) {
    if (n.Role == "Window") {
      object h = Prop(n.E, AutomationElement.NativeWindowHandleProperty);
      if (h is int && (int)h != 0) Win32.SetWindowPos(new IntPtr((int)h), IntPtr.Zero, 0, 0, 0, 0, 0x0013); // to the top, without activating
      return "raised";
    }
    string done = Act(n.E);
    if (done != null) return done;
    if (n.Role == "TextField" || n.Role == "TextArea" || n.Role == "ComboBox") { Focus(n.E); return "focused"; }
    // Text and pictures are often inside the thing that can be pressed. The caller must approve that thing by its own name.
    AutomationElement up = n.E;
    for (int i = 0; i < 5; i++) {
      try { up = TreeWalker.ControlViewWalker.GetParent(up); } catch (Exception) { up = null; }
      AutomationElement f = up == null ? null : Fetch(up);
      if (f == null) break;
      ControlType t = Prop(f, AutomationElement.ControlTypeProperty) as ControlType;
      if (t == ControlType.Window || t == ControlType.Document || t == ControlType.Pane) break;
      if (Pressable(f)) {
        if (!climb) throw new Oops("inside", Describe(f));
        done = Act(f);
        if (done != null) return done;
      }
      up = f;
    }
    Click(n.E, 1, false);
    return "clicked";
  }
  static bool SameText(string a, string b) { return (a ?? "").Replace("\r\n", "\n").Replace('\r', '\n') == (b ?? "").Replace("\r\n", "\n").Replace('\r', '\n'); }
  static string Current(ValuePattern v) { try { return v.Current.Value ?? ""; } catch (Exception) { return ""; } }
  /// Classic edit boxes have no ValuePattern, but they take text by window message, in the background and with undo.
  static IntPtr ClassicEdit(AutomationElement e) {
    object h = Prop(e, AutomationElement.NativeWindowHandleProperty);
    if (!(h is int) || (int)h == 0) return IntPtr.Zero;
    IntPtr w = new IntPtr((int)h); string cls = ClassOf(w).ToLowerInvariant(); int style = Win32.GetWindowLong(w, -16);
    if (cls != "edit" && !cls.StartsWith("richedit")) return IntPtr.Zero;
    if ((style & 0x20) != 0) throw new Oops(PasswordMsg);
    return (style & 0x800) != 0 ? IntPtr.Zero : w; // read-only
  }
  static string EditText(AutomationElement e) {
    try { return ((TextPattern)e.GetCurrentPattern(TextPattern.Pattern)).DocumentRange.GetText(-1) ?? ""; } catch (Exception) { return null; }
  }
  static bool Replace(IntPtr edit, string text, bool all) {
    IntPtr r;
    if (all && Win32.SendMessageTimeoutInt(edit, 0x00B1, IntPtr.Zero, new IntPtr(-1), 2, 2000, out r) == IntPtr.Zero) return false; // EM_SETSEL
    return Win32.SendMessageTimeout(edit, 0x00C2, new IntPtr(1), text.Replace("\r\n", "\n").Replace("\n", "\r\n"), 2, 2000, out r) != IntPtr.Zero; // EM_REPLACESEL
  }
  static void Set(Node n, string text) {
    if (Is(n.E, AutomationElement.IsPasswordProperty)) throw new Oops(PasswordMsg);
    const string cannot = "its value cannot be set; press it, then use type";
    ValuePattern v = Pattern<ValuePattern>(n.E, ValuePattern.Pattern);
    if (v != null) {
      if (v.Current.IsReadOnly) throw new Oops(cannot);
      Do(delegate() { v.SetValue(text); });
      for (int i = 0; i < 10; i++) { if (SameText(Current(v), text)) return; Pause(30); }
      throw new Oops("the value did not change; press it, then use type");
    }
    IntPtr edit = ClassicEdit(n.E);
    if (edit != IntPtr.Zero) {
      if (Replace(edit, text, true))
        for (int i = 0; i < 10; i++) { string now = EditText(n.E); if (now != null && SameText(now.TrimEnd('\r', '\n'), text.TrimEnd('\r', '\n'))) return; Pause(30); }
      throw new Oops("the value did not change; press it, then use type");
    }
    RangeValuePattern range = Pattern<RangeValuePattern>(n.E, RangeValuePattern.Pattern);
    double want;
    if (range == null || range.Current.IsReadOnly || !double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out want)) throw new Oops(cannot);
    if (want < range.Current.Minimum || want > range.Current.Maximum) throw new Oops("the value must be between " + range.Current.Minimum.ToString(CultureInfo.InvariantCulture) + " and " + range.Current.Maximum.ToString(CultureInfo.InvariantCulture));
    Do(delegate() { range.SetValue(want); });
    Pause(30);
    if (Math.Abs(range.Current.Value - want) > Math.Max(0.001, range.Current.SmallChange)) throw new Oops("the value did not change; press it, then use type");
  }
  /// Classic edit boxes insert at the cursor. ValuePattern cannot, so there only an empty field is filled. False means nothing was changed.
  static bool Insert(Node n, string text) {
    if (Is(n.E, AutomationElement.IsPasswordProperty)) throw new Oops(PasswordMsg);
    if (n.Role != "TextField" && n.Role != "TextArea" && n.Role != "ComboBox") return false;
    IntPtr edit = ClassicEdit(n.E);
    if (edit != IntPtr.Zero) {
      string old = EditText(n.E);
      if (old != null && Replace(edit, text, false))
        for (int i = 0; i < 10; i++) { string now = EditText(n.E); if (now != null && now != old) return true; Pause(30); }
      if (EditText(n.E) == old) return false;
      throw new Oops("only part of the text arrived; look at the field");
    }
    ValuePattern v = Pattern<ValuePattern>(n.E, ValuePattern.Pattern);
    if (v == null || v.Current.IsReadOnly || Current(v).Length > 0) return false;
    try { Do(delegate() { v.SetValue(text); }); } catch (Oops) { if (Current(v).Length == 0) return false; throw; }
    for (int i = 0; i < 10; i++) { if (SameText(Current(v), text)) return true; Pause(30); }
    if (Current(v).Length > 0) throw new Oops("only part of the text arrived; look at the field");
    return false;
  }

  static bool PasswordFocused() {
    try { return AutomationElement.FocusedElement.Current.IsPassword; } catch (Exception) { return false; }
  }
  const string SecretMsg = "a password field is active; the user must type it";
  static void MustBeTyping(int done, int all) {
    if (!InFront()) throw new Oops("another window came to the front; stopped after " + done + " of " + all + " characters");
    if (PasswordFocused()) throw new Oops(SecretMsg);
  }
  static void TypeText(string text) {
    ToFront();
    text = text.Replace("\r\n", "\n").Replace('\r', '\n');
    MustBeTyping(0, text.Length);
    for (int i = 0; i < text.Length; i++) {
      char c = text[i];
      if (i % 4 == 0 && !char.IsLowSurrogate(c)) MustBeTyping(i, text.Length);
      if (c == '\n' || c == '\t') {
        MustBeTyping(i, text.Length); Tap(c == '\n' ? 0x0D : 0x09); Pause(40);
        if (i + 1 < text.Length) MustBeTyping(i + 1, text.Length); // the focus may have moved, perhaps to a password field
      } else {
        List<Win32.INPUT> l = new List<Win32.INPUT>(); l.Add(Key(0, c, 4)); l.Add(Key(0, c, 6)); Send(l);
        Pause(4);
      }
    }
  }
  static int ModVk(string m) {
    return m == "cmd" || m == "command" || m == "ctrl" || m == "control" ? 0x11 : m == "alt" || m == "option" || m == "opt" ? 0x12 : m == "shift" ? 0x10 : m == "win" ? 0x5B : 0;
  }
  static int ParseKeyName(string name, List<int> mods) {
    string[] names = { "enter", "return", "esc", "escape", "tab", "space", "backspace", "delete", "del", "forwarddelete", "insert", "home", "end", "pageup", "pgup", "pagedown", "pgdn", "left", "up", "right", "down", "arrowleft", "arrowup", "arrowright", "arrowdown" };
    int[] codes = { 0x0D, 0x0D, 0x1B, 0x1B, 0x09, 0x20, 0x08, 0x2E, 0x2E, 0x2E, 0x2D, 0x24, 0x23, 0x21, 0x21, 0x22, 0x22, 0x25, 0x26, 0x27, 0x28, 0x25, 0x26, 0x27, 0x28 };
    int at = Array.IndexOf(names, name), key = at >= 0 ? codes[at] : 0, fn;
    if (key == 0 && name.Length > 1 && name[0] == 'f' && int.TryParse(name.Substring(1), out fn) && fn >= 1 && fn <= 24) key = 0x6F + fn;
    if (key == 0 && name.Length == 1) {
      char c = name[0];
      if ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')) key = char.ToUpperInvariant(c);
      else {
        short scan = Win32.VkKeyScan(c);
        if (scan != -1) { key = scan & 0xFF; if (mods != null && (scan & 0x100) != 0 && !mods.Contains(0x10)) mods.Add(0x10); }
      }
    }
    return key;
  }
  static void Keys(string text, bool scan) {
    Guard();
    string s = (text ?? "").Trim().ToLowerInvariant(), name;
    if (s == "+" || s.EndsWith("++")) { name = "+"; s = s.Substring(0, s.Length - 1).TrimEnd('+'); }
    else { int cut = s.LastIndexOf('+'); name = s.Substring(cut + 1).Trim(); s = cut < 0 ? "" : s.Substring(0, cut); }
    List<int> mods = new List<int>();
    foreach (string part in s.Split(new char[] { '+' }, StringSplitOptions.RemoveEmptyEntries)) {
      int vk = ModVk(part.Trim());
      if (vk == 0) throw new Oops("unknown key " + text);
      if (!mods.Contains(vk)) mods.Add(vk);
    }
    bool printable = name == "space" || name.Length == 1;
    int key = ParseKeyName(name, mods);
    if (key == 0) throw new Oops("unknown key " + text);
    ToFront();
    bool command = mods.Contains(0x11) || mods.Contains(0x12) || mods.Contains(0x5B);
    if (((printable && !command) || (mods.Contains(0x11) && name == "v")) && PasswordFocused()) throw new Oops(SecretMsg);
    try {
      foreach (int m in mods) { List<Win32.INPUT> l = new List<Win32.INPUT>(); l.Add(MakeKey(m, false, scan)); Send(l); }
      List<Win32.INPUT> tap = new List<Win32.INPUT>();
      tap.Add(MakeKey(key, false, scan));
      if (scan) { Send(tap); Pause(35); List<Win32.INPUT> rel = new List<Win32.INPUT>(); rel.Add(MakeKey(key, true, true)); SendAny(rel); }
      else { tap.Add(MakeKey(key, true, false)); Send(tap); }
      Pause(50);
    } finally {
      for (int i = mods.Count - 1; i >= 0; i--) {
        try { List<Win32.INPUT> l = new List<Win32.INPUT>(); l.Add(MakeKey(mods[i], true, scan)); SendAny(l); } catch (Oops) { }
      }
    }
  }
  static void HoldKeys(string text, int ms, bool scan) {
    Guard();
    string s = (text ?? "").Trim().ToLowerInvariant();
    if (s.Length == 0) throw new Oops("no key given");
    List<int> vks = new List<int>();
    foreach (string raw in s.Split(new char[] { '+' }, StringSplitOptions.RemoveEmptyEntries)) {
      string part = raw.Trim();
      int vk = ModVk(part);
      if (vk == 0) vk = ParseKeyName(part, vks);
      if (vk == 0) throw new Oops("unknown key " + text);
      if (!vks.Contains(vk)) vks.Add(vk);
    }
    if (vks.Count == 0) throw new Oops("unknown key " + text);
    int hold = Range(ms, 20, 5000);
    CheckUserWins();
    ToFront();
    if (PasswordFocused()) throw new Oops(SecretMsg);
    List<int> pressed = new List<int>();
    bool yielded = false;
    try {
      foreach (int vk in vks) {
        List<Win32.INPUT> l = new List<Win32.INPUT>(); l.Add(MakeKey(vk, false, scan));
        Send(l);
        pressed.Add(vk);
      }
      Stopwatch clock = Stopwatch.StartNew();
      while (clock.ElapsedMilliseconds < hold) {
        if (!InFront()) break;
        if (UserWins()) { yielded = true; break; }
        long left = hold - clock.ElapsedMilliseconds;
        Pause((int)Math.Min(40L, Math.Max(1L, left)));
      }
    } finally {
      for (int i = pressed.Count - 1; i >= 0; i--) {
        try { List<Win32.INPUT> l = new List<Win32.INPUT>(); l.Add(MakeKey(pressed[i], true, scan)); SendAny(l); } catch (Oops) { }
      }
    }
    if (yielded) throw new Oops("user_wins");
  }

  // ---------- menus and scrolling ----------
  /// Elements of the app's windows, nearest first, without going into pages and long lists.
  static List<AutomationElement> Shallow(int maxDepth, int max) {
    List<AutomationElement> found = new List<AutomationElement>();
    List<int> depths = new List<int>();
    foreach (Win w in AppWindows()) { AutomationElement e = FromWindow(w.H); if (e != null) { found.Add(e); depths.Add(0); } }
    Stopwatch clock = Stopwatch.StartNew();
    for (int i = 0; i < found.Count && i < max && clock.ElapsedMilliseconds < 5000; i++) {
      AutomationElement f = Fetch(found[i]);
      if (f == null) continue;
      found[i] = f;
      ControlType t = Prop(f, AutomationElement.ControlTypeProperty) as ControlType;
      if (depths[i] >= maxDepth || t == ControlType.List || t == ControlType.Tree || t == ControlType.Table || t == ControlType.DataGrid) continue;
      foreach (AutomationElement k in Kids(f)) { found.Add(k); depths.Add(depths[i] + 1); }
    }
    return found;
  }
  static MenuEntry ToMenuEntry(AutomationElement fetched) {
    MenuEntry m = new MenuEntry(); m.E = fetched; m.I = Read(fetched);
    try { List<string> id = new List<string>(); foreach (int x in fetched.GetRuntimeId()) id.Add(x.ToString()); m.Key = string.Join(".", id.ToArray()); }
    catch (Exception) { m.Key = m.I.Label; }
    return m;
  }
  static List<MenuEntry> MenuItems() {
    List<MenuEntry> list = new List<MenuEntry>();
    HashSet<string> seen = new HashSet<string>(); // an open menu is reached both as a window and through its owner
    foreach (AutomationElement e in Shallow(12, 900)) {
      if (Prop(e, AutomationElement.ControlTypeProperty) as ControlType != ControlType.MenuItem) continue;
      MenuEntry m = ToMenuEntry(e);
      if (seen.Add(m.I.Label + "|" + Convert.ToString(Prop(e, AutomationElement.BoundingRectangleProperty), CultureInfo.InvariantCulture))) list.Add(m);
    }
    return list;
  }
  static List<MenuEntry> MenuBarItems() {
    List<MenuEntry> list = new List<MenuEntry>();
    foreach (AutomationElement e in Shallow(8, 600)) {
      if (Prop(e, AutomationElement.ControlTypeProperty) as ControlType != ControlType.MenuBar || SystemMenu(Read(e))) continue;
      AutomationElement f = Fetch(e);
      if (f == null) continue;
      foreach (AutomationElement k in Kids(f))
        if (Prop(k, AutomationElement.ControlTypeProperty) as ControlType == ControlType.MenuItem) list.Add(ToMenuEntry(k));
    }
    return list;
  }
  static string Plain(string s) { return s.ToLowerInvariant().Replace("...", "").Replace("…", "").Trim(); }
  static string MenuName(string s) { int tab = s.IndexOf('\t'); return Clean(tab < 0 ? s : s.Substring(0, tab), 50); }
  static bool HasSubmenu(AutomationElement e) {
    ExpandCollapsePattern x = Pattern<ExpandCollapsePattern>(e, ExpandCollapsePattern.Pattern);
    try { return x != null && x.Current.ExpandCollapseState != ExpandCollapseState.LeafNode; } catch (Exception) { return false; }
  }
  static List<MenuEntry> OpenSubmenu(AutomationElement e) {
    HashSet<string> before = new HashSet<string>();
    foreach (MenuEntry m in MenuItems()) before.Add(m.Key);
    ExpandCollapsePattern x = Pattern<ExpandCollapsePattern>(e, ExpandCollapsePattern.Pattern);
    if (x != null) Do(delegate() { x.Expand(); });
    else if (Act(e) == null) return new List<MenuEntry>();
    Stopwatch clock = Stopwatch.StartNew();
    List<MenuEntry> added = new List<MenuEntry>();
    while (added.Count == 0 && clock.ElapsedMilliseconds < 900) {
      Pause(60);
      added = MenuItems().FindAll(delegate(MenuEntry m) { return !before.Contains(m.Key); });
    }
    return added;
  }
  static void CloseMenus(List<AutomationElement> opened) {
    for (int i = opened.Count - 1; i >= 0; i--) {
      ExpandCollapsePattern x = Pattern<ExpandCollapsePattern>(opened[i], ExpandCollapsePattern.Pattern);
      if (x != null) { try { Do(delegate() { x.Collapse(); }); } catch (Oops) { } }
    }
    Pause(60);
    List<Win> ws = AppWindows();
    if (opened.Count == 0 || !ws.Exists(delegate(Win w) { return w.Menu; })) return;
    if (InFront()) Tap(0x1B);
    else foreach (Win w in ws) if (IsAppWindow(w)) Win32.PostMessage(w.H, 0x001F, IntPtr.Zero, IntPtr.Zero); // WM_CANCELMODE
  }
  static string Menu(List<string> path) {
    Guard();
    if (path.Count == 0) throw new Oops("no menu path");
    List<MenuEntry> level = MenuBarItems();
    List<AutomationElement> opened = new List<AutomationElement>();
    bool chosen = false;
    try {
      for (int i = 0; i < path.Count; i++) {
        string p = Plain(path[i]);
        MenuEntry m = level.Find(delegate(MenuEntry x) { return Plain(MenuName(x.I.Label)) == p; });
        if (m == null) {
          List<string> have = new List<string>();
          foreach (MenuEntry x in level) if (x.I.Label.Length > 0) have.Add(MenuName(x.I.Label));
          throw new Oops("no \"" + path[i] + "\"; there is: " + string.Join(", ", have.ToArray()));
        }
        if (!m.I.Enabled) throw new Oops("that menu item is disabled");
        bool last = i == path.Count - 1, sub = HasSubmenu(m.E);
        if (last && !sub) {
          if (Act(m.E) == null) throw new Oops("the menu item did not respond");
          chosen = true;
          return "chosen";
        }
        List<MenuEntry> next = OpenSubmenu(m.E);
        if (next.Count == 0 && !InFront()) { ToFront(); next = OpenSubmenu(m.E); } // some menus open only in front
        opened.Add(m.E);
        if (next.Count == 0) throw new Oops("the menu did not open");
        if (last) {
          List<string> inside = new List<string>();
          foreach (MenuEntry x in next) if (x.I.Label.Length > 0) inside.Add(MenuName(x.I.Label) + (x.I.Enabled ? "" : " (disabled)"));
          return "it contains: " + string.Join(", ", inside.ToArray());
        }
        level = next;
      }
      throw new Oops("no menu path");
    } finally { if (!chosen) CloseMenus(opened); }
  }
  static string Scroll(string dir, Node at) {
    List<Win> ws = Guard();
    bool vertical = dir == "up" || dir == "down";
    if (!vertical && dir != "left" && dir != "right") throw new Oops("unknown direction");
    List<AutomationElement> areas = new List<AutomationElement>();
    if (at != null) {
      AutomationElement e = at.E;
      for (int i = 0; e != null && i < 40; i++) {
        if (Pattern<ScrollPattern>(e, ScrollPattern.Pattern) != null) areas.Add(e);
        try { e = TreeWalker.ControlViewWalker.GetParent(e); } catch (Exception) { e = null; }
        if (e == AutomationElement.RootElement) break;
      }
    } else {
      // Lists and pages are not entered by Shallow, but they are found by it.
      List<KeyValuePair<double, AutomationElement>> sized = new List<KeyValuePair<double, AutomationElement>>();
      foreach (AutomationElement e in Shallow(30, 1500)) {
        if (!Is(e, AutomationElement.IsScrollPatternAvailableProperty)) continue;
        object r = Prop(e, AutomationElement.BoundingRectangleProperty);
        if (r is Rect && !((Rect)r).IsEmpty) sized.Add(new KeyValuePair<double, AutomationElement>(((Rect)r).Width * ((Rect)r).Height, e));
      }
      sized.Sort(delegate(KeyValuePair<double, AutomationElement> a, KeyValuePair<double, AutomationElement> b) { return b.Key.CompareTo(a.Key); });
      foreach (KeyValuePair<double, AutomationElement> x in sized) areas.Add(x.Value);
    }
    int tried = 0;
    foreach (AutomationElement e in areas) {
      ScrollPattern s = Pattern<ScrollPattern>(e, ScrollPattern.Pattern);
      try {
        if (s == null || !(vertical ? s.Current.VerticallyScrollable : s.Current.HorizontallyScrollable)) continue;
        double was = vertical ? s.Current.VerticalScrollPercent : s.Current.HorizontalScrollPercent;
        ScrollAmount step = dir == "down" || dir == "right" ? ScrollAmount.LargeIncrement : ScrollAmount.LargeDecrement;
        Do(delegate() { s.Scroll(vertical ? ScrollAmount.NoAmount : step, vertical ? step : ScrollAmount.NoAmount); });
        Pause(80);
        if (Math.Abs((vertical ? s.Current.VerticalScrollPercent : s.Current.HorizontalScrollPercent) - was) > 0.001) return "scrolled";
      } catch (Exception) { }
      if (++tried >= 4) break;
    }
    throw new Oops("nothing scrolls that way; try key " + (dir == "up" ? "pageup" : "pagedown"));
  }

  // ---------- seeing ----------
  static Win32.RECT Visible(IntPtr h) {
    Win32.RECT r = new Win32.RECT(); bool have = false;
    try { have = Win32.DwmGetWindowAttribute(h, 9, out r, 16) == 0; } catch (DllNotFoundException) { } catch (EntryPointNotFoundException) { }
    if ((!have || r.Right <= r.Left || r.Bottom <= r.Top) && !Win32.GetWindowRect(h, out r)) throw new Oops(NoCaptureMsg);
    return r;
  }
  /// The window that look and front treat as the front one; a dialog stands before its owner.
  static Win FrontWindow(List<Win> ws) {
    Win main = ws.Find(delegate(Win w) { return IsAppWindow(w) && !Win32.IsIconic(w.H); }) ?? ws.Find(delegate(Win w) { return !w.Menu && !Win32.IsIconic(w.H); });
    if (main == null) throw new Oops(NoCaptureMsg);
    IntPtr popup = Win32.GetLastActivePopup(main.H);
    return ws.Find(delegate(Win w) { return !w.Menu && w.H == popup && !Win32.IsIconic(w.H); }) ?? main;
  }
  /// A part of a bitmap as BGRA bytes, fully opaque: PrintWindow may leave the alpha channel empty.
  static byte[] Pixels(Draw.Bitmap b, int x, int y, int w, int h) {
    byte[] pix = new byte[w * h * 4];
    Draw.Imaging.BitmapData d = b.LockBits(new Draw.Rectangle(x, y, w, h), Draw.Imaging.ImageLockMode.ReadOnly, Draw.Imaging.PixelFormat.Format32bppArgb);
    try { for (int row = 0; row < h; row++) Marshal.Copy(new IntPtr(d.Scan0.ToInt64() + (long)row * d.Stride), pix, row * w * 4, w * 4); }
    finally { b.UnlockBits(d); }
    for (int i = 3; i < pix.Length; i += 4) pix[i] = 255;
    return pix;
  }
  static Draw.Bitmap ToBitmap(byte[] pix, int w, int h) {
    Draw.Bitmap b = new Draw.Bitmap(w, h, Draw.Imaging.PixelFormat.Format32bppArgb);
    Draw.Imaging.BitmapData d = b.LockBits(new Draw.Rectangle(0, 0, w, h), Draw.Imaging.ImageLockMode.WriteOnly, Draw.Imaging.PixelFormat.Format32bppArgb);
    try { for (int row = 0; row < h; row++) Marshal.Copy(pix, row * w * 4, new IntPtr(d.Scan0.ToInt64() + (long)row * d.Stride), w * 4); }
    finally { b.UnlockBits(d); }
    return b;
  }
  static Draw.Bitmap Resize(Draw.Bitmap from, int w, int h) {
    Draw.Bitmap to = new Draw.Bitmap(w, h, Draw.Imaging.PixelFormat.Format32bppArgb);
    using (Draw.Graphics g = Draw.Graphics.FromImage(to)) {
      g.InterpolationMode = Draw.Drawing2D.InterpolationMode.HighQualityBicubic;
      g.PixelOffsetMode = Draw.Drawing2D.PixelOffsetMode.HighQuality;
      g.DrawImage(from, new Draw.Rectangle(0, 0, w, h));
    }
    return to;
  }
  static bool Flat(byte[] pix) {
    for (int i = 4; i < pix.Length; i += 4) if (pix[i] != pix[0] || pix[i + 1] != pix[1] || pix[i + 2] != pix[2]) return false;
    return true;
  }
  /// An old program that Windows enlarges: PrintWindow would give its small original, so places would not match.
  static bool Enlarged(IntPtr h) {
    try { uint x, y; return Win32.GetDpiForMonitor(Win32.MonitorFromWindow(h, 2), 0, out x, out y) == 0 && Win32.GetDpiForWindow(h) < x; }
    catch (DllNotFoundException) { return false; } catch (EntryPointNotFoundException) { return false; }
  }
  /// The visible frame of one window, in memory only. PrintWindow also works when it is covered.
  static Shot Capture(IntPtr h) {
    Win32.RECT all;
    if (Win32.IsIconic(h) || Win32.IsHungAppWindow(h) || !Win32.GetWindowRect(h, out all)) throw new Oops(NoCaptureMsg);
    Shot s = new Shot(); s.H = h; s.Box = Visible(h);
    s.W = s.Box.Right - s.Box.Left; s.Ht = s.Box.Bottom - s.Box.Top;
    int ww = all.Right - all.Left, wh = all.Bottom - all.Top;
    if (s.W <= 1 || s.Ht <= 1 || ww <= 1 || wh <= 1) throw new Oops(NoCaptureMsg);
    using (Draw.Bitmap b = new Draw.Bitmap(ww, wh, Draw.Imaging.PixelFormat.Format32bppArgb)) {
      bool ok;
      using (Draw.Graphics g = Draw.Graphics.FromImage(b)) {
        IntPtr dc = g.GetHdc();
        try { ok = Win32.PrintWindow(h, dc, 2); } finally { g.ReleaseHdc(dc); } // 2: PW_RENDERFULLCONTENT
      }
      // The window rect includes invisible resize borders; cut down to the visible frame.
      int x = Math.Max(0, s.Box.Left - all.Left), y = Math.Max(0, s.Box.Top - all.Top);
      if (ok && !Enlarged(h) && x + s.W <= ww && y + s.Ht <= wh) s.Pix = Pixels(b, x, y, s.W, s.Ht);
    }
    if (s.Pix != null && !Flat(s.Pix)) return s;
    if (Win32.GetForegroundWindow() != h) throw new Oops(NoCaptureMsg); // the screen would show some other window
    try {
      using (Draw.Bitmap b = new Draw.Bitmap(s.W, s.Ht, Draw.Imaging.PixelFormat.Format32bppArgb)) {
        using (Draw.Graphics g = Draw.Graphics.FromImage(b)) g.CopyFromScreen(s.Box.Left, s.Box.Top, 0, 0, new Draw.Size(s.W, s.Ht));
        s.Pix = Pixels(b, 0, 0, s.W, s.Ht);
      }
    } catch (System.ComponentModel.Win32Exception) { throw new Oops(NoCaptureMsg); }
    return s;
  }
  static bool Cjk(char c) { return (c >= '\u2e80' && c <= '\u9fff') || (c >= '\uf900' && c <= '\ufaff') || (c >= '\uff00' && c <= '\uff60'); } // not Hangul: Korean has real spaces
#if OCR
  /// The recognizer of the user's languages, else any that is installed; null when there is none.
  static Windows.Media.Ocr.OcrEngine Engine() {
    Windows.Media.Ocr.OcrEngine engine = Windows.Media.Ocr.OcrEngine.TryCreateFromUserProfileLanguages();
    if (engine == null)
      foreach (Windows.Globalization.Language language in Windows.Media.Ocr.OcrEngine.AvailableRecognizerLanguages) { engine = Windows.Media.Ocr.OcrEngine.TryCreateFromLanguage(language); break; }
    return engine;
  }
  // AsTask, AsBuffer and AsStream need a file that only the Windows SDK has, so these three do their work with what every Windows has.
  static T Wait<T>(Windows.Foundation.IAsyncOperation<T> work) {
    for (Stopwatch clock = Stopwatch.StartNew(); work.Status == Windows.Foundation.AsyncStatus.Started; ) { if (clock.ElapsedMilliseconds > 30000) { work.Cancel(); throw new Oops("Windows did not answer"); } Thread.Sleep(2); }
    return work.GetResults(); // throws the error if there was one
  }
  static Windows.Storage.Streams.IBuffer ToBuffer(byte[] bytes) { Windows.Storage.Streams.DataWriter w = new Windows.Storage.Streams.DataWriter(); w.WriteBytes(bytes); return w.DetachBuffer(); }
  static byte[] ReadAll(Windows.Storage.Streams.IRandomAccessStream s) {
    Windows.Storage.Streams.DataReader reader = new Windows.Storage.Streams.DataReader(s.GetInputStreamAt(0));
    uint n = Wait<uint>(reader.LoadAsync((uint)s.Size)); byte[] bytes = new byte[n]; reader.ReadBytes(bytes); return bytes;
  }
  class Film { public Windows.Media.Editing.MediaComposition Scenes; public double Seconds; public int W, H; }
  static readonly Dictionary<string, Film> films = new Dictionary<string, Film>(StringComparer.OrdinalIgnoreCase);
  static Film OpenFilm(string path) {
    Film f;
    if (films.TryGetValue(path, out f)) return f;
    if (!File.Exists(path)) throw new Oops("no such file");
    try {
      Windows.Storage.StorageFile file = Wait<Windows.Storage.StorageFile>(Windows.Storage.StorageFile.GetFileFromPathAsync(Path.GetFullPath(path)));
      Windows.Media.Editing.MediaClip clip = Wait<Windows.Media.Editing.MediaClip>(Windows.Media.Editing.MediaClip.CreateFromFileAsync(file));
      f = new Film(); f.Scenes = new Windows.Media.Editing.MediaComposition(); f.Scenes.Clips.Add(clip); f.Seconds = clip.OriginalDuration.TotalSeconds;
      Windows.Media.MediaProperties.VideoEncodingProperties size = clip.GetVideoEncodingProperties();
      double k = Math.Min(1.0, 1920.0 / Math.Max(1u, Math.Max(size.Width, size.Height)));
      f.W = (int)(size.Width * k); f.H = (int)(size.Height * k);
    } catch (Exception e) { throw new Oops("this computer cannot open this video: " + Clean(e.GetBaseException().Message, 120)); }
    if (f.W < 2 || f.H < 2 || f.Seconds <= 0) throw new Oops("this computer cannot open this video");
    films[path] = f; return f;
  }
  static Shot StillAt(string path, double at, int most) {
    Film f = OpenFilm(path); double k = Math.Min(1.0, (double)most / Math.Max(f.W, f.H)); int w = Math.Max(48, (int)(f.W * k)), h = Math.Max(27, (int)(f.H * k)); TimeSpan when = TimeSpan.FromSeconds(Math.Max(0, Math.Min(at, f.Seconds - 0.05)));
    try {
      using (Windows.Graphics.Imaging.ImageStream found = Wait<Windows.Graphics.Imaging.ImageStream>(f.Scenes.GetThumbnailAsync(when, w, h, Windows.Media.Editing.VideoFramePrecision.NearestFrame)))
      using (Stream s = new MemoryStream(ReadAll(found)))
      using (Draw.Bitmap b = new Draw.Bitmap(s)) {
        Shot shotNow = new Shot(); shotNow.H = IntPtr.Zero; shotNow.W = b.Width; shotNow.Ht = b.Height; shotNow.Pix = Pixels(b, 0, 0, b.Width, b.Height); return shotNow;
      }
    } catch (Oops) { throw; } catch (Exception) { throw new Oops("no picture at this time"); }
  }
  static double FilmSeconds(string path) { return OpenFilm(path).Seconds; }
  static bool Sees() { try { return Engine() != null; } catch (Exception) { return false; } }
  /// One item per recognized line, split at wide gaps.
  static List<Item> Recognize(Shot s) {
    Windows.Media.Ocr.OcrEngine engine = Engine();
    if (engine == null) throw new Oops(NoOcrMsg);
    // Small text is read badly: twice the size when the engine takes it, smaller only when it must.
    int max = (int)Windows.Media.Ocr.OcrEngine.MaxImageDimension, longest = Math.Max(s.W, s.Ht);
    double k = longest * 2 <= max ? 2 : longest <= max ? 1 : (double)max / longest;
    int w = s.W, h = s.Ht; byte[] pix = s.Pix;
    if (k != 1) {
      w = Math.Max(1, (int)(s.W * k)); h = Math.Max(1, (int)(s.Ht * k));
      using (Draw.Bitmap full = ToBitmap(s.Pix, s.W, s.Ht))
      using (Draw.Bitmap scaled = Resize(full, w, h)) pix = Pixels(scaled, 0, 0, w, h);
    }
    List<Item> found = new List<Item>();
    using (Windows.Graphics.Imaging.SoftwareBitmap picture = Windows.Graphics.Imaging.SoftwareBitmap.CreateCopyFromBuffer(ToBuffer(pix),
        Windows.Graphics.Imaging.BitmapPixelFormat.Bgra8, w, h, Windows.Graphics.Imaging.BitmapAlphaMode.Premultiplied)) {
      Windows.Media.Ocr.OcrResult result = Wait<Windows.Media.Ocr.OcrResult>(engine.RecognizeAsync(picture));
      foreach (Windows.Media.Ocr.OcrLine line in result.Lines) {
        double height = 0;
        foreach (Windows.Media.Ocr.OcrWord word in line.Words) height = Math.Max(height, word.BoundingRect.Height);
        StringBuilder text = new StringBuilder();
        double left = 0, top = 0, right = 0, bottom = 0;
        foreach (Windows.Media.Ocr.OcrWord word in line.Words) {
          var r = word.BoundingRect;
          if (word.Text.Length == 0) continue;
          if (text.Length > 0 && r.X - right > 2 * height) { AddText(found, s, text.ToString(), left / k, top / k, right / k, bottom / k); text.Length = 0; }
          if (text.Length == 0) { left = r.X; top = r.Y; right = r.X + r.Width; bottom = r.Y + r.Height; }
          else {
            if (!(Cjk(text[text.Length - 1]) && Cjk(word.Text[0]))) text.Append(' ');
            left = Math.Min(left, r.X); top = Math.Min(top, r.Y); right = Math.Max(right, r.X + r.Width); bottom = Math.Max(bottom, r.Y + r.Height);
          }
          text.Append(word.Text);
        }
        if (text.Length > 0) AddText(found, s, text.ToString(), left / k, top / k, right / k, bottom / k);
      }
    }
    return found;
  }
  static void AddText(List<Item> found, Shot s, string text, double left, double top, double right, double bottom) {
    Item i = new Item(); i.Text = Clean(text, 300);
    i.X = Math.Max(0, (int)Math.Floor(left)); i.Y = Math.Max(0, (int)Math.Floor(top));
    i.W = Math.Min(s.W, (int)Math.Ceiling(right)) - i.X; i.H = Math.Min(s.Ht, (int)Math.Ceiling(bottom)) - i.Y;
    if (i.Text.Length > 0 && i.W > 0 && i.H > 0) found.Add(i);
  }
#else
  static bool Sees() { return false; }
  static Shot StillAt(string path, double at, int most) { throw new Oops("this computer cannot open this video"); }
  static double FilmSeconds(string path) { throw new Oops("this computer cannot open this video"); }
  static List<Item> Recognize(Shot s) { throw new Oops(NoOcrMsg); }
#endif
  static byte[] Grey(byte[] pix) {
    byte[] g = new byte[pix.Length / 4];
    for (int i = 0; i < g.Length; i++) g[i] = (byte)((pix[i * 4] * 114 + pix[i * 4 + 1] * 587 + pix[i * 4 + 2] * 299) / 1000);
    return g;
  }
  static bool Inside(Item a, Item b) { return a.X >= b.X && a.Y >= b.Y && a.X + a.W <= b.X + b.W && a.Y + a.H <= b.Y + b.H; }
  /// Picture-like spots without text: edges, closed by about 3 units, then connected parts.
  static List<Item> Icons(byte[] pix, int w, int h, List<Item> texts) {
    List<Item> found = new List<Item>();
    if (w < 20 || h < 20) return found;
    byte[] g = Grey(pix);
    bool[] on = new bool[w * h]; // an edge pixel that no part has taken yet
    for (int y = 1; y < h - 1; y++)
      for (int x = 1, p = y * w + 1; x < w - 1; x++, p++) on[p] = Math.Abs(g[p + 1] - g[p - 1]) + Math.Abs(g[p + w] - g[p - w]) > 40;
    foreach (Item t in texts) // text is known already
      for (int y = Math.Max(0, t.Y - 1); y < Math.Min(h, t.Y + t.H + 1); y++)
        for (int x = Math.Max(0, t.X - 1); x < Math.Min(w, t.X + t.W + 1); x++) on[y * w + x] = false;
    List<KeyValuePair<double, Item>> parts = new List<KeyValuePair<double, Item>>();
    Stack<int> stack = new Stack<int>();
    for (int start = 0; start < on.Length; start++) {
      if (!on[start]) continue;
      int x0 = w, x1 = 0, y0 = h, y1 = 0, n = 0;
      on[start] = false; stack.Push(start);
      while (stack.Count > 0) {
        int p = stack.Pop(), x = p % w, y = p / w; n++;
        if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
        for (int yy = Math.Max(0, y - 3), yl = Math.Min(h - 1, y + 3); yy <= yl; yy++)
          for (int xx = Math.Max(0, x - 3), xl = Math.Min(w - 1, x + 3); xx <= xl; xx++) { int q = yy * w + xx; if (on[q]) { on[q] = false; stack.Push(q); } }
      }
      Item r = new Item(); r.Kind = "icon"; r.X = x0; r.Y = y0; r.W = x1 - x0 + 1; r.H = y1 - y0 + 1;
      int small = Math.Min(r.W, r.H), big = Math.Max(r.W, r.H);
      if (small < 12 || big > 72 || big > 2.5 * small) continue;
      if (texts.Exists(delegate(Item t) {
        int cw = Math.Min(t.X + t.W, r.X + r.W) - Math.Max(t.X, r.X), ch = Math.Min(t.Y + t.H, r.Y + r.H) - Math.Max(t.Y, r.Y);
        return cw > 0 && ch > 0 && cw * ch > 0.2 * Math.Min(r.W * r.H, t.W * t.H);
      })) continue;
      parts.Add(new KeyValuePair<double, Item>((double)n / (r.W * r.H), r));
    }
    // A part that holds many parts is a container; a part inside another one belongs to it.
    List<KeyValuePair<double, Item>> single = parts.FindAll(delegate(KeyValuePair<double, Item> a) {
      int held = 0;
      foreach (KeyValuePair<double, Item> b in parts) if (b.Value != a.Value && Inside(b.Value, a.Value) && ++held >= 3) return false;
      return true;
    });
    List<KeyValuePair<double, Item>> outer = new List<KeyValuePair<double, Item>>();
    for (int i = 0; i < single.Count; i++) {
      Item a = single[i].Value; bool held = false;
      for (int j = 0; j < single.Count && !held; j++) held = j != i && Inside(a, single[j].Value) && (j < i || !Inside(single[j].Value, a));
      if (!held) outer.Add(single[i]);
    }
    outer.Sort(delegate(KeyValuePair<double, Item> a, KeyValuePair<double, Item> b) { return b.Key.CompareTo(a.Key); });
    for (int i = 0; i < outer.Count && i < 60; i++) found.Add(outer[i].Value);
    return found;
  }
  /// Top to bottom, then left to right; middles within 8 units count as one row.
  static List<Item> ReadingOrder(List<Item> items) {
    items.Sort(delegate(Item a, Item b) { return (a.Y * 2 + a.H).CompareTo(b.Y * 2 + b.H); });
    List<Item> sorted = new List<Item>();
    for (int i = 0, j; i < items.Count; i = j) {
      for (j = i + 1; j < items.Count && (items[j].Y * 2 + items[j].H) - (items[i].Y * 2 + items[i].H) <= 16; j++) { }
      List<Item> row = items.GetRange(i, j - i);
      row.Sort(delegate(Item a, Item b) { return a.X.CompareTo(b.X); });
      sorted.AddRange(row);
    }
    return sorted;
  }
  /// A small grey copy, to tell whether a picture changed.
  static int[] Thumb(Shot s) {
    int[] t = new int[48 * 27];
    for (int y = 0; y < 27; y++)
      for (int x = 0; x < 48; x++) {
        int sum = 0;
        for (int k = 0; k < 16; k++) { // 16 points of each cell
          int p = ((y * 4 + k / 4) * s.Ht / 108 * s.W + (x * 4 + k % 4) * s.W / 192) * 4;
          sum += s.Pix[p] + s.Pix[p + 1] * 2 + s.Pix[p + 2];
        }
        t[y * 48 + x] = sum / 64;
      }
    return t;
  }
  static double Differ(int[] a, int[] b) { double d = 0; for (int i = 0; i < a.Length; i++) d += Math.Abs(a[i] - b[i]); return d / a.Length; }
  static int[] lastThumb;
  static J See(bool icons, int settle) {
    shot = null;
    Win front = FrontWindow(Guard());
    Shot s;
    try { s = Capture(front.H); } catch (Oops) { ToFront(); s = Capture(front.H); } // in front it can be copied from the screen
    for (Stopwatch clock = Stopwatch.StartNew(); clock.ElapsedMilliseconds < settle; ) { // until an animation has ended
      Pause(100);
      Shot next = Capture(front.H); bool quiet = next.W == s.W && next.Ht == s.Ht && Differ(Thumb(s), Thumb(next)) < 0.4;
      s = next; if (quiet) break;
    }
    int[] thumb = Thumb(s); double change = lastThumb == null ? 255 : Differ(lastThumb, thumb); lastThumb = thumb;
    List<Item> texts = ReadingOrder(Recognize(s));
    if (texts.Count > 300) texts.RemoveRange(300, texts.Count - 300);
    List<Item> all = new List<Item>(texts);
    if (icons) all.AddRange(Icons(s.Pix, s.W, s.Ht, texts));
    s.Items = ReadingOrder(all);
    shot = s;
    List<J> items = new List<J>();
    foreach (Item i in s.Items) {
      J x = new J();
      x["kind"] = i.Kind; x["text"] = i.Text; x["x"] = i.X; x["y"] = i.Y; x["w"] = i.W; x["h"] = i.H; x["conf"] = -1;
      items.Add(x);
    }
    J r = new J();
    r["change"] = Math.Round(change, 2); r["items"] = items; r["w"] = s.W; r["h"] = s.Ht; r["title"] = Clean(front.Title, 100);
    return r;
  }
  static Shot CaptureFast(IntPtr h) {
    if (Win32.GetForegroundWindow() == h && !Win32.IsIconic(h) && !Win32.IsHungAppWindow(h)) {
      Win32.RECT box = Visible(h);
      int w = box.Right - box.Left, ht = box.Bottom - box.Top;
      if (w > 1 && ht > 1) {
        try {
          using (Draw.Bitmap b = new Draw.Bitmap(w, ht, Draw.Imaging.PixelFormat.Format32bppArgb)) {
            using (Draw.Graphics g = Draw.Graphics.FromImage(b)) g.CopyFromScreen(box.Left, box.Top, 0, 0, new Draw.Size(w, ht));
            Shot s = new Shot(); s.H = h; s.Box = box; s.W = w; s.Ht = ht; s.Pix = Pixels(b, 0, 0, w, ht);
            if (!Flat(s.Pix)) return s;
          }
        } catch (System.ComponentModel.Win32Exception) { }
      }
    }
    return Capture(h);
  }
  static int[] lastFrame;
  static J Frame(int most, int quality, bool grid, bool fast, J mark) {
    List<Win> ws = Guard();
    Win front;
    try { front = FrontWindow(ws); } catch (Oops) { if (!fast) throw; ToFront(); front = FrontWindow(Guard()); }
    if (fast && !InFront()) { try { ToFront(); } catch (Oops) { } }
    Shot s = fast ? CaptureFast(front.H) : Capture(front.H);
    int[] thumb = Thumb(s);
    double change = lastFrame == null ? 255.0 : Differ(lastFrame, thumb);
    lastFrame = thumb;
    int maxSide = Range(most, 160, 1400);
    int q = Range(quality, 40, 95);
    double k = Math.Min(1.0, (double)maxSide / Math.Max(s.W, s.Ht));
    int w = Math.Max(1, (int)Math.Round(s.W * k));
    int h = Math.Max(1, (int)Math.Round(s.Ht * k));
    string jpg;
    using (Draw.Bitmap full = ToBitmap(s.Pix, s.W, s.Ht))
    using (Draw.Bitmap small = Resize(full, w, h)) {
      if (grid || mark != null) {
        using (Draw.Graphics g = Draw.Graphics.FromImage(small)) {
          g.SmoothingMode = Draw.Drawing2D.SmoothingMode.AntiAlias;
          if (grid) {
            using (Draw.Pen pen = new Draw.Pen(Draw.Color.FromArgb(115, 255, 255, 255), 1))
            using (Draw.SolidBrush bg = new Draw.SolidBrush(Draw.Color.FromArgb(165, 0, 0, 0)))
            using (Draw.Font font = new Draw.Font("Arial", 10, Draw.FontStyle.Bold, Draw.GraphicsUnit.Pixel)) {
              g.TextRenderingHint = Draw.Text.TextRenderingHint.SingleBitPerPixelGridFit;
              for (int i = 1; i < 10; i++) {
                int gx = (int)Math.Round(w * i / 10.0);
                int gy = (int)Math.Round(h * i / 10.0);
                g.DrawLine(pen, gx, 0, gx, h);
                g.DrawLine(pen, 0, gy, w, gy);
              }
              for (int i = 1; i < 10; i++) {
                string label = (i * 100).ToString(CultureInfo.InvariantCulture);
                Draw.SizeF sz = g.MeasureString(label, font);
                int tw = (int)Math.Ceiling(sz.Width) + 2, th = (int)Math.Ceiling(sz.Height);
                int lx = Range((int)Math.Round(w * i / 10.0) - tw / 2, 0, Math.Max(0, w - tw));
                g.FillRectangle(bg, lx, 2, tw, th);
                g.DrawString(label, font, Draw.Brushes.Yellow, lx + 1, 2);
                int ly = Range((int)Math.Round(h * i / 10.0) - th / 2, 0, Math.Max(0, h - th));
                g.FillRectangle(bg, 2, ly, tw, th);
                g.DrawString(label, font, Draw.Brushes.Yellow, 3, ly);
              }
            }
          }
          if (mark != null) {
            string kind = Get(mark, "kind") as string ?? "click";
            int mx = Range((int)Math.Round(Math.Max(0.0, Math.Min(1000.0, Number(mark, "x"))) / 1000.0 * Math.Max(0, w - 1)), 0, Math.Max(0, w - 1));
            int my = Range((int)Math.Round(Math.Max(0.0, Math.Min(1000.0, Number(mark, "y"))) / 1000.0 * Math.Max(0, h - 1)), 0, Math.Max(0, h - 1));
            using (Draw.Pen cp = new Draw.Pen(Draw.Color.FromArgb(230, 0, 235, 255), 3)) {
              g.DrawEllipse(cp, mx - 10, my - 10, 20, 20);
              g.DrawLine(cp, mx - 14, my, mx + 14, my);
              g.DrawLine(cp, mx, my - 14, mx, my + 14);
              if (kind == "drag") {
                int mx2 = Range((int)Math.Round(Math.Max(0.0, Math.Min(1000.0, Number(mark, "x2"))) / 1000.0 * Math.Max(0, w - 1)), 0, Math.Max(0, w - 1));
                int my2 = Range((int)Math.Round(Math.Max(0.0, Math.Min(1000.0, Number(mark, "y2"))) / 1000.0 * Math.Max(0, h - 1)), 0, Math.Max(0, h - 1));
                g.DrawLine(cp, mx, my, mx2, my2);
                g.DrawEllipse(cp, mx2 - 12, my2 - 12, 24, 24);
              }
            }
          }
        }
      }
      using (MemoryStream ms = new MemoryStream()) {
        using (Draw.Imaging.EncoderParameters how = new Draw.Imaging.EncoderParameters(1)) {
          how.Param[0] = new Draw.Imaging.EncoderParameter(Draw.Imaging.Encoder.Quality, (long)q);
          small.Save(ms, Array.Find(Draw.Imaging.ImageCodecInfo.GetImageEncoders(), delegate(Draw.Imaging.ImageCodecInfo c) { return c.MimeType == "image/jpeg"; }), how);
        }
        jpg = Convert.ToBase64String(ms.ToArray());
      }
    }
    J r = new J();
    r["jpg"] = jpg; r["w"] = s.W; r["h"] = s.Ht; r["change"] = Math.Round(change, 2); r["title"] = Clean(front.Title, 100);
    return r;
  }
  static int[] lastSmall;
  /// How much the picture differs at each of these seconds from the one before. Small pictures only, so it is quick.
  static List<double> Scan(string path, object at) {
    List<double> found = new List<double>(); System.Collections.IEnumerable list = at as System.Collections.IEnumerable;
    if (list == null || at is string) throw new Oops("no times");
    foreach (object t in list) {
      int[] now;
      try { now = Thumb(StillAt(path, Convert.ToDouble(t, CultureInfo.InvariantCulture), 192)); } catch (Oops e) { if (e.Message != "no picture at this time") throw; found.Add(0); continue; }
      found.Add(lastSmall == null ? 0 : Math.Round(Differ(lastSmall, now), 2)); lastSmall = now;
    }
    return found;
  }
  /// One picture of a video. When it looks like the last kept one, only that is said.
  static J Still(string path, double at, double keep) {
    Shot s = StillAt(path, at, 1920); int[] thumb = Thumb(s); double change = lastThumb == null ? 255 : Differ(lastThumb, thumb);
    J r = new J(); r["change"] = Math.Round(change, 2); r["same"] = change < keep;
    if (change < keep) return r;
    lastThumb = thumb; s.Items = ReadingOrder(Recognize(s));
    if (s.Items.Count > 300) s.Items.RemoveRange(300, s.Items.Count - 300);
    shot = s;
    List<J> items = new List<J>();
    foreach (Item i in s.Items) { J x = new J(); x["kind"] = i.Kind; x["text"] = i.Text; x["x"] = i.X; x["y"] = i.Y; x["w"] = i.W; x["h"] = i.H; x["conf"] = -1; items.Add(x); }
    r["items"] = items; r["w"] = s.W; r["h"] = s.Ht;
    return r;
  }
  static int Range(int v, int low, int high) { return Math.Max(low, Math.Min(high, v)); }
  static double Number(J q, string key) { object v = Get(q, key); try { return v == null ? 0 : Convert.ToDouble(v, CultureInfo.InvariantCulture); } catch (Exception) { return 0; } }
  /// The last capture as a PNG, with the items in hide painted out and the items in tags framed and numbered.
  static string Picture(object hide, object tags, bool jpeg, int most) {
    if (shot == null || shot.H != IntPtr.Zero) Guard(); // a video belongs to no app
    if (shot == null) throw new Oops("use see first");
    double k = Math.Min(1.0, (double)Math.Max(200, most) / Math.Max(shot.W, shot.Ht));
    int w = Math.Max(1, (int)(shot.W * k)), h = Math.Max(1, (int)(shot.Ht * k));
    List<KeyValuePair<Item, string>> marks = new List<KeyValuePair<Item, string>>();
    J named = tags as J;
    if (tags != null && named == null) throw new Oops("no such element");
    if (named != null)
      foreach (KeyValuePair<string, object> t in named) {
        int at;
        if (!int.TryParse(t.Key, NumberStyles.None, CultureInfo.InvariantCulture, out at) || at >= shot.Items.Count || !(t.Value is int)) throw new Oops("no such element");
        marks.Add(new KeyValuePair<Item, string>(shot.Items[at], ((int)t.Value).ToString(CultureInfo.InvariantCulture)));
      }
    using (Draw.Bitmap full = ToBitmap(shot.Pix, shot.W, shot.Ht)) {
      // Painted before scaling, so nothing hidden reaches the smaller picture. A bad index must not pass silently.
      System.Collections.IEnumerable list = hide as System.Collections.IEnumerable;
      if (hide != null && (list == null || hide is string)) throw new Oops("no such element");
      if (list != null)
        using (Draw.Graphics g = Draw.Graphics.FromImage(full))
          foreach (object o in list) {
            if (!(o is int) || (int)o < 0 || (int)o >= shot.Items.Count) throw new Oops("no such element");
            Item i = shot.Items[(int)o];
            g.FillRectangle(Draw.Brushes.Black, i.X - 3, i.Y - 3, i.W + 6, i.H + 6);
          }
      using (Draw.Bitmap small = Resize(full, w, h)) {
        using (Draw.Graphics g = Draw.Graphics.FromImage(small))
        using (Draw.Pen pen = new Draw.Pen(Draw.Color.FromArgb(217, 0, 26), 1))
        using (Draw.SolidBrush red = new Draw.SolidBrush(pen.Color))
        using (Draw.Font font = new Draw.Font("Arial", 10, Draw.FontStyle.Bold, Draw.GraphicsUnit.Pixel)) {
          g.TextRenderingHint = Draw.Text.TextRenderingHint.SingleBitPerPixelGridFit;
          foreach (KeyValuePair<Item, string> mark in marks) {
            Item i = mark.Key; string number = mark.Value;
            int x = (int)((i.X - 2) * k), y = (int)((i.Y - 2) * k);
            g.DrawRectangle(pen, x, y, (int)Math.Ceiling((i.W + 4) * k), (int)Math.Ceiling((i.H + 4) * k));
            int tw = (int)Math.Ceiling(g.MeasureString(number, font).Width) + 2;
            int tx = Math.Max(0, Math.Min(x - 4, w - tw)), ty = Math.Max(0, Math.Min(y - 8, h - 12));
            g.FillRectangle(red, tx, ty, tw, 12);
            g.DrawString(number, font, Draw.Brushes.White, tx + 1, ty);
          }
        }
        using (MemoryStream png = new MemoryStream()) {
          if (jpeg) {
            using (Draw.Imaging.EncoderParameters how = new Draw.Imaging.EncoderParameters(1)) {
              how.Param[0] = new Draw.Imaging.EncoderParameter(Draw.Imaging.Encoder.Quality, 80L);
              small.Save(png, Array.Find(Draw.Imaging.ImageCodecInfo.GetImageEncoders(), delegate(Draw.Imaging.ImageCodecInfo c) { return c.MimeType == "image/jpeg"; }), how);
            }
          } else small.Save(png, Draw.Imaging.ImageFormat.Png);
          return Convert.ToBase64String(png.ToArray());
        }
      }
    }
  }
  static string TapItem(object index, int count, bool right, bool climb) {
    Guard();
    int i;
    try { i = Convert.ToInt32(index, CultureInfo.InvariantCulture); } catch (Exception) { throw new Oops("no such element"); }
    Shot s = shot;
    if (s == null || index == null || i < 0 || i >= s.Items.Count) throw new Oops("no such element");
    Item item = s.Items[i];
    WaitIdle(); ToFront();
    if (!Guard().Exists(delegate(Win w) { return w.H == s.H; }) || Win32.IsIconic(s.H)) throw new Oops("stale");
    Win32.RECT box = Visible(s.H);
    if (box.Left != s.Box.Left || box.Top != s.Box.Top || box.Right != s.Box.Right || box.Bottom != s.Box.Bottom) throw new Oops("stale");
    Shot now = Capture(s.H);
    if (now.W != s.W || now.Ht != s.Ht) throw new Oops("stale");
    byte[] a = Grey(s.Pix), b = Grey(now.Pix);
    long sum = 0; int total = 0;
    for (int y = item.Y; y < item.Y + item.H && y < s.Ht; y++)
      for (int x = item.X; x < item.X + item.W && x < s.W; x++) { sum += Math.Abs(a[y * s.W + x] - b[y * s.W + x]); total++; }
    if (total == 0 || sum > 12L * total) throw new Oops("stale");

    Win32.POINT at = new Win32.POINT(); at.X = s.Box.Left + item.X + item.W / 2; at.Y = s.Box.Top + item.Y + item.H / 2;
    IntPtr top = Win32.WindowFromPoint(at);
    if (top != IntPtr.Zero) top = Win32.GetAncestor(top, 2); // GA_ROOT
    if (top == IntPtr.Zero) throw new Oops("something else covers it");
    if (top != s.H) throw new Oops("something else covers it"); // also another window of the same app, which was not in the picture
    Proc owner = ProcOf(RealPid(top, ClassOf(top)));
    if (!app.Pids.Contains(owner.Pid) && !(owner.Path.Length > 0 && app.Exes.Contains(owner.Path))) throw new Oops("something else covers it");
    if (Banned(owner)) throw new Oops(NeverMsg);

    AutomationElement e = null;
    try { e = AutomationElement.FromPoint(new Point(at.X, at.Y)); } catch (Exception) { }
    // The text or picture hit is often inside the thing that can be pressed, so the ancestors count too.
    for (int depth = 0; e != null && depth < 5; depth++) {
      AutomationElement f = Fetch(e);
      if (f == null) break;
      if (Is(f, AutomationElement.IsPasswordProperty)) throw new Oops(PasswordMsg);
      ControlType t = Prop(f, AutomationElement.ControlTypeProperty) as ControlType;
      if (t == ControlType.Window || t == ControlType.Document || t == ControlType.Pane) break;
      if (!climb && Clean(Str(f, AutomationElement.NameProperty), 100).Length > 0 && (Pressable(f) || Is(f, AutomationElement.IsExpandCollapsePatternAvailableProperty)))
        throw new Oops("inside", Describe(f));
      try { e = TreeWalker.ControlViewWalker.GetParent(e); } catch (Exception) { e = null; }
    }
    MouseClick(at.X, at.Y, Math.Max(1, Math.Min(2, count)), right);
    return "clicked";
  }

  // ---------- loop ----------
  static object Get(J q, string key) { object v; return q.TryGetValue(key, out v) ? v : null; }
  static int Int(J q, string key, int other) {
    object v = Get(q, key);
    try { return v == null ? other : Convert.ToInt32(v, CultureInfo.InvariantCulture); } catch (Exception) { return other; }
  }
  static void Merge(J into, J from) { foreach (KeyValuePair<string, object> p in from) into[p.Key] = p.Value; }
  static J Handle(J q) {
    string op = Get(q, "op") as string, text = Get(q, "text") as string ?? "";
    J r = new J(); r["ok"] = true;
    switch (op) {
      case "trusted": r["trusted"] = true; r["sees"] = Sees(); break;
      case "resolve": Merge(r, Resolve(Get(q, "name") as string)); break;
      case "browser": Merge(r, Browser()); break;
      case "open": Merge(r, Open(Get(q, "path") as string, Get(q, "url") as string)); break;
      case "look": {
        string find = Get(q, "find") as string;
        Merge(r, Look(string.IsNullOrEmpty(find) ? null : find.ToLowerInvariant(), Math.Max(1, Int(q, "limit", 260)), Math.Min(30000, Int(q, "settle", 0))));
        break;
      }
      case "press": r["out"] = Press(NodeAt(Get(q, "n")), Get(q, "climb") is bool && (bool)Get(q, "climb")); break;
      case "double": Click(NodeAt(Get(q, "n")).E, 2, false); r["out"] = "double-clicked"; break;
      case "context": Click(NodeAt(Get(q, "n")).E, 1, true); r["out"] = "menu opened"; break;
      case "set": Set(NodeAt(Get(q, "n")), text); r["out"] = "set"; break;
      case "focus": Focus(NodeAt(Get(q, "n")).E); break;
      case "insert": r["done"] = Insert(NodeAt(Get(q, "n")), text); break;
      case "front": ToFront(); break;
      case "type": TypeText(text); r["out"] = "typed"; break;
      case "key":
        if (Get(q, "bg") is bool && (bool)Get(q, "bg")) { BgKeys(text); r["out"] = "pressed (bg)"; }
        else { Keys(text, Get(q, "scan") is bool && (bool)Get(q, "scan")); r["out"] = "pressed"; }
        break;
      case "hold":
        if (Get(q, "bg") is bool && (bool)Get(q, "bg")) { BgHoldKeys(text, Int(q, "ms", 300)); r["out"] = "held (bg)"; }
        else { HoldKeys(text, Int(q, "ms", 300), !(Get(q, "scan") is bool) || (bool)Get(q, "scan")); r["out"] = "held"; }
        break;
      case "click_xy":
        if (Get(q, "bg") is bool && (bool)Get(q, "bg")) { BgClickXY(Number(q, "x"), Number(q, "y"), !(Get(q, "norm") is bool) || (bool)Get(q, "norm"), Int(q, "count", 1), Get(q, "button") as string ?? "left", Int(q, "hold_ms", 30)); r["out"] = "clicked (bg)"; }
        else { ClickXY(Number(q, "x"), Number(q, "y"), !(Get(q, "norm") is bool) || (bool)Get(q, "norm"), Int(q, "count", 1), Get(q, "button") as string ?? "left", Int(q, "hold_ms", 30), Get(q, "restore") is bool && (bool)Get(q, "restore")); r["out"] = "clicked"; }
        break;
      case "drag":
        if (Get(q, "bg") is bool && (bool)Get(q, "bg")) { BgDragXY(Number(q, "x"), Number(q, "y"), Number(q, "x2"), Number(q, "y2"), !(Get(q, "norm") is bool) || (bool)Get(q, "norm"), Get(q, "button") as string ?? "left", Int(q, "ms", 250), Int(q, "steps", 16)); r["out"] = "dragged (bg)"; }
        else { DragXY(Number(q, "x"), Number(q, "y"), Number(q, "x2"), Number(q, "y2"), !(Get(q, "norm") is bool) || (bool)Get(q, "norm"), Get(q, "button") as string ?? "left", Int(q, "ms", 250), Int(q, "steps", 16)); r["out"] = "dragged"; }
        break;
      case "move":
        if (Get(q, "bg") is bool && (bool)Get(q, "bg")) { BgMoveXY(Number(q, "x"), Number(q, "y"), !(Get(q, "norm") is bool) || (bool)Get(q, "norm")); r["out"] = "moved (bg)"; }
        else { MoveXY(Number(q, "x"), Number(q, "y"), !(Get(q, "norm") is bool) || (bool)Get(q, "norm")); r["out"] = "moved"; }
        break;
      case "move_rel": MoveRel(Int(q, "dx", 0), Int(q, "dy", 0), Int(q, "steps", 8), Int(q, "ms", 80)); r["out"] = "moved"; break;
      case "user_active": r["active"] = UserWins(); break;
      case "set_policy": {
        string sp = (Get(q, "stop_policy") as string ?? "hotkey").Trim().ToLowerInvariant();
        stopPolicy = sp == "strict" ? "strict" : "hotkey";
        r["stop_policy"] = stopPolicy;
        break;
      }
      case "fair": Guard(); Fair(); r["fair"] = true; break;
      case "frame": Merge(r, Frame(Int(q, "max", 960), Int(q, "quality", 75), !(Get(q, "grid") is bool) || (bool)Get(q, "grid"), !(Get(q, "fast") is bool) || (bool)Get(q, "fast"), Get(q, "mark") as J)); break;
      case "menu": {
        List<string> path = new List<string>();
        System.Collections.IEnumerable list = Get(q, "path") as System.Collections.IEnumerable;
        if (list != null && !(list is string)) foreach (object o in list) path.Add(Convert.ToString(o, CultureInfo.InvariantCulture));
        r["out"] = Menu(path);
        break;
      }
      case "scroll": r["out"] = Scroll(Get(q, "dir") as string ?? "down", Get(q, "n") == null ? null : NodeAt(Get(q, "n"))); break;
      case "see": Merge(r, See(!(Get(q, "icons") is bool) || (bool)Get(q, "icons"), Range(Int(q, "settle", 0), 0, 5000))); break;
      case "picture": {
        bool jpeg = Get(q, "jpeg") is bool && (bool)Get(q, "jpeg");
        r[jpeg ? "jpg" : "png"] = Picture(Get(q, "hide"), Get(q, "tags"), jpeg, Int(q, "max", 1400)); break;
      }
      case "video": r["duration"] = FilmSeconds(Get(q, "file") as string ?? ""); lastThumb = null; lastSmall = null; break;
      case "scan": r["changes"] = Scan(Get(q, "file") as string ?? "", Get(q, "at")); break;
      case "still": Merge(r, Still(Get(q, "file") as string ?? "", Number(q, "at"), Number(q, "keep"))); break;
      case "tap": r["out"] = TapItem(Get(q, "i"), Int(q, "count", 1), Get(q, "right") is bool && (bool)Get(q, "right"), Get(q, "climb") is bool && (bool)Get(q, "climb")); break;
      default: throw new Oops("unknown op");
    }
    return r;
  }
  static J Fail(string why) { J r = new J(); r["ok"] = false; r["out"] = why; return r; }

  [MTAThread] // UI Automation clients belong on an MTA thread; shell calls get their own STA thread
  static void Main() {
    try { if (!Win32.SetProcessDpiAwarenessContext(new IntPtr(-4))) Win32.SetProcessDPIAware(); }
    catch (EntryPointNotFoundException) { try { Win32.SetProcessDPIAware(); } catch (Exception) { } }
    UTF8Encoding utf8 = new UTF8Encoding(false);
    StreamReader input = new StreamReader(Console.OpenStandardInput(), utf8);
    StreamWriter output = new StreamWriter(Console.OpenStandardOutput(), utf8);
    output.NewLine = "\n";
    Console.SetOut(TextWriter.Null); // nothing else may reach stdout
    JavaScriptSerializer json = new JavaScriptSerializer();
    json.MaxJsonLength = int.MaxValue;
    try { userTick = LastInput(); } catch (Exception) { }
    string line;
    while ((line = input.ReadLine()) != null) {
      if (line.Trim().Length == 0) continue;
      J r;
      try {
        J q = null;
        try { q = json.DeserializeObject(line) as J; } catch (Exception) { }
        if (q == null) r = Fail("bad request");
        else {
          procs.Clear();
          if (cache == null) cache = MakeCache();
          r = Handle(q);
        }
      } catch (Oops e) {
        r = Fail(e.Message);
        if (e.Via != null) r["via"] = e.Via;
      } catch (ElementNotAvailableException) { r = Fail("stale"); }
      catch (Exception e) { r = Fail(Clean(e.GetType().Name + ": " + e.Message, 200)); }
      output.WriteLine(json.Serialize(r));
      output.Flush();
    }
  }
}

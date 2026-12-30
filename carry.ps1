# Moves or copies what lies at one place of a folder window (or the desktop) to another place, without the mouse. desk.py calls it.
# Answers: OK <what was done> | NOITEM | STOP <why>
param([long]$from, [int]$x, [int]$y, [long]$to, [int]$x2, [int]$y2, [string]$hold)
$ErrorActionPreference = 'Stop'; [Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, WindowsBase, Microsoft.VisualBasic
Add-Type -ReferencedAssemblies Accessibility @'
using System; using System.Collections.Generic; using System.Runtime.InteropServices; using Accessibility;
public class Dpi { [DllImport("shcore.dll")] public static extern int SetProcessDpiAwareness(int a); }
public class Desktop {  // its icons are only visible to the old accessibility interface
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr FindWindowEx(IntPtr p, IntPtr a, string c, string n);
  [DllImport("oleacc.dll")] static extern int AccessibleObjectFromWindow(IntPtr h, uint id, ref Guid g, [MarshalAs(UnmanagedType.Interface)] out object o);
  static IntPtr Icons(IntPtr p) { return FindWindowEx(FindWindowEx(p, IntPtr.Zero, "SHELLDLL_DefView", null), IntPtr.Zero, "SysListView32", null); }
  static IAccessible List(IntPtr h) {
    IntPtr v = FindWindowEx(h, IntPtr.Zero, "SHELLDLL_DefView", null), w = IntPtr.Zero;
    while (v == IntPtr.Zero && (w = FindWindowEx(IntPtr.Zero, w, "WorkerW", null)) != IntPtr.Zero) { v = FindWindowEx(w, IntPtr.Zero, "SHELLDLL_DefView", null); h = w; }
    if (v == IntPtr.Zero) throw new Exception("the desktop icons were not found");
    object o; Guid g = new Guid("618736e0-3c3d-11cf-810c-00aa00389b71"); Marshal.ThrowExceptionForHR(AccessibleObjectFromWindow(Icons(h), 0xFFFFFFFC, ref g, out o)); return (IAccessible)o; }
  public static string At(IntPtr h, int x, int y) { IAccessible a = List(h); object c = a.accHitTest(x, y); return c is int && (int)c > 0 ? a.get_accName(c) : ""; }
  public static string[] Selected(IntPtr h) {  // nothing, one number, or a list of numbers
    IAccessible a = List(h); object o = a.accSelection; List<string> l = new List<string>();
    if (o is int) l.Add(a.get_accName(o));
    else if (o != null) { var e = (System.Runtime.InteropServices.ComTypes.IEnumVARIANT)o; object[] v = new object[1]; while (e.Next(1, v, IntPtr.Zero) == 0) l.Add(a.get_accName(v[0])); }
    return l.ToArray(); }
}
'@
[void][Dpi]::SetProcessDpiAwareness(2)
function Stop-Here($why) { "STOP $why"; exit }
$A = [Windows.Automation.AutomationElement]; $T = [Windows.Automation.ControlType]; $shell = New-Object -ComObject Shell.Application
function Find-Type($e, $type) { $e.FindAll('Descendants', (New-Object Windows.Automation.PropertyCondition($A::ControlTypeProperty, $type))) }
function Read-Place([long]$h, $px, $py) {  # the list at this place, the entry in it, and the folder it shows
    $p = New-Object Windows.Point($px, $py); $e = $A::FromHandle([IntPtr]$h)
    if ($e.Current.ClassName -in 'Progman', 'WorkerW') {
        $folder = $shell.NameSpace(0); $n = [Desktop]::At([IntPtr]$h, $px, $py); $entry = @(if ($n) { $folder.Items() | Where-Object { $_.Name -eq $n } })
        if ($n -and $entry.Count -ne 1) { return 'name' }
        return @{ entry = $entry[0]; folder = $folder; view = $null }
    }
    $list = @(Find-Type $e $T::List | Where-Object { $_.Current.BoundingRectangle.Contains($p) -and ($_.Current.ClassName -in 'UIItemsView', 'SysListView32') })[0]
    if (-not $list) { return $null }
    $item = @(Find-Type $list $T::ListItem | Where-Object { $_.Current.BoundingRectangle.Contains($p) })[0]
    $w = @($shell.Windows() | Where-Object { $_.HWND -eq $h })
    if ($w.Count -gt 1) { $title = $e.Current.Name; $w = @($w | Where-Object { $title.StartsWith($_.LocationName) -or $title.StartsWith($_.Document.Folder.Self.Path) }) }  # tabs
    if ($w.Count -ne 1) { return 'tabs' }
    $view = $w[0].Document; $folder = $view.Folder
    $entry = $null
    if ($item) { $n = $item.Current.Name; $entry = @($folder.Items() | Where-Object { $_.Name -eq $n }); if ($entry.Count -ne 1) { return 'name' }; $entry = $entry[0] }
    @{ entry = $entry; folder = $folder; view = $view }
}
try {
    $s = Read-Place $from $x $y
    if ($s -is [string]) { Stop-Here 'it is not clear which file or tab this is, use front' }
    if (-not $s -or -not $s.entry) { 'NOITEM'; exit }
    $d = Read-Place $to $x2 $y2
    if ($d -is [string] -or -not $d) { Stop-Here 'the target is not the file list of a folder, use front' }
    $goal = $d.folder.Self.Path
    if ($d.entry -and $d.entry.Path -ne $s.entry.Path) { if (Test-Path -LiteralPath $d.entry.Path -PathType Container) { $goal = $d.entry.Path } elseif (-not $d.entry.IsFileSystem) { Stop-Here "$($d.entry.Name) is not a normal folder, use front" } }
    if (-not (Test-Path -LiteralPath $goal -PathType Container)) { Stop-Here 'the target is not a normal folder, use front' }
    # like the real mouse: a selected file takes the other selected ones along
    $sel = @(if ($s.view) { $s.view.SelectedItems() | ForEach-Object { $_.Path } } else { foreach ($n in [Desktop]::Selected([IntPtr]$from)) { $s.folder.Items() | Where-Object { $_.Name -eq $n } | ForEach-Object { $_.Path } } })
    $files = @(if ($sel -contains $s.entry.Path) { $sel } else { $s.entry.Path })
    foreach ($f in $files) {  # everything is checked before anything is touched
        if (-not (Test-Path -LiteralPath $f)) { Stop-Here "$f is not a normal file" }
        if ((Split-Path $f) -eq $goal.TrimEnd('\') -or $f -eq $goal) { Stop-Here 'it is already in this folder' }
        if (Test-Path -LiteralPath (Join-Path $goal (Split-Path $f -Leaf))) { Stop-Here "$(Split-Path $f -Leaf) already exists in $goal, nothing was replaced" }
    }
    $fs = [Microsoft.VisualBasic.FileIO.FileSystem]; $done = @()
    foreach ($f in $files) {
        $copy = $hold -eq 'ctrl' -or ($hold -ne 'shift' -and [IO.Path]::GetPathRoot($f) -ne [IO.Path]::GetPathRoot($goal)); $new = Join-Path $goal (Split-Path $f -Leaf)
        $how = "$(if ($copy) {'Copy'} else {'Move'})$(if (Test-Path -LiteralPath $f -PathType Container) {'Directory'} else {'File'})"
        $fs::$how($f, $new, 'OnlyErrorDialogs', 'ThrowException'); $done += "$(if ($copy) {'copied'} else {'moved'}) $(Split-Path $f -Leaf)"
    }
    "OK $($done -join ', ') to $goal"
} catch { "STOP $($_.Exception.Message)$(if ($done) { ' (before that: ' + ($done -join ', ') + ')' })" }

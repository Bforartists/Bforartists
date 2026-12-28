# SPDX-License-Identifier: GPL-2.0-or-later
"""name of a function in the program from a crash address (offset in the module). sym.py <exe> <hex rva>..."""
import ctypes as C, sys
from ctypes import wintypes as W
d = C.WinDLL("dbghelp"); k = C.WinDLL("kernel32"); h = C.c_void_p(0x1234)
class SI(C.Structure):
    _fields_ = [("Size", W.ULONG), ("TypeIndex", W.ULONG), ("Res", C.c_ulonglong * 2), ("Index", W.ULONG), ("SymSize", W.ULONG), ("ModBase", C.c_ulonglong), ("Flags", W.ULONG), ("Value", C.c_ulonglong),
                ("Address", C.c_ulonglong), ("Reg", W.ULONG), ("Scope", W.ULONG), ("Tag", W.ULONG), ("NameLen", W.ULONG), ("MaxNameLen", W.ULONG), ("Name", C.c_char * 1024)]
class LI(C.Structure):
    _fields_ = [("Size", W.DWORD), ("Key", C.c_void_p), ("Line", W.DWORD), ("File", C.c_char_p), ("Address", C.c_ulonglong)]
d.SymSetOptions(0x10 | 0x2)
d.SymInitialize(h, None, False)
d.SymLoadModuleEx.restype = C.c_ulonglong; d.SymLoadModuleEx.argtypes = [C.c_void_p, C.c_void_p, C.c_char_p, C.c_char_p, C.c_ulonglong, W.DWORD, C.c_void_p, W.DWORD]
base = d.SymLoadModuleEx(h, None, sys.argv[1].encode(), None, 0x140000000, 0, None, 0)
d.SymFromAddr.argtypes = [C.c_void_p, C.c_ulonglong, C.POINTER(C.c_ulonglong), C.POINTER(SI)]
d.SymGetLineFromAddr64.argtypes = [C.c_void_p, C.c_ulonglong, C.POINTER(W.DWORD), C.POINTER(LI)]
for a in sys.argv[2:]:
    s = SI(); s.Size = 88; s.MaxNameLen = 1000; off = C.c_ulonglong(); ln = LI(); ln.Size = C.sizeof(LI); do = W.DWORD()
    ok = d.SymFromAddr(h, base + int(a, 16), C.byref(off), C.byref(s)); ok2 = d.SymGetLineFromAddr64(h, base + int(a, 16), C.byref(do), C.byref(ln))
    print(a, ok, s.Name, hex(off.value), ln.File if ok2 else None, ln.Line)

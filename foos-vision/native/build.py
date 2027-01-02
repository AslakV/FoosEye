"""Makes foos/fast_windows.dll and foos/fast_linux.so out of fast.c. Needs only: pip install ziglang

Every computer can build for both, so nothing else has to be installed. Without these files FoosEye works too, only slower.
"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "foos")
ZIG = [sys.executable, "-m", "ziglang", "cc", "-O3", "-ffast-math", "-fno-sanitize=all", "-g0", "-Wall"]
for name, target in (("fast_windows.dll", "x86_64-windows-gnu"), ("fast_linux.so", "x86_64-linux-gnu.2.17")):
    with tempfile.TemporaryDirectory() as d:
        obj = []
        for part, src, more in (("a", "fast.c", ["-mcpu=x86_64_v2", "-DNAME(x)=x##_any"]), ("b", "fast.c", ["-mcpu=x86_64_v3", "-DNAME(x)=x##_avx2"]), ("c", "both.c", ["-mcpu=x86_64_v2"])):
            obj.append(os.path.join(d, part + ".o"))
            subprocess.run(ZIG + ["-target", target, "-fPIC", "-c", os.path.join(HERE, src), "-o", obj[-1]] + more, check=True)
        subprocess.run(ZIG + ["-target", target, "-shared", "-s", "-o", os.path.join(OUT, name)] + obj + ([] if "windows" in target else ["-lm"]), check=True, cwd=d)
    print(name, os.path.getsize(os.path.join(OUT, name)), "bytes")

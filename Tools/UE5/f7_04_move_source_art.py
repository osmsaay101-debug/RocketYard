# F7-04 - moves the raw source files (png, fbx, jpg, obj, glb, wav, tga) out of Content/ into SourceArt/ with the same
# folder layout, and points the import and export tools at the new place. F7-03: deletes the FBX texture dumps (*.fbm).
# Plain Python 3 (no Unreal). Run from anywhere:  python Tools/UE5/f7_04_move_source_art.py [--dry-run]
# Content keeps only what Unreal reads itself: .uasset/.umap, the DataTable .csv files and the font .ttf files.
import os, re, subprocess, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
RAW = (".png", ".fbx", ".jpg", ".jpeg", ".obj", ".glb", ".wav", ".tga")
DRY = "--dry-run" in sys.argv
OLD_ABS = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content" + "\\"


def git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), check=True, capture_output=True, text=True).stdout


def move_files():
    files = [f for f in git("ls-files", "Content").splitlines() if f]
    fbm = [f for f in files if ".fbm/" in f]
    raw = [f for f in files if f.lower().endswith(RAW) and ".fbm/" not in f]
    print("fbm files: %d, raw files: %d" % (len(fbm), len(raw)))
    if DRY:
        return
    for i in range(0, len(fbm), 100):
        git("rm", "-q", "--", *fbm[i:i + 100])
    for f in raw:
        dst = "SourceArt/" + f[len("Content/"):]
        os.makedirs(os.path.join(ROOT, os.path.dirname(dst)), exist_ok=True)
        git("mv", f, dst)
    # leftovers on disk (untracked texture dumps)
    for d, subdirs, _ in os.walk(os.path.join(ROOT, "Content"), topdown=False):
        for s in subdirs:
            if s.endswith(".fbm"):
                p = os.path.join(d, s)
                for f in os.listdir(p):
                    os.remove(os.path.join(p, f))
                os.rmdir(p)


def depth_to_root(path):
    rel = os.path.relpath(os.path.dirname(path), ROOT)
    return rel.count(os.sep) + 1


ROOT_LINE = "_RY_ROOT = __import__(\"os\").path.normpath(__import__(\"os\").path.join(__import__(\"os\").path.dirname(__import__(\"os\").path.abspath(__file__))%s))  # F7-04: repo root\n"


def rewrite_script(path):
    src = open(path, encoding="utf-8").read()
    out = src
    # 1) the old absolute path of an earlier checkout -> the repo's SourceArt folder
    lit = re.compile(r'r"' + re.escape(OLD_ABS) + r'([^"]*)"')
    used_root = bool(lit.search(out))
    out = lit.sub(lambda m: '__import__("os").path.join(_RY_ROOT, "SourceArt", r"%s")' % m.group(1), out)
    # 2) os.path.join(..., "Content", <not Data>) built from the repo root -> "SourceArt"
    out = re.sub(r'"Content"(\s*,\s*)(?!\s|"Data")', r'"SourceArt"\1', out)
    # 3) prose that names a raw file or export folder under Content/
    out = re.sub(r'\bContent/((?:[\w\-]+/)*[\w\-<>.]+\.(?:fbx|png|wav|obj|glb|jpg|jpeg|tga))', r'SourceArt/\1', out)
    out = re.sub(r'(Exports? (?:FBX files )?(?:in)?to |into |in |Writes PNGs next to the existing ones \()Content/', r'\1SourceArt/', out)
    if used_root and "_RY_ROOT =" not in out:
        lines = out.splitlines(True)
        first = next(i for i, l in enumerate(lines) if "_RY_ROOT, \"SourceArt\"" in l)
        i = first
        while i > 0 and (lines[i][:1] in (" ", "\t", ")", "]", "}") or lines[i].strip() == ""):
            i -= 1
        ups = "".join(', ".."' for _ in range(depth_to_root(path)))
        has_os = any(re.match(r"import os\b|import .*, os\b|import os,", l) for l in lines[:i])
        line = ROOT_LINE % ups
        if has_os:
            line = line.replace('__import__("os")', "os")
        lines.insert(i, line)
        out = "".join(lines)
        if has_os:
            out = out.replace('__import__("os").path.join(_RY_ROOT', "os.path.join(_RY_ROOT")
    if out != src:
        if not DRY:
            open(path, "w", encoding="utf-8", newline="").write(out)
        return True
    return False


def rewrite_tools():
    changed = []
    for d, _, files in os.walk(os.path.join(ROOT, "Tools")):
        if os.sep + "Work" in d or "__pycache__" in d or d.endswith(os.sep + "Tests"):
            continue
        for f in files:
            if f.endswith(".py") and f != os.path.basename(__file__):
                p = os.path.join(d, f)
                if rewrite_script(p):
                    changed.append(os.path.relpath(p, ROOT))
    print("scripts changed: %d" % len(changed))
    for c in changed:
        print("  " + c)


move_files()
rewrite_tools()

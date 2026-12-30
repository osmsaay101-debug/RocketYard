# Rocket Yard - G-316: which textures, materials and meshes does the game really use, and how are they set up.
#   UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -nullrhi -script=<this file>
# Roots: the maps the game opens, every /Game/ path written in Source and Config (a folder path counts for all below it).
# From the roots it follows hard and soft references. What is never reached is not in the game.
# Writes Saved/Audit316/assets.json: one row per asset (class, reached, who uses it, texture size and settings).
import unreal, json, os, re, traceback
PROJ = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
OUT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "Audit316/"; os.makedirs(OUT, exist_ok=True)
def log(s): unreal.log_warning("VV " + s)
reg = unreal.AssetRegistryHelpers.get_asset_registry()
try:
    reg.search_all_assets(True)
    opt = unreal.AssetRegistryDependencyOptions(); opt.include_hard_package_references = True; opt.include_soft_package_references = True
    f = unreal.ARFilter(package_paths=["/Game"], recursive_paths=True)
    rows = {}
    for a in reg.get_assets(f):
        p = str(a.package_name)
        if p.startswith(("/Game/Developers", "/Game/__External")): continue
        r = rows.setdefault(p, {"cls": str(a.asset_class_path.asset_name), "tags": {}})
        if r["cls"] in ("Texture2D", "TextureCube", "TextureRenderTarget2D"):
            for t in ("Dimensions", "Format", "SRGB", "CompressionSettings", "LODGroup", "MipGenSettings", "MaxTextureSize", "NeverStream", "LODBias", "AddressX", "Filter"):
                v = a.get_tag_value(t)
                if v is not None: r["tags"][t] = str(v)
    log("assets %d" % len(rows))
    # roots: paths written in code and config
    found = set(); pat = re.compile(r"/Game/[A-Za-z0-9_/\-]+")
    for base in ("Source", "Config"):
        for d, _, fs in os.walk(PROJ + base):
            for n in fs:
                if not n.endswith((".cpp", ".h", ".inl", ".ini", ".cs")): continue
                try: txt = open(os.path.join(d, n), encoding="utf-8", errors="ignore").read()
                except Exception: continue
                found.update(pat.findall(txt))
    roots = set(); folders = set()
    for s in found:
        s = s.rstrip("/")
        if s in rows: roots.add(s)
        else: folders.add(s)
    # a written path that is not an asset: a folder, or a name that gets a suffix in code. Count every asset that starts with it.
    folders -= {"/Game", "/Game/Art", "/Game/Audio", "/Game/UI", "/Game/Blueprints"}  # too wide to mean anything
    for p in rows:
        for fo in folders:
            if p.startswith(fo): roots.add(p); break
    for p in rows:
        if p.startswith("/Game/Maps/Main") or p == "/Game/Maps/TestMaps/Map_MainMenu": roots.add(p)
    log("roots %d (written paths %d, prefixes %d)" % (len(roots), len(found), len(folders)))
    # world partition actors of a reached map live under __ExternalActors__: pull them in through the map's own dependencies
    reach = set(); todo = list(roots); deps = {}
    while todo:
        p = todo.pop()
        if p in reach: continue
        reach.add(p)
        for d in reg.get_dependencies(p, opt) or []:
            d = str(d)
            if d.startswith("/Game/") and d not in reach: todo.append(d)
    for p in rows: rows[p]["deps"] = [str(d) for d in (reg.get_dependencies(p, opt) or []) if str(d).startswith("/Game/") and str(d) in rows]
    for p, r in rows.items():
        r["reached"] = p in reach; r["root"] = p in roots
        r["used_by"] = [str(x) for x in (reg.get_referencers(p, opt) or []) if str(x) != p]
    json.dump({"rows": rows, "prefixes": sorted(folders)}, open(OUT + "assets.json", "w"))
    n = {}
    for p, r in rows.items():
        k = r["cls"]; c = n.setdefault(k, [0, 0]); c[0] += 1; c[1] += 0 if r["reached"] else 1
    log("DONE " + json.dumps({k: v for k, v in sorted(n.items(), key=lambda kv: -kv[1][0])[:25]}))
except Exception: log("FAILED " + traceback.format_exc().replace("\n", " | "))

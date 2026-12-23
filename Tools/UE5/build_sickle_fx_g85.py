"""
G-85: what flies when the sickle cuts a cluster of corn: /Game/FX/NS_Sickle_CornCut and its sprite material /Game/FX/M_Sickle_Burst.

  del Content/FX/NS_Sickle_CornCut.uasset Content/FX/M_Sickle_Burst.uasset          (C++ holds them: they cannot be made again in place)
  UnrealEditor.exe RocketYard.uproject -ExecCmds="py <full path>/Tools/UE5/build_sickle_fx_g85.py" -EnablePlugins=ToolsetRegistry,NiagaraToolsets -RenderOffscreen -unattended -nosplash

It has to be the editor, not a commandlet: Niagara compiles while the editor ticks, and a system saved before that does not run. It closes itself.
Then once more with the word check behind the script's name: it plays the burst, reads its particles back and saves it with its finished scripts.
The two plugins are the engine's own calls for editing Niagara; they are switched on for this run only, the project does not need them.

One emitter on the CPU, 24 particles in one burst, at most 1.6 s, fixed bounds:
  9 torn pieces of leaf (SM_Farm_CornShred) that are thrown the way of the sweep, brake at once, then sway and turn slowly down
  9 green chips of the stalk (SM_Farm_CornChip) that fly and drop
  3 thin puffs of yellow pollen and 3 drops of sap (sprites, lit like the dust of the axe)
User.Dir     the way of the sweep, in the space of the component (the game spawns it unturned: the world's); any length, 0 = to all sides
User.Amount  1 = all of it, 0.5 = half; never more than 26 particles
The place is the middle of the cut plant, 41 cm above the ground, as ADenseCornfieldManager::PlayCut spawns it. The ground is taken as flat there.
The path of a particle is one formula of its age (thrown, braked by the air, sinking), so nothing is stepped and nothing collides.
"""
import json
import sys
import time
import traceback

import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
FARM, FX = "/Game/Art/MapOverhaul/Farm/", "/Game/FX"
NS, MAT = FX + "/NS_Sickle_CornCut", FX + "/M_Sickle_Burst"
FLOOR = -39.0
log = lambda s: unreal.log_warning("VV [G85] " + str(s))
ref = lambda path: {"refPath": path if "." in path else path + "." + path.rsplit("/", 1)[-1]}

BURST = """
float2 p = UV * 2.0 - 1.0;
float r = length(p), n = Macro.r * 0.55 + Macro.g * 0.45;
// a puff of pollen, frayed at the rim
float full = 1.0 - r + (n - 0.5) * 0.9 * smoothstep(0.05, 0.75, r);
float puff = smoothstep(0.02, 0.60, full) * lerp(0.6, 1.0, smoothstep(0.25, 0.7, n)) * smoothstep(1.0, 0.80, r);
// a drop of sap, brighter where the sky is in it
float drop = smoothstep(0.98, 0.80, r);
float shine = smoothstep(0.42, 0.15, length(p - float2(-0.28, -0.34)));
Alpha = saturate(lerp(puff, drop, Drop) * PC.a);
return lerp(PC.rgb * lerp(1.0, 1.35, saturate(n + 0.4 - UV.y)), PC.rgb * (0.75 + 0.9 * shine) + 0.25 * shine, Drop);
"""


def do_mat():
    if EAL.does_asset_exist(MAT):
        return log("%s is there already" % MAT)
    folder, name = MAT.rsplit("/", 1)
    m = TOOLS.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    for k, v in dict(blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL,
                     two_sided=True, used_with_niagara_sprites=True).items():
        m.set_editor_property(k, v)

    def node(cls, x, y, **props):
        e = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def custom(code, kind, x, y, outs, *links):
        c = node("Custom", x, y, code=code, output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % kind))
        ins = []
        for n, _, _ in links:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", n)
            ins.append(i)
        c.set_editor_property("inputs", ins)
        more = []
        for n in outs:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", n)
            o.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
            more.append(o)
        c.set_editor_property("additional_outputs", more)
        for n, e, pin in links:
            join(e, pin, c, n)
        return c

    def join(e, pin, to, into):                                                                   # pin: its name, or the names it may have
        names = pin if isinstance(pin, tuple) else (pin,)
        assert any(MEL.connect_material_expressions(e, k, to, into) for k in names), (e.get_name(), names, into)

    uv, dyn, color = node("TextureCoordinate", -1300, 0), node("DynamicParameter", -1300, 200), node("ParticleColor", -900, 300)
    first, second = ("Param1", "Param 1", "R", ""), ("Param2", "Param 2", "G")                  # of the emitter: 1 = a drop, a random number
    at = custom("return (UV - 0.5) * 0.42 + float2(Rnd * 7.13, Rnd * 3.71);", 2, -1100, -200, (), ("UV", uv, ""), ("Rnd", dyn, second))
    macro = node("TextureSample", -900, -200, texture=unreal.load_asset("/Game/Art/DormIsland/Textures/T_Dorm_Macro"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    assert MEL.connect_material_expressions(at, "", macro, "UVs")
    rgba = node("AppendVector", -700, 300)
    join(color, ("RGB", ""), rgba, "A")
    join(color, ("A", "Alpha"), rgba, "B")
    c = custom(BURST, 3, -450, 0, ("Alpha",), ("UV", uv, ""), ("Macro", macro, "RGB"), ("PC", rgba, ""), ("Drop", dyn, first))
    far = custom("return lerp(14.0, 0.6, Drop);", 1, -450, 300, (), ("Drop", dyn, first))
    fade = node("DepthFade", -200, 200)
    assert MEL.connect_material_expressions(c, "Alpha", fade, "Opacity") and MEL.connect_material_expressions(far, "", fade, "FadeDistance")
    assert MEL.connect_material_property(c, "return", P.MP_BASE_COLOR) and MEL.connect_material_property(fade, "", P.MP_OPACITY)
    assert MEL.connect_material_property(node("Constant", -200, 400, r=0.8), "", P.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_asset(MAT, only_if_is_dirty=False)
    log("%s made" % MAT)


# ---------------------------------------------------------------- the engine's Niagara calls
for mod in ("NiagaraEditor", "ToolsetRegistry", "NiagaraToolsets"):
    unreal.load_module(mod)
SET = "NiagaraToolsets.NiagaraToolset_System"
fails = []


def call(tool, **k):
    r = unreal.ToolsetRegistry.execute_tool(SET, tool, json.dumps(k))
    if r is None or r.get_editor_property("error"):
        fails.append(tool)
        log("%s FAILED: %s   %s" % (tool, r and str(r.get_editor_property("error"))[:700], json.dumps(k)[:300]))
        return None
    if not r.get_editor_property("is_complete"):
        return log("%s is not finished yet" % tool)
    v = r.get_editor_property("value")
    v = json.loads(v) if v else None
    return v.get("returnValue", v) if isinstance(v, dict) else v


S = {"float": "/Script/Niagara.NiagaraFloat", "int": "/Script/Niagara.NiagaraInt32", "vec2": "/Script/CoreUObject.Vector2f", "vec3": "/Script/CoreUObject.Vector3f",
     "vec4": "/Script/CoreUObject.Vector4f", "pos": "/Script/Niagara.NiagaraPosition", "quat": "/Script/CoreUObject.Quat4f", "color": "/Script/CoreUObject.LinearColor"}
ZERO = {"float": {"value": 0.0}, "int": {"value": 0}, "vec2": dict(x=0, y=0), "vec3": dict(x=0, y=0, z=0), "vec4": dict(x=0, y=0, z=0, w=0),
        "pos": dict(x=0, y=0, z=0), "quat": dict(x=0, y=0, z=0, w=1), "color": dict(r=1, g=1, b=1, a=1)}
E = "Burst"


def item(script="", module="", inputs=(), renderer=-1, emitter=E):
    return {"system": ref(NS), "emitterName": emitter, "scriptName": script, "moduleName": module, "rendererIndex": renderer, "inputNameStack": list(inputs)}


def hlsl(script, module, name, code):
    call("SetStackInputData", stackInputRef=item(script, module, [name]),
         inputData={"struct": ref("/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression"), "value": {"hlslExpression": " ".join(code.split())}})


def params(script, *rows):
    m = call("AddSetParametersModule", moduleLocationRef=item(script),
             parameters=[{"variable": {"name": n, "type": {"classStructOrEnum": ref(S[t])}}, "defaultValue": {"struct": ref(S[t]), "value": ZERO[t]}} for n, t, _ in rows])
    if m:
        have = [i["name"] for i in m["inputs"]]
        for n, _, code in rows:
            hlsl(script, m["moduleName"], n if n in have else n.split(".", 1)[1], code)


def option(script, module, name, shown, emitter=E):
    """a choice of a module by the name the editor shows for it"""
    at = item(script, module, [name], emitter=emitter)
    now = call("GetStackInputData", stackInputRef=at)
    enum = now["value"]["enum"]["refPath"]
    for k in range(12):
        if unreal.load_object(None, enum) and now["value"]["displayName"] != shown:
            call("SetStackInputData", stackInputRef=at, inputData={"struct": now["struct"], "value": {"enum": ref(enum), "enumName": "NewEnumerator%d" % k, "displayName": shown}})
            now = call("GetStackInputData", stackInputRef=at)
    log("%s %s = %s" % (module, name, now["value"]))


def do_system():
    if EAL.does_asset_exist(NS):
        return log("%s is there already: delete the file first" % NS)
    folder, name = NS.rsplit("/", 1)
    call("CreateNiagaraSystem", assetName=name, assetPath=folder, templateSystem=ref("/Niagara/DefaultAssets/DefaultSystem"))
    call("AddUserVariables", system=ref(NS), variablesToAdd=[
        {"name": "User.Dir", "type": {"classStructOrEnum": ref(S["vec3"])}, "description": "The way of the sweep", "defaultValue": {"struct": ref(S["vec3"]), "value": dict(x=1, y=0, z=0)}},
        {"name": "User.Amount", "type": {"classStructOrEnum": ref(S["float"])}, "description": "1 = the whole burst", "defaultValue": {"struct": ref(S["float"]), "value": {"value": 1.0}}}])
    for e in call("GetSystemSummary", system=ref(NS))["emitters"]:                               # the template comes with a fountain
        call("RemoveEmitter", emitterToRemove=item(emitter=e["emitterName"]))
    t = call("AddEmitter", system=ref(NS), templateEmitter=ref("/Niagara/DefaultAssets/Templates/Emitters/Minimal"), emitterName=E)
    # InterpolatedSpawnMode stays as the template has it: set from here only the flag changes, not the type of the spawn script, and then not one particle comes
    box = {"Min": {"X": -330, "Y": -330, "Z": -60}, "Max": {"X": 330, "Y": 330, "Z": 180}, "IsValid": 1}
    call("SetEmitterData", emitter=item(), emitterData={"propertyValues": json.dumps({"bLocalSpace": True, "SimTarget": "CPUSim", "CalculateBoundsMode": "Fixed", "FixedBounds": box})})
    for part in ("emitterUpdateScript", "particleSpawnScript", "particleUpdateScript"):
        log("%s: %s" % (part, [m["moduleName"] for m in t[part]["modules"]]))
    for m in t["particleUpdateScript"]["modules"]:
        if m["moduleName"] != "ParticleState":
            call("RemoveModule", moduleToRemove=item("ParticleUpdateScript", m["moduleName"]))
    # once, all at the same moment
    log("system state: %s" % json.dumps(call("GetStackInputSchema", inputReference=item("SystemUpdateScript", "SystemState", ["Loop Behavior"], emitter="")))[:1500])
    option("SystemUpdateScript", "SystemState", "Loop Behavior", "Once", emitter="")
    call("SetStackInputData", stackInputRef=item("SystemUpdateScript", "SystemState", ["Loop Duration"], emitter=""), inputData={"struct": ref(S["float"]), "value": {"value": 1.6}})
    call("AddModule", moduleLocationRef=item("EmitterUpdateScript"), moduleAsset=ref("/Niagara/Modules/Emitter/SpawnBurst_Instantaneous"))     # its count: see steps()

    # which of the four it is: x leaf, y chip, z pollen, w drop
    n = "fmod((float)ExecIndex(), 8.0)"
    params("ParticleSpawnScript",
           ("Particles.Is", "vec4", """float4((%s < 0.5 || abs(%s - 3.0) < 0.5 || abs(%s - 5.0) < 0.5) ? 1.0 : 0.0, (abs(%s - 1.0) < 0.5 || abs(%s - 4.0) < 0.5 || abs(%s - 6.0) < 0.5) ? 1.0 : 0.0,
                                       abs(%s - 2.0) < 0.5 ? 1.0 : 0.0, %s > 6.5 ? 1.0 : 0.0)""" % ((n,) * 8)),
           ("Particles.RndA", "vec4", "float4(rand(1.0), rand(1.0), rand(1.0), rand(1.0))"),
           ("Particles.RndB", "vec4", "float4(rand(1.0), rand(1.0), rand(1.0), rand(1.0))"))
    of = lambda leaf, chip, pollen, drop: "dot(Particles.Is, float4(%s, %s, %s, %s))" % tuple(float(v) for v in (leaf, chip, pollen, drop))
    A, B = "Particles.RndA", "Particles.RndB"
    params("ParticleSpawnScript",
           ("Particles.Lifetime", "float", of(1.22, 0.75, 0.80, 0.55) + " + %s.x * " % A + of(0.36, 0.35, 0.40, 0.25)),
           ("Particles.Start", "vec3", "float3((%s.y - 0.5) * 86.0, (%s.z - 0.5) * 86.0, %s + %s.w * %s)" % (A, A, of(-12, -24, 0, -25), A, of(58, 16, 55, 5))),
           ("Particles.V0", "vec3", "User.Dir / max(length(User.Dir), 0.001) * (%s + %s.x * %s) + float3((%s.y - 0.5) * %s, (%s.z - 0.5) * %s, %s + %s.w * %s)" % (
               of(150, 110, 40, 170), B, of(230, 230, 60, 170), B, of(240, 260, 90, 170), B, of(240, 260, 90, 170), of(80, 110, 20, 120), B, of(210, 210, 50, 120))),
           ("Particles.Drag", "float", of(3.2, 1.2, 3.5, 0.8)),
           ("Particles.Sink", "float", of(78, 817, 5, 1225)),                                     # what it falls at in the end: gravity / drag for chip and drop
           ("Particles.Axis", "vec3", "float3({b}.y - 0.5, {a}.z - 0.5, 0.7 * {b}.w - 0.33) / max(length(float3({b}.y - 0.5, {a}.z - 0.5, 0.7 * {b}.w - 0.33)), 0.001)".format(a=A, b=B)),
           ("Particles.Spin", "float", "(%s.w - 0.5) * %s" % (A, of(15, 44, 0, 0))),
           ("Particles.Sway", "float", "(0.6 + 0.8 * %s.x) * %s" % (B, of(13, 0, 3, 0))),
           ("Particles.BaseSize", "float", of(1.0, 1.2, 24, 1.4) + " + %s.y * " % A + of(1.1, 1.3, 20, 1.0)),
           ("Particles.MeshIndex", "int", "(int)(Particles.Is.y + 0.5)"),
           ("Particles.VisibilityTag", "int", "(int)(Particles.Is.z + Particles.Is.w + 0.5)"),
           ("Particles.DynamicMaterialParameter", "vec4", "float4(Particles.Is.w, %s.x, 0.0, 0.0)" % A))

    # where it is at its age: thrown and braked (Way), sinking, swaying
    params("ParticleUpdateScript",
           ("Particles.Way", "float", "(1.0 - exp(-Particles.Drag * Particles.Age)) / Particles.Drag"),
           ("Particles.Beat", "float", "(5.0 + 2.5 * %s.z) * Particles.Age + 6.283 * %s.x" % (B, A)))
    swing = "Particles.Sway * min(Particles.Age * 2.5, 1.0)"
    params("ParticleUpdateScript",
           ("Particles.Position", "pos", """float3(Particles.Start.x + Particles.V0.x * Particles.Way + cos(6.283 * {a}.x) * sin(Particles.Beat) * {s},
                                                   Particles.Start.y + Particles.V0.y * Particles.Way + sin(6.283 * {a}.x) * sin(Particles.Beat) * {s},
                                                   max(Particles.Start.z + Particles.V0.z * Particles.Way - Particles.Sink * (Particles.Age - Particles.Way) + 0.3 * cos(2.0 * Particles.Beat) * {s}, {f} + 2.0 * {b}.x))
                                            """.format(a=A, b=B, s=swing, f=FLOOR)),
           ("Particles.Half", "float", "3.1416 * {b}.w + 0.5 * Particles.Spin * (1.0 - exp(-1.1 * Particles.Age)) / 1.1 + 0.03 * Particles.Sway * sin(Particles.Beat + 0.9)".format(b=B)))
    end = "min((1.0 - Particles.NormalizedAge) * 6.0, 1.0)"
    params("ParticleUpdateScript",
           ("Particles.MeshOrientation", "quat", "float4(Particles.Axis * sin(Particles.Half), cos(Particles.Half))"),
           ("Particles.Scale", "vec3", "float3(1.0, 1.0, 1.0) * Particles.BaseSize * min(0.35 + Particles.Age * 14.0, 1.0) * %s" % end),
           ("Particles.SpriteSize", "vec2", "float2(1.0, 1.2) * Particles.BaseSize * (Particles.Is.z * (0.55 + 0.95 * Particles.NormalizedAge) + Particles.Is.w)"),
           ("Particles.SpriteRotation", "float", "Particles.Is.z * (360.0 * %s.x + 30.0 * Particles.Age)" % A),
           ("Particles.Color", "color", "float4(lerp(float3(0.80, 0.58, 0.15), float3(0.66, 0.76, 0.34), Particles.Is.w), "
                                        "Particles.Is.z * 0.34 * min(Particles.Age * 14.0, 1.0) * (1.0 - Particles.NormalizedAge) + Particles.Is.w * 0.8 * %s)" % end))

    # what draws it
    call("SetRendererData", renderer=item(renderer=0), rendererData={"propertyValues": json.dumps({"Material": ref(MAT), "RendererVisibility": 1, "SortMode": "None", "bCastShadows": False})})
    call("AddRenderer", newRendererLocation=item(), rendererClass=ref("/Script/Niagara.NiagaraMeshRendererProperties"))
    call("SetRendererData", renderer=item(renderer=1), rendererData={"propertyValues": json.dumps({
        "Meshes": [{"Mesh": ref(FARM + "SM_Farm_" + m)} for m in ("CornShred", "CornChip")], "RendererVisibility": 0, "bCastShadows": False})})
    call("SetSystemData", system=ref(NS), systemData={"propertyValues": json.dumps({"bFixedBounds": True, "FixedBounds": box,
                                                                                               "PoolPrimeSize": 6, "MaxPoolSize": 24})})     # made ready when the level starts, not at the first cut


def play(tag, way, amount):
    """one burst as the game plays it (CornfieldMowing.cpp: PlayCut), read back from the simulation"""
    L, world = unreal.NiagaraSimCacheFunctionLibrary, unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    c = unreal.NiagaraFunctionLibrary.spawn_system_at_location(world, unreal.load_asset(NS), unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0), unreal.Vector(1, 1, 1), False, False, unreal.NCPoolMethod.NONE, False)
    c.set_variable_vec3("Dir", unreal.Vector(*way))
    c.set_variable_float("Amount", amount)
    t0 = time.time()
    while not c.is_active() and time.time() - t0 < 25:
        c.activate(True)
        yield
    lo, hi, most, last, first, mean = [1e9] * 3, [-1e9] * 3, 0, 0, None, None
    for f in range(1, 121):
        cache = L.create_niagara_sim_cache(world)
        got = c.is_active() and L.capture_niagara_sim_cache_immediate(cache, unreal.NiagaraSimCacheCreateParameters(), c, True, 1 / 60)
        ps = [(p.x, p.y, p.z) for p in cache.read_position_attribute("Position", E)] if got else []
        if not ps:
            break
        if f == 1:
            kinds, life = [(q.x, q.y, q.z, q.w) for q in cache.read_vector4_attribute("Is", E)], cache.read_float_attribute("Lifetime", E)
            log("%s: leaves, chips, pollen, drops %s; lifetimes %.2f .. %.2f s" % (tag, [round(sum(k[i] for k in kinds)) for i in range(4)], min(life), max(life)))
        now = [sum(p[i] for p in ps) / len(ps) for i in range(3)]
        first, mean = first or now, now if f <= 24 else mean
        most, last = max(most, len(ps)), f
        for p in ps:
            lo, hi = [min(a, b) for a, b in zip(lo, p)], [max(a, b) for a, b in zip(hi, p)]
    log("%s: most %d particles, the last one gone after %.2f s, active then %s, places %s .. %s, the middle moved %s in 0.4 s" % (
        tag, most, last / 60, c.is_active(), [round(v) for v in lo], [round(v) for v in hi], [round(b - a) for a, b in zip(first or [0] * 3, mean or [0] * 3)]))
    c.destroy_component(c)
    return most


def report():
    v = call("GetSystemSummary", system=ref(NS))
    log("emitters %s, user %s" % ([(e["emitterName"], e["simTarget"], len(e["rendererClasses"])) for e in v["emitters"]], [(u["name"], u["defaultValue"]["value"]) for u in v["userVariables"]]))
    for k, tool, at, want in (("emitter", "GetEmitterData", {"emitterRef": item()}, ("bLocalSpace", "SimTarget", "InterpolatedSpawnMode", "CalculateBoundsMode", "FixedBounds")),
                              ("system", "GetSystemData", {"system": ref(NS)}, ("bFixedBounds", "FixedBounds", "EffectType", "WarmupTime", "PoolPrimeSize", "MaxPoolSize"))):
        p = json.loads(call(tool, **at)["propertyValues"])
        log("%s: %s" % (k, {n: p[n] for n in want}))


def compiled():
    """waits for Niagara's compiler and tells what it said"""
    state, t0 = unreal.ToolsetRegistry.execute_tool(SET, "GetSystemCompileState", json.dumps({"system": ref(NS)})), time.time()
    while not state.get_editor_property("is_complete") and time.time() - t0 < 70:
        yield
    v = state.get_editor_property("value")
    v = json.loads(v) if v else {}
    v = v.get("returnValue", v)
    log("compiled in %.1f s: %s, errors %s, warnings %s" % (time.time() - t0, v.get("aggregateStatus"), v.get("bHasErrors"), v.get("bHasWarnings")))
    for q in v.get("scripts", []):
        for e in q["compileEvents"]:
            if e["severity"] in ("Warning", "Error"):
                log("  %s %s %s: %s" % (e["severity"], q["emitterName"], q["scriptName"], e["message"][:400]))


CHECK = "check" in sys.argv                                                                       # now: in the ticks the arguments are gone


def count():
    hlsl("EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Count", "(int)(min(max(User.Amount, 0.0), 1.08) * 24.0 + 0.5)")


def steps():
    """one step in each tick of the editor, so that Niagara can compile between them"""
    if not CHECK:
        do_mat()
        do_system()
        yield from compiled()
        count()
        yield from compiled()
        report()
        EAL.save_asset(NS, only_if_is_dirty=False)
    else:                                                                                         # in an editor of its own: the one that built it still plays what it compiled on the way
        yield from play("the first after loading", (1, 0, 0), 1.0)
        most = yield from play("Dir x", (1, 0, 0), 1.0)
        assert 0 < most <= 26, "the burst is empty or too big"
        yield from play("Dir -y", (0, -1, 0), 1.0)
        yield from play("Amount 0.5", (1, 0, 0), 0.5)
        yield from play("Amount 5", (1, 0, 0), 5.0)
        EAL.save_asset(NS, only_if_is_dirty=False)                                                # with its finished scripts
        call("SetStackInputData", stackInputRef=item("EmitterUpdateScript", "SpawnBurst_Instantaneous", ["Spawn Count"]), inputData={"struct": ref("/Script/Niagara.NiagaraInt32"), "value": {"value": 24}})
        yield from compiled()
        count()                                                                                   # and compiled anew, not saved
        yield from compiled()
        yield from play("compiled anew", (1, 0, 0), 1.0)
    log("done, %d calls failed %s" % (len(fails), fails))


def tick(_):
    if work.gi_running:                                                                           # a progress window ticks the editor from inside a step
        return
    try:
        next(work)
    except BaseException as e:
        if not isinstance(e, StopIteration):
            log("BROKE: " + traceback.format_exc()[-1500:].replace("\n", " | "))
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()


work = steps()
handle = unreal.register_slate_post_tick_callback(tick)

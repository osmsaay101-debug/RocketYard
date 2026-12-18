---
name: rocketyard-tactile-minigame
description: "Use when building or changing any Rocket Yard minigame (rocket bolt/weld/fuel, cave weak spot / diamond, cell lock pick, cooking, arm wrestle, dice, fishing, mining, wood, smelting, farm mole): how to make it a first-person, in-world, hands-on interaction on the shared tactile base (Source/RocketYard/Tactile) instead of a 2D timing bar, with server-authoritative judging, throttled RPCs, replicated state for other players and null-safe FX."
metadata:
  version: "1.0.0"
  engine: "5.8"
  project: "Rocket Yard (G-15)"
---

# Rocket Yard tactile minigames

The rule: **no 2D needle / timing bar as the main game.** The player stands at the thing, looks at it with the mouse,
works it with the mouse buttons, and the *world* answers: the bolt turns and sinks, the seam glows and cools, the
needle on the gauge moves, the fish pulls the line, the mole lifts its head. A small HUD line (hint / progress) is
fine; a modal widget that takes the input is not.

## 1. The shared base (already in the code, use it)

`Source/RocketYard/Tactile/`
- `RYTactileStation.h` - `IRYTactileStation` (C++ only) + `ERYTactileAction {Press, Release, AltPress, AltRelease, Cancel}`,
  `ERYTactileEndReason {Finished, Cancelled, TooFar, Interrupted}`, `FRYTactileAim {ViewLoc, ViewDir, ViewRot}` with
  `DistanceToRay(P, MaxRange)`, `ClosestPointTo(P)`, `HitPlane(Point, Normal, OutHit)`.
- `RYTactileComponent.h` - `URYTactileComponent` on every `ACH_Prisoner` (`GetTactileComponent()`):
  - server: `ServerBeginSession(Station)`, `ServerEndSession(Reason)`, `IsPrimaryHeld()`, `IsAltHeld()`,
    `GetPrimaryPressTime()`, `GetAim()` (the **server's own** view: camera location + control rotation);
  - replicated `ActiveStation` (everyone sees who works where; late joiners too);
  - owning client: `LocalShowHeldProp(Mesh, Mat, RelLoc, RelRot, SizeCm)` (a prop in front of the camera, the tool is
    put away automatically), `LocalSetPropJiggle(0..1)`, `LocalKickProp(x)`, `LocalHitStop(s)`;
  - checks done for you on every input: owner, station == ActiveStation, not tased, range
    (`TactileRange()` + 60 from `TactileAnchor()`, server measure), rate (`MinInputInterval` 0.03 s; releases never dropped);
    a 5 Hz server check ends the session when the player walks off / is tased / the station is gone.
  - Tests: `Debug_LocalInput(int)` (0 Press, 1 Release, 2 AltPress, 3 AltRelease, 4 Cancel) runs the real client path.
- `RYTactileFX.h` - `URYTactileFX` (cosmetic, local, no-op on a dedicated server):
  `Burst(Ctx, Loc, Normal, FRYBurstParams::Sparks()/WeldSparks()/Dust()/Steam()/Smoke()/Chips(Color)/Splash()/Embers(), OptionalNiagara)`,
  `Flash(Ctx, Loc, Color, Intensity, Radius, Duration, Flicker)`, `Sound(Ctx, OptionalAsset, ERYProcSfx::Ratchet/Click/Hiss/Arc/Sizzle/Crack/Thud/Squeak/Rustle/Splash/Pump/Strain, Loc, Vol, Pitch)`
  (procedural fallback sound when the asset is null), `Kick(Prisoner, Scale)` (camera shake, local player only),
  `HitStop(Prisoner, Seconds, Kick)`, `Paint(MeshComp, Color, Glow)` (MID on `M_BoatGlow` when Glow>0, else `BasicShapeMaterial`).
- `RYTactileTestStation.*` + `Tools/Tests/test_g15_tactile_base.py` - the reference implementation and test.

[E] / [Esc] while working = step back (handled by the base). LMB/RMB go to the station instead of the tools.

## 2. How a station is written

```cpp
class AMyStation : public AActor, public IInteractableInterface, public IRYTactileStation
// Interact_Implementation (server): own checks (who may, cooldown, item needed) then
//   URYTactileComponent::FindFor(Interactor)->ServerBeginSession(this);
// TactileServerInput(PC, Action, Aim): judge with Aim (server view) and the server clock; update replicated state.
// Continuous work (hold to weld / pump / reel): tick on the server while Comp->IsPrimaryHeld(), sample GetAim()
//   there (no RPC per tick!). Throttle any client RPC you still need to >= 0.15 s.
// TactileServerEnded: clean the per-player record.
// TactileLocal*: cosmetics only (held prop, aim highlight, local predicted sound). Never decide a result there.
```
- Replicate **state**, not events, for what others must see (progress, heat, angle, stage): `ReplicatedUsing` + an OnRep
  that drives meshes / MIDs / lights. Use an `Unreliable NetMulticast` only for one-off FX (sparks, a crack).
- Every asset slot is `UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="RocketYard|FX")` (`UNiagaraSystem*`,
  `USoundBase*`, `UStaticMesh*`), may be null, and has a code fallback (engine basic shapes + `URYTactileFX`).
- Keep the existing UFUNCTION / property names the tests use (see section 4); add new ones next to them.
- Keep the 2D widget only where it is still needed for something else (e.g. the rocket's seat purchase panel) or
  as a test opener; it must not be the way the game is played.

## 3. The designs (G-15)

**Rocket (ARocketSiteBase)** - [E] at the site with a part ready begins a session (the seat panel stays on the console).
In-world on the site: a panel with 4 bolts, a weld seam (row of bead meshes along a spline / line), a fuel nozzle +
gauge (dial + needle mesh).
- Bolt: aim at the glowing bolt, LMB = one ratchet turn; the bolt turns and sinks a step (replicated BoltsDone).
  Too fast (< BoltMinInterval) strips the thread: sparks, bolt pops back up, counter to 0. Ratchet sound per turn.
- Weld: hold LMB, aim at the seam; the server samples the aim while held and advances the bead index when the aim is
  within ~12 cm of the next bead and moving forward; aiming at one spot too long overheats (hiss, smoke, progress
  stalls); leaving the seam cuts the arc. Beads glow orange-white (MID Glow) and cool to dark metal over 2-4 s;
  a blue-white flickering point light at the tip, weld sparks, arc sound.
- Fuel: hold LMB on the nozzle; the gauge needle (replicated Fuel) climbs, the hose trembles (prop jiggle), the pump
  sound rises; past FuelMax: steam burst + hiss and reset; release in the green band (FuelMin..FuelMax) to finish.
- Keep `HandleAssemblyInput`, `Server_RocketAssemblyInput`, `GetAssemblyProgressFor`, the widget's `SetAssemblyKey`
  working (tests drive them).

**Farm (AFarmCropPlot / AFarmMole / ADenseCornfieldManager)** - no tilling / watering / hoe harvest loop: the plots
stay ready (or become scenery); the player only picks corn (ACornStalkHarvestActor) and weed. The mole: server
states Sprinting (2-3 s, clearly slower than a running player) -> PausedPeek (1.2-1.8 s, head and the glowing stolen
item up = the window to hit it) -> Sprinting...; at the end of its life Burrowing (2.5-3 s, dirt fountain + loud dig
sound, still hittable) then it dives in and is gone (no instant Destroy). Visible dirt trail (pooled ISM mounds that
fade), dust puffs, the corn parts along its path (MPC_Farm vectors the corn WPO reads), squeaks / rustle / dig sounds.
A hit drops the exact stolen item.

**Cave (ACaveWorkNode / ACaveEmbeddedFindActor)** - Weak spot: glowing crack marks on the rock itself (seeded spots on
the node's surface), hit them with the pickaxe swing (the server's own swing trace gives the hit point; the server
compares it with the current spot), chips + sparks + hit-stop + kick, a rising tone per good hit; misses make noise.
Diamond: 4 lock stones around the diamond in the rock, break them in order with the pickaxe; hitting the diamond
itself = crack warning (shake, flash) and a miss; the server judges every hit (no client-sent result list).

**Prison** - Lock pick (ASolitaryCell): a 3D lock in front of the camera (cylinder + pick + tension wrench props); the
pick angle follows the mouse (control rotation relative to the session start, server-side); the server holds a hidden
sweet angle per pin; RMB applies tension, LMB sets the pin: within tolerance = pin set (click), forcing at a wrong angle
raises a break risk (tremble, strain sound). Cooking (ACookingSpot): the fish on the pan changes colour raw -> golden ->
black and smokes more over the replicated cook time; LMB flips at the right moment (server elapsed time), sizzle.
Arm wrestle (AArmWrestleTable): LMB taps push, RMB braces against the opponent's surge (server waves), the replicated
balance tilts the arms / table, strain tremble and grunts. Dice (ADiceDealer): look at a chip stack (25/50/100) and
LMB to bet; the server rolls, every machine animates the dice tumbling on the table and settling on the server faces.

**Work** - Fishing: the hooked fish pulls left / right (server-simulated, replicated); counter by aiming the other way
(server view yaw vs the line), the line tension rises when you reel against the pull; too much tension snaps the line;
rod bends, splashes, reel clicks. Mining (AMineOreNode): glowing vein spots on the ore; a pick hit near a spot is a
strong hit (more damage, hit-stop, bigger chips). Wood (AChoppableTree): the notch deepens visibly with every hit,
wood chips fly, the last hit crack + fall shake. Smelting (ASmeltingFurnace): a bellows next to the furnace: hold LMB to
pump, the heat (replicated) rises; smelting only advances in the right heat band; too hot = sparks / smoke and it
stalls; the ember light glows with the heat.

## 4. Do not break (tests call these by name)

`SetAssemblyKey`, `server_rocket_assembly_input`, `get_assembly_progress_for`, `Debug_ClickAt`, `Debug_SendRawClick`,
`get_weak_spot_rect_for`, `get_server_weak_hits/misses`, `is_dig_active`, `K2_TestWeakSpot`, `K2_TestDiamondExtract`,
`open_work_mini_game`, `open_rocket_assembly`, `open_dice`, `Server_ReportReel`, `ApplySlapFromHolder`, `ApplyAxeHit`,
`apply_pickaxe_hit`, `harvest_click_min_interval`, `server_harvest_click`, `get_harvest_sequence`, `get_grip_for`,
`is_cramped_for`, `SendMiniGameInputLater`/`Server_MiniGameInput`; widget class prefixes WBP_RocketAssembly,
WBP_WorkMiniGame, WBP_PrisonMiniGame, WBP_CaveWeakSpot, WBP_CaveDiamond (test_f2_04). If a rule changes on purpose,
update the test in the same commit and say why.

## 5. Build and test

- `Build.bat RocketYardEditor Win64 Development -Project=<path>/RocketYard.uproject -WaitMutex` - 0 errors before commit.
- `PIE_PLAYERS=2 bash Tools/Tests/run_pie_test.sh Tools/Tests/<test>.py` (host + client); `run_smoke_test.ps1`.
- Drive inputs through the real path: `RYTestLibrary.call_later(obj, "Func args", delay)` (Python's script guard
  would run RPCs locally), [E] via `call_later(actor, "Interact <controller path>")`.
- One system per commit: `feat(k3): ... [G-15]`; commit the DLL with the code.

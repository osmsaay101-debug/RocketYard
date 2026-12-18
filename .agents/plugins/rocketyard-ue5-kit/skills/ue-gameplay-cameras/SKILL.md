---
name: ue-gameplay-cameras
description: "Use when adding camera feedback to gameplay in C++: camera shakes (UCameraShakeBase, UCameraShakePattern, ULegacyCameraShake, wave/perlin patterns), ClientStartCameraShake, world shakes with falloff, FOV punches, hit-stop via CustomTimeDilation, or tuning how hits, landings, explosions and tool impacts feel through the camera."
metadata:
  version: "1.0.0"
  engine: "5.8"
---

# UE Gameplay Cameras (shakes, FOV punch, hit-stop)

Target engine: **UE 5.8**. Camera feedback is purely cosmetic and local: it runs on the owning client's `APlayerCameraManager`. The server decides *that* something happened; each client decides *how it looks*.

## Shake class model (5.x)

```
UCameraShakeBase                 the class you start; owns a RootShakePattern
  └── UCameraShakePattern        does the math
        ├── UWaveOscillatorCameraShakePattern   sine oscillation (classic)
        ├── UPerlinNoiseCameraShakePattern      noise rattle
        ├── USequenceCameraShakePattern         plays a camera anim sequence
        └── UCompositeCameraShakePattern        several patterns at once
ULegacyCameraShake               old UMatineeCameraShake params (Oscillation, FOV, AnimSeq) — only for porting
```

`UCameraShakeBase` lives in `Camera/CameraShakeBase.h` (module `Engine`). The wave/perlin/sequence/composite patterns live in the **EngineCameras** plugin: add `"EngineCameras"` to `PublicDependencyModuleNames` if you reference them from C++. `ULegacyCameraShake` is in `Shakes/LegacyCameraShake.h` (also EngineCameras) and is kept for migration — write new shakes as patterns.

## Custom pattern in C++

```cpp
UCLASS()
class UMyKickPattern : public UCameraShakePattern
{
    GENERATED_BODY()
public:
    UPROPERTY(EditAnywhere) float Duration = 0.3f;
    UPROPERTY(EditAnywhere) float PitchDegrees = 2.f;
private:
    float Elapsed = 0.f;
    virtual void GetShakePatternInfoImpl(FCameraShakeInfo& OutInfo) const override
    {
        OutInfo.Duration = FCameraShakeDuration(Duration);
        OutInfo.BlendIn = 0.f; OutInfo.BlendOut = 0.08f;
    }
    virtual void StartShakePatternImpl(const FCameraShakePatternStartParams& P) override { Elapsed = 0.f; }
    virtual void UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& P,
                                        FCameraShakePatternUpdateResult& Out) override
    {
        Elapsed += P.DeltaTime;
        const float A = FMath::Clamp(1.f - Elapsed / Duration, 0.f, 1.f);   // linear decay
        Out.Rotation.Pitch = -PitchDegrees * A * A * P.GetTotalScale();
        Out.Flags |= ECameraShakePatternUpdateResultFlags::ApplyAsAbsolute; // optional
    }
    virtual bool IsFinishedImpl() const override { return Elapsed >= Duration; }
};

UCLASS()
class UMyKickShake : public UCameraShakeBase
{
    GENERATED_BODY()
public:
    UMyKickShake(const FObjectInitializer& OI) : Super(OI)
    {
        SetRootShakePattern(CreateDefaultSubobject<UMyKickPattern>(TEXT("Pattern")));
        bSingleInstance = true;   // restart instead of stacking
    }
};
```

`FCameraShakePatternUpdateResult` carries `Location`, `Rotation`, `FOV` and `PostProcessBlendWeight`. Use `P.GetTotalScale()` so the caller's scale and blend-in/out are respected.

## Starting shakes

```cpp
// Local player only (client-side, cheapest, most common):
if (APlayerController* PC = Cast<APlayerController>(GetController()); PC && PC->IsLocalController())
{
    PC->ClientStartCameraShake(ShakeClass, /*Scale=*/ 0.6f);   // a Client RPC; on the local PC it just runs
}

// Direct on the manager (same thing, no RPC hop):
PC->PlayerCameraManager->StartCameraShake(ShakeClass, 0.6f, ECameraShakePlaySpace::CameraLocal);

// World shake with radial falloff, plays for every local player in range:
UGameplayStatics::PlayWorldCameraShake(this, ShakeClass, Epicenter,
    /*InnerRadius=*/ 300.f, /*OuterRadius=*/ 2000.f, /*Falloff=*/ 1.f, /*bOrientShakeTowardsEpicenter=*/ false);

// Stop:
PC->PlayerCameraManager->StopAllInstancesOfCameraShake(ShakeClass, /*bImmediately=*/ false);
```

`ClientStartCameraShake` called on the **server** for a remote player's controller is a reliable Client RPC: fine for rare events, never per tick. `PlayWorldCameraShake` called on the server does nothing for remote clients — call it from a multicast or OnRep on each machine.

## FOV punch

Shake patterns can return `Out.FOV`. For a quick punch without an asset, lerp the camera component:

```cpp
// In Tick of a local-only component:
PunchAlpha = FMath::FInterpTo(PunchAlpha, 0.f, DeltaTime, 10.f);
Camera->SetFieldOfView(BaseFOV + PunchAlpha * PunchDegrees);   // call Punch() sets PunchAlpha = 1
```

Keep punches small (2–6 degrees) and clamp the final FOV. Respect the user's FOV setting as `BaseFOV`; never overwrite it with a hard value.

## Hit-stop

```cpp
// Freeze only the involved actors (safe in multiplayer, local visual only):
Target->CustomTimeDilation = 0.05f;
GetWorldTimerManager().SetTimer(HitStopHandle, FTimerDelegate::CreateWeakLambda(Target, [Target]
{
    Target->CustomTimeDilation = 1.f;
}), 0.06f, false);   // timers run on world time, so the restore is not dilated
```

- `UGameplayStatics::SetGlobalTimeDilation` is **server-authoritative world time** (replicated through `AWorldSettings`). Never use it for hit-stop in co-op: it slows every player's movement and timers.
- `CustomTimeDilation` on the local pawn affects its anim and component ticks, not the CMC prediction in a reliable way; prefer dilating the hit *target*, mesh, or tool actor.
- Always restore with a timer and also in `EndPlay`.

## Pitfalls

- Shakes do nothing on a dedicated server or for a non-local controller; guard with `IsLocalController()`.
- `bSingleInstance = false` + rapid hits stacks many instances and accumulates offsets; use single instance or scale down.
- `ECameraShakePlaySpace::World` / `UserDefined` require a rotation; `CameraLocal` is the default for first person.
- A shake whose pattern returns `Location` offsets can clip the near plane in first person; prefer rotation for FP.
- Motion-sick players: expose a "camera shake" scale in settings and multiply every `Scale` by it.

## Rocket Yard notes

- Project shake: `URYImpactCameraShake` + `URYImpactShakePattern` (`Source/RocketYard/Player/RYImpactCameraShake.h`) — dip + pitch + roll decay, `Duration 0.38`, scale sets strength. Reuse it for landings, tool hits, the rocket launch rumble (low scale, longer) before writing a new class.
- The server never "sends a shake". It replicates the **event** (OnRep counter, NetMulticast Unreliable, or a replicated state change) and each client plays the shake locally if the event is near its own pawn.
- Shake classes are optional slots: `UPROPERTY(EditDefaultsOnly, Category="RocketYard|Feel") TSubclassOf<UCameraShakeBase> HitShake;` with a fallback `if (!HitShake) HitShake = URYImpactCameraShake::StaticClass();`.
- Do not trigger shakes from per-tick server code. Rate-limit continuous sources (flamethrower, drill, welding) to one restart every 0.15–0.25 s with `bSingleInstance`.
- Hit-stop only via `CustomTimeDilation` on local cosmetic actors; never global dilation (8 players share one world clock).

## Related Skills

- `camera-systems` — first-person camera rig, view targets, focus moves
- `game-feel` — overall juice budget (sound + shake + VFX timing)
- `ue-networking-replication` — OnRep / multicast event patterns
- `input-systems` — settings for sensitivity and shake scale

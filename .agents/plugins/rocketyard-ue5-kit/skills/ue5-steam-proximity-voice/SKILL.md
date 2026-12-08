---
name: ue5-steam-proximity-voice
description: >-
  Configure Unreal Engine 5 OnlineSubsystemSteam (AppID 480 Spacewar), Advanced Sessions
  Listen Server (10 players), and VOIPTalker 3D Proximity Voice Chat. Use when setting up
  lobbies, Steam multiplayer, or spatial voice chat in Rocket Yard.
---

# UE5 Steam Listen Server (AppID 480) & Proximity Voice Chat

Follow this runbook for Week 1 (Step 0) of Rocket Yard: 10-player Steam Listen Server + 3D Proximity Voice.

## 1. Required Plugins
Enable in `Edit > Plugins` (and verify `.uproject` Modules/Plugins):
- **Online Subsystem Steam**
- **Advanced Sessions** + **Advanced Steam Sessions** (compatible with your exact UE 5.4 / 5.5 build)

## 2. `Config/DefaultEngine.ini`
```ini
[/Script/Engine.GameEngine]
+NetDriverDefinitions=(DefName="GameNetDriver",DriverClassName="OnlineSubsystemSteam.SteamNetDriver",DriverClassNameFallback="OnlineSubsystemUtils.IpNetDriver")

[OnlineSubsystem]
DefaultPlatformService=Steam
bHasVoiceEnabled=true

[Voice]
bEnabled=true

[OnlineSubsystemSteam]
bEnabled=true
SteamDevAppId=480

[/Script/OnlineSubsystemSteam.SteamNetDriver]
NetConnectionClassName="OnlineSubsystemSteam.SteamNetConnection"

[/Script/Engine.AudioSettings]
VoiPSampleRate=Normal24000Hz
```

Optional Push-to-Talk in `Config/DefaultGame.ini`:
```ini
[/Script/Engine.GameSession]
bRequiresPushToTalk=true
```
Bind `ToggleSpeaking 1` (pressed) and `ToggleSpeaking 0` (released) on the local `APlayerController` when using Push-to-Talk.

## 3. Listen Server Flow (GameInstance + Lobby UI)
1. Inherit `GI_RocketYard` from `UAdvancedFriendsGameInstance` (or handle session callbacks cleanly in GameInstance).
2. **Host (`Create Advanced Session`):**
   - `Public Connections = 10`
   - `Use LAN = false`
   - `Allow Invites = true`, `Uses Presence = true`, `Use Lobbies If Available = true`
   - On Success -> `OpenLevel(Map_Island_Main, Options="?listen")`.
3. **Join (`Find Sessions Advanced` -> `Join Session`):**
   - Filter by project tag/build version so stray Spacewar (AppID 480) lobbies are excluded!
   - Example: set a unique custom session property `ROCKET_YARD_KEY = "RY_V1"` on create and filter on search.
4. **Lobby Player List:**
   - Read `GS_IslandState->PlayerArray` (`APlayerState::GetPlayerName()`) on `OnPostLogin` / `OnRep` to update `WBP_LobbyPlayerList`.

## 4. 3D Proximity Voice via `VOIPTalker`
1. Attach/create `UVOIPTalker` for each player character tied to its `APlayerState` (`UVOIPTalker::CreateTalkerForPlayer(PlayerState)`).
2. Assign a `USoundAttenuation` asset (`SA_ProximityVoice`) to the talker's `Settings.AttenuationSettings`:
   - Spatialize = `true`
   - Attenuation Shape = Sphere
   - Inner Radius = `300.0`–`400.0` cm (full volume at conversation range)
   - Falloff Distance = `1800.0`–`2200.0` cm (inaudible beyond ~20m; tune so guards/other rooms cannot hear whispers)
3. Set `Settings.ComponentToAttachTo` to the character's head/mesh socket so voice follows the speaker in 3D space.
4. Guard/Cell bonus rule: During the 60s solitary cell penalty, either place the cell >25m away or mute/attenuate cell players server-side if desired.

## 5. Mandatory Testing Checklist (Never Trust PIE)
- **Steam OSS and Steam Voice do NOT work inside PIE (Play In Editor).**
- Test with **Standalone Game** or a **Packaged Development Build** on **2–3 separate PCs / Steam accounts** with the Steam desktop client running and logged in.
- Verify:
  1. Host creates lobby -> Client finds lobby filtered by `RY_V1` -> Client joins `Map_Island_Main`.
  2. Walk within 3m -> clear voice; walk >22m -> voice fades to zero.
  3. Verify `VoiPSampleRate=Normal24000Hz` if voice sounds robotic/clipped.

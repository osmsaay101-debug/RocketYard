#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "WorkStations/CaughtSeaActor.h"
#include "FishingBobber.generated.h"

class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;
class USoundBase;
class ACH_Prisoner;
class UNiagaraSystem;

UENUM(BlueprintType)
enum class EFishingBobberState : uint8
{
	Flying,
	Floating,
	Biting,
	Reeling,
	LandedOnGround
};

/**
 * Physical Hurda-Pop fishing bobber:
 * - Charge-cast arc into water
 * - Fish/boot/necklace hooks bobber -> enters Reeling tug-of-war minigame
 * - Hold/pulse [Left Click] to keep reel speed in the GREEN medium sweet spot (0.32..0.68, wider with a better rod: G-92)
 * - Too fast or too slow builds EscapeDanger until it snaps free; steady medium pulls catch to shore!
 * - Launches ACaughtSeaActor onto shore where fish flop back toward sea unless grabbed & double-slapped!
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AFishingBobber : public AActor
{
	GENERATED_BODY()

public:
	AFishingBobber();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<USceneComponent> BobberRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> BobberTopMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> BobberBottomMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> SplashRingMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> FishingLineMesh;

	/** Physical 3D fish/boot/necklace dragged behind the bobber toward the rod during Reeling! */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> HookedCatchMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Meshes")
	TObjectPtr<UStaticMesh> Mesh_Mackerel;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Meshes")
	TObjectPtr<UStaticMesh> Mesh_Snapper;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Meshes")
	TObjectPtr<UStaticMesh> Mesh_YellowBoot;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Meshes")
	TObjectPtr<UStaticMesh> Mesh_GoldNecklace;

	/** G-86: how likely each hook beyond the first takes a fish too while the first catch is reeled in */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float MoreBiteChance = 0.6f;

	/** Surface of the water the bobber landed in (from the sea water volume it hit) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float WaterSurfaceZ = 65.f;

	/** F4-06: after the bite the angler has this long to press the reel, or the fish takes the bait and is gone */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float BiteWindowSeconds = 0.8f;

	/** G-92: what a first-level rod does; what each level adds is in DT_ToolUpgrades. Half of the reel's green band (its middle is 0.5) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float FirstBandHalf = 0.18f;
	/** The chance that a bite is the gold necklace */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float FirstRareChance = 0.10f;

	/** G-92: the rod's numbers at this level: the upgrade screen, the gauge, the bite and the reel all read them here */
	static float GetBandHalfAt(int32 RodLevel);
	static float GetRareChanceAt(int32 RodLevel);
	/** What bites for this roll (0..1): the rare catch first, the other three share the rest as 42 : 32 : 16 */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	static ESeaCatchType CatchForRoll(float Roll, int32 RodLevel);

	/** The green part of the reel gauge with the caster's rod */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	float GetBandLow() const { return 0.5f - GetBandHalfAt(GetRodLevel()); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	float GetBandHigh() const { return 0.5f + GetBandHalfAt(GetRodLevel()); }

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> SplashSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> BiteSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> CatchSound;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<ACH_Prisoner> CasterPrisoner;

	UPROPERTY(ReplicatedUsing = OnRep_BobberState, BlueprintReadOnly, Category = "RocketYard|Fishing")
	EFishingBobberState BobberState = EFishingBobberState::Flying;

	UPROPERTY(ReplicatedUsing = OnRep_BobberState, BlueprintReadOnly, Category = "RocketYard|Fishing")
	ESeaCatchType RolledCatchType = ESeaCatchType::Mackerel;

	/** G-86: what hangs on the other hooks, in the order they bit. A rod has UCOMP_PrisonerTools::GetHooks hooks; the first one's catch is RolledCatchType */
	UPROPERTY(ReplicatedUsing = OnRep_BobberState, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TArray<ESeaCatchType> MoreCatches;
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	int32 GetCatchCount() const { return 1 + MoreCatches.Num(); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	int32 GetHookCount() const;

	/** Current reel speed gauge value [0..1]; the medium green zone is GetBandLow() .. GetBandHigh(). */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float ReelSpeed = 0.48f;

	/** Progress [0..1] pulling the hooked catch across the water to the rod/shore. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float ReelProgress = 0.f;

	/** Accumulated escape danger [0..1] from reeling too fast or too slow; >= 1.0 escapes! */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float EscapeDanger = 0.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	bool bIsReelHeld = false;

	// ------------------------------------------------------------ G-15: the fish fights back

	/** Which way the hooked fish pulls, -1 (left of the line, seen from the angler) .. +1 (right). Server-simulated:
	 *  surges of 1..1.8 s to one side, then short rests. Replicated to everyone (the line bows, the bobber is dragged). */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float FishPull = 0.f;

	/** How tight the line is, 0..1, judged on the server: reeling while the fish pulls and the angler does not look
	 *  against the pull raises it; at 1 the line snaps and the fish is gone. Replicated to everyone (creak, rod bend). */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float LineTension = 0.f;

	/** Looking this many degrees off the line, against the pull, counters it fully */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float PullCounterDegrees = 25.f;

	/** Tension gained per second while reeling against a full uncountered pull; lost per second otherwise */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float TensionRisePerSec = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float TensionFallPerSec = 0.25f;

	/** Server (tests): how well the angler counters the pull right now, 0..1, by the server's own view of the aim */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float ServerCounter = 0.f;

	/** Server (tests): the highest tension of this fish */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float ServerMaxTension = 0.f;

	/** This machine (tests): splashes at the bobber, line creaks heard, how far the drawn line bows (cm) */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	int32 LocalSplashes = 0;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	int32 LocalCreaks = 0;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float LocalLineBowCm = 0.f;

	/** Test hook (server): the fish pulls this way (-1..1) for Seconds, no rests */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Debug")
	void Debug_ForcePull(float Pull, float Seconds);

	/** Test hook (server): the next bite is this catch (0 mackerel, 1 snapper, 2 boot, 3 necklace; -1 = roll) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Debug")
	void Debug_ForceCatch(int32 CatchType);
	int32 ForcedCatchType = -1;

	/** Test hook (server): so many more fish take the other hooks of the next reeling (-1 = roll); never more than there are hooks */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Debug")
	void Debug_ForceMoreBites(int32 Count) { ForcedMoreBites = Count; }
	int32 ForcedMoreBites = -1;

	/** G-86, this machine (tests): fish seen on the other hooks */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	int32 GetShownMoreCatches() const;

	/** The line's direction from the angler to the bobber (yaw, degrees) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	float GetLineYaw() const;

	/** G-18: how well looking along ViewYaw counters the fish's pull right now, 0..1 (1 while it does not pull);
	 *  the same rule the reel uses, for the angler's HUD */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	float GetCounterForViewYaw(float ViewYaw) const
	{
		return CounterFor(FishPull, FMath::FindDeltaAngleDegrees(GetLineYaw(), ViewYaw), PullCounterDegrees);
	}

	/** Art slots (all optional; code effects and procedural sounds stand in) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> ReelSplashNiagara;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> LineCreakSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> LineSnapSound;
	/** One segment of the bowed line (null: a thin engine cylinder) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> LineSegmentMesh;

	/** Server: Initialize launch velocity & caster reference */
	void LaunchFromCaster(ACH_Prisoner* InCaster, const FVector& InitialVelocity);

	/** Server: Cancel cast when not reeling, or engage reeling */
	void HandleReelInput();

	/** Server: Update Left-Click hold state while reeling a hooked catch */
	void SetReelHeld(bool bHeld);

	/** F4-06, the caster's own client: the left button went down or up. Reacts to the bite and drives the local reel. */
	void LocalReelInput(bool bPressed);

	/** True while this machine shows the reel gauge: the server is reeling, or the caster's client is already reeling ahead of it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	bool IsReelingForDisplay() const { return BobberState == EFishingBobberState::Reeling || bPredictedReeling; }

	/** Server: reel reports from the caster's client that went past what is possible and were cut down */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	int32 GetClampedReelReports() const { return ClampedReelReports; }

	/** F4-06: the caster's client reacted to the bite, ClientReactionSeconds after it saw it */
	UFUNCTION(Server, Reliable)
	void Server_ReactToBite(float ClientReactionSeconds);

	/** F4-06: the caster's client runs the reel itself (so the gauge answers its button at once) and reports it */
	UFUNCTION(Server, Unreliable)
	void Server_ReportReel(float InSpeed, float InProgress, float InDanger, bool bHeld);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayFishingSFX(int32 SfxType, const FVector& Location);

protected:
	UFUNCTION()
	void OnRep_BobberState();

private:
	/** The caster's rod, as the server gave it to every machine (UCOMP_PrisonerTools::ToolLevels) */
	int32 GetRodLevel() const;
	/** What steady reeling brings in per second with a first-level rod: ~3.7 s to the shore */
	static constexpr float ReelPerSecond = 0.27f;
	/** The reel rules, the same on every machine: holding speeds the reel up, letting go slows it down */
	static void StepReelSim(float Dt, bool bHeld, float& Speed, float& Progress, float& Danger, float ProgressScale, float BandHalf);
	/** G-15: how well looking Offset degrees right of the line counters a pull (0..1) */
	static float CounterFor(float Pull, float OffsetDeg, float FullDeg);
	/** G-15: a fish pulling uncountered fights the reel: progress comes slower. G-92: a better rod reels faster */
	float FightProgressScale(float Counter) const;
	bool IsCasterLocalHere() const;
	/** Server: extra time a remote caster gets for the round trip (0 for the host's own prisoner) */
	float GetRemoteAllowance() const;
	void ServerTryStartReeling(bool bFromRemote, float ClientReactionSeconds);
	void ServerFishTookBait();
	void BeginLocalReel();

	double BiteStartTime = 0.0;
	double ReelStartTime = 0.0;
	double LastReelReportTime = 0.0;
	double LocalBiteSeenTime = -1.0;
	bool bPredictedReeling = false;
	bool bLocalReelHeld = false;
	float ReportClock = 0.f;
	int32 ClampedReelReports = 0;

	void UpdateFishingLineVisual();
	void ServerStepPull(float Dt);
	void ServerSnapLine();
	/** Server: the fish is landed, gone or the line snapped: let go of the caster now, vanish, and live a moment more so
	 *  the last effect reaches every machine (a multicast sent from an actor destroyed that frame is often lost) */
	void ServerFinishSoon();
	bool bServerFinished = false;
	// Server shadow of a remote caster's reel, run from its reliable held state: the server judges the escape itself
	float ShadowSpeed = 0.48f;
	float ShadowProgress = 0.f;
	float ShadowDanger = 0.f;
	bool bServerHeldIntent = false;
	/** The best progress the server allows: ReelPerSecond times the rod's pace and the fight's slow-down, by the server's own counter */
	float ServerBestProgress = 0.f;
	float ReportBudget = 6.f;
	double LastBudgetTime = 0.0;
	float PullAt(double Time) const;
	void UpdateFightFx(float Dt);

	float PullTarget = 0.f;
	float PullClock = 0.8f;
	bool bSurging = false;
	double ForcedPullUntil = 0.0;
	TArray<FVector2D> PullHistory; // (time, pull) for the last second
	float SplashClock = 0.f;
	float CreakClock = 0.f;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> LineSegs;
	void RefreshHookedCatchVisual();
	/** What a catch looks like on a hook */
	UStaticMesh* MeshFor(ESeaCatchType Type, FVector& OutScale) const;

	// ---- G-86: the other hooks
	/** Server: at which reel progress each of them takes a fish, the soonest first */
	TArray<float> NextBites;
	void ServerRollMoreBites();
	void ServerStepMoreBites();
	/** This machine: the hooks and the fish on them trail behind the float and hang below it when it leaves the water */
	void UpdateMoreHooks();
	UPROPERTY(Transient)
	TObjectPtr<class UInstancedStaticMeshComponent> HooksMesh;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> LeaderMesh;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> MoreCatchMeshes;
	static constexpr float HookSpacing = 27.f;

	void SpawnShoreCatchAndFinish();

	FVector Velocity = FVector::ZeroVector;
	FVector WaterHookLoc = FVector::ZeroVector;
	float StateTimer = 0.f;
	float BiteWaitDuration = 4.f;
	float SplashRingAlpha = 0.f;
	float WaveClock = 0.f;
};

#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/FishFight.h"
#include "FishingBobber.generated.h"

class USceneComponent;
class USphereComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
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
	LandedOnGround,
	/** G-158: the fish thrashes at the edge */
	AtShore
};

/**
 * The float, and the fish on it (G-158: a fight on the line, read from the world):
 * - Charge-cast arc into the water; up to two nibbles, then the bite: strike at the deep dip, not at a nibble.
 * - The fish runs left, right or deep and rests in between. Rod the other way while it runs, reel while it does not; worn out it
 *   hangs on the line for a moment. FFishFight has the rules, DT_FishFight the numbers.
 * - At the edge it is heaved out (a quick look up, or the button held); a friend beside it can grab it off the line.
 * - ACaughtSeaActor then flops on the shore until somebody grabs and slaps it.
 * The server runs the fight from the button and its own view of the aim. The angler's machine runs the same rules ahead of it and is
 * put right little by little; the others run them along for the look.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AFishingBobber : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AFishingBobber();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PostNetReceiveLocationAndRotation() override;

	/** G-158: a friend grabs the fish at the edge */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Take; }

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

	/** G-158: what a friend's look meets at the edge; off everywhere else */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<USphereComponent> ShoreTouch;

	/** G-86: how likely each hook beyond the first takes a fish too while the first catch is reeled in */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float MoreBiteChance = 0.6f;

	/** Surface of the water the bobber landed in (from the sea water volume it hit); the server's */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float WaterSurfaceZ = 65.f;

	/** F4-06: after the bite the angler has this long to press the reel, or the fish takes the bait and is gone */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float BiteWindowSeconds = 0.8f;

	/** G-92, G-158: the give of a first-level rod. What each level adds is in DT_ToolUpgrades (ReelBandMore): with twice as much give
	 *  half the turn holds the fish, and the line takes more as well (RodAt) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float FirstBandHalf = 0.18f;
	/** The chance that a bite is one of the rare kinds (DT_SeaCatch) with a first-level rod */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float FirstRareChance = 0.10f;
	/** G-165: so much of everything else is junk */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float JunkShare = 0.20f;

	/** G-92: the rod's numbers at this level: the upgrade screen, the bite and the fight all read them here */
	static float GetBandHalfAt(int32 RodLevel);
	static float GetRareChanceAt(int32 RodLevel);
	/** G-158: what this rod does in the fight */
	static FFishRod RodAt(int32 RodLevel);
	/** What bites for this roll (0..1): the rare kinds first, then junk, then the common fish */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	static ESeaCatchType CatchForRoll(float Roll, int32 RodLevel);

	/** G-166: the height of the ground (island, pier, rock) at this place, looked for from FromZ downwards; -1e6 = there is none */
	static double GroundAt(const UWorld* World, const FVector& At, double FromZ);
	/** G-166: where a fish swims that was hooked at Hook and is reeled in to Edge. In 0..1, Side -1..1, Depth 0..1. It never gets into the ground:
	 *  over the beach and the pier it is dragged along on top, and it does not run sideways into rocks */
	/** What a fish cannot swim through there: the ground, but not planks with water or a beach under them, and not the sea itself (-1e6 = nothing).
	 *  Beside: what is narrower than this to both sides, a post of the pier or a pole, does not count */
	static double FloorAt(const UWorld* World, const FVector& At, double WaterZ, double FromZ, const FVector& Beside = FVector::ZeroVector);
	/** From its place to Spot (SwimAt) in this time: quickly, but it never jumps, and stays above the ground */
	static FVector SwimOn(const UWorld* World, const FVector& From, const FVector& Spot, double WaterZ, float Clearance, float DeltaTime);
	static FVector SwimAt(const UWorld* World, const FVector& Hook, const FVector& Edge, float In, float Side, float Depth, float Clearance);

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
	/** G-163: how heavy they are: a big one is seen to be big on the hook already */
	UPROPERTY(ReplicatedUsing = OnRep_BobberState, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float RolledKg = 0.f;
	UPROPERTY(ReplicatedUsing = OnRep_BobberState, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TArray<float> MoreKg;
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	int32 GetCatchCount() const { return 1 + MoreCatches.Num(); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	int32 GetHookCount() const;

	/** G-158: a small dip before the bite goes on right now (1, 2); 0 = none */
	UPROPERTY(ReplicatedUsing = OnRep_Nibble, BlueprintReadOnly, Category = "RocketYard|Fishing")
	uint8 Nibble = 0;

	/** The button as the server has it; the angler's own machine knows better (bLocalReelHeld) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	bool bIsReelHeld = false;

	// ------------------------------------------------------------ the fight as this machine shows it, copied from Fight every frame

	/** How fast the reel turns, 0..1 of the fastest */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float ReelSpeed = 0.f;

	/** The way in, 0 (where it bit) .. 1 (at the edge) */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float ReelProgress = 0.f;

	/** At the edge: how much of the time is up before it gets off, 0..1 */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float EscapeDanger = 0.f;

	/** Which way the hooked fish pulls, -1 (left, seen from the angler) .. +1 (right); 0 when it dives or rests */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float FishPull = 0.f;

	/** How tight the line is, 0..1; at 1 it tears */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float LineTension = 0.f;

	/** What is left of the fish, 0..1; at 0 it hangs on the line for a moment */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float FishStrength = 1.f;

	/** The fight's rules on this machine */
	const FFishFight& GetFight() const { return Fight; }

	/** Degrees per second the reel turns; below 0 the fish takes line out */
	float GetReelTurn() const;

	/** Server (tests): how well the angler holds the run right now, 0..1, by the server's own view of the aim */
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

	/** Test hook (server): the fish runs this way (-1..1; about 0 = it rests) for Seconds */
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

	/** The line's direction from the angler (yaw, degrees): to the bobber, in the fight to where it bit, however far aside the fish swims */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	float GetLineYaw() const;

	/** G-18: how well looking along ViewYaw holds the fish right now, 0..1 (1 while it does not run); a dive is held by looking up */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	float GetCounterForViewYaw(float ViewYaw) const;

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

	/** Server: the button went down before this player's screen showed a bite: takes the line in, strikes at the bite or at a nibble */
	void HandleReelInput();

	/** Server: Update Left-Click hold state while reeling a hooked catch */
	void SetReelHeld(bool bHeld);

	/** F4-06, the caster's own client: the left button went down or up. Reacts to the bite and drives the local reel. */
	void LocalReelInput(bool bPressed);

	/** True while something hangs on the line here: the server's fight, or the caster's client is already ahead of it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	bool IsReelingForDisplay() const { return BobberState == EFishingBobberState::Reeling || BobberState == EFishingBobberState::AtShore || bPredictedReeling; }

	/** G-197, every machine: what hangs on the line is over dry land or at the planks. The server ends the fight there, and no machine tells him how to fight any more */
	bool HasReachedLand() const;

	/** Server: claims of Server_ReportReel that went past what the server has */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	int32 GetClampedReelReports() const { return ClampedReelReports; }

	/** F4-06: the caster's client reacted to the bite, ClientReactionSeconds after it saw it */
	UFUNCTION(Server, Reliable)
	void Server_ReactToBite(float ClientReactionSeconds);

	/** G-158: decides nothing any more (the server reels by itself) and no game client sends it. It counts what a changed client claims */
	UFUNCTION(Server, Unreliable)
	void Server_ReportReel(float InSpeed, float InProgress, float InDanger, bool bHeld);

	/** 0 = splash, 1 = bite, 2 = catch, 3 = the line tore */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayFishingSFX(int32 SfxType, const FVector& Location);

protected:
	UFUNCTION()
	void OnRep_BobberState();
	UFUNCTION()
	void OnRep_FightState();
	UFUNCTION()
	void OnRep_Nibble();

private:
	/** The caster's rod, as the server gave it to every machine (UCOMP_PrisonerTools::ToolLevels) */
	int32 GetRodLevel() const;
	bool IsCasterLocalHere() const;
	bool IsLiving() const { return FRYSeaCatch::IsLiving(RolledCatchType); }
	/** The caster's connection: a round trip, 0 for the host's own prisoner */
	float GetRoundTrip() const;
	/** Server: extra time a remote caster gets for the strike */
	float GetRemoteAllowance() const;
	/** How old what a far angler answers is when it gets here (the server), or what the server says is (his own machine) */
	float GetAnswerLag() const;

	// ---- server
	void TickServer(float DeltaTime);
	void TickFlight(float DeltaTime);
	void TickWait();
	void TickFight(float DeltaTime);
	/** A new wait: what will bite, when, and the nibbles before it */
	void StartWait();
	void ServerTryStartReeling(bool bFromRemote, float ClientReactionSeconds);
	void ServerFishTookBait();
	void ServerSnapLine();
	void ServerGotOff();
	void SpawnShoreCatchAndFinish();
	/** What hangs on the hooks from the First on comes ashore round the angler */
	void SpawnCatches(int32 First, bool bAnybodys);
	/** The edge before the angler: as near as he can reach down to */
	FVector FindShorePlace() const;
	void Tell(ACH_Prisoner* Who, const FString& Message, bool bGood = false) const;
	/** Server: the fish is landed, gone or the line snapped: let go of the caster now, vanish, and live a moment more so
	 *  the last effect reaches every machine (a multicast sent from an actor destroyed that frame is often lost) */
	void ServerFinishSoon();
	bool bServerFinished = false;

	double BiteStartTime = 0.0;
	double BiteLostTime = -10.0;
	/** The last time he cast or struck */
	double LastHandTime = 0.0;
	double ShoreLookTime = 0.0;
	EFishRun ForcedRun = EFishRun::None;
	double ForcedPullUntil = 0.0;
	FFishBitePlan BitePlan;
	ESeaCatchType NextCatch = ESeaCatchType::Mackerel;
	FVector Velocity = FVector::ZeroVector;
	float StateTimer = 0.f;
	int32 ClampedReelReports = 0;
	/** A line nobody touches for so long is taken in */
	static constexpr float ForgottenSeconds = 180.f;
	static constexpr float FarthestLine = 3600.f;

	// ---- the fight, on every machine
	FFishFight Fight;
	bool bFightOn = false;
	/** The server's fight for the others: a state, not events, so a late joiner sees it too */
	UPROPERTY(ReplicatedUsing = OnRep_FightState)
	FFishFightState FightState;
	/** Where it bit, and the edge it is reeled to */
	UPROPERTY(Replicated)
	FVector_NetQuantize10 HookSpot = FVector::ZeroVector;
	UPROPERTY(Replicated)
	FVector_NetQuantize10 ShorePlace = FVector::ZeroVector;
	void BeginCopy();
	void TickCopy(float DeltaTime);
	FFishHands HandsNow() const;
	void ShowFight();
	/** Where the fight has the bobber now */
	FVector SwimSpot() const;
	/** G-166: so far above the ground the bobber stays, that the fish below it does not reach into it */
	float GetSwimClearance() const;
	/** 0 = in the water, 1 = clear of it */
	float GetLiftOut() const;
	void RefreshShoreTouch();

	// ---- the caster's own machine
	double LocalBiteSeenTime = -1.0;
	bool bPredictedReeling = false;
	bool bLocalReelHeld = false;

	// ---- looks
	void TickLooks(float DeltaTime);
	void UpdateFloat(float DeltaTime);
	void UpdateFish(float DeltaTime);
	void UpdateFishingLineVisual(float DeltaTime);
	void UpdateFightFx(float DeltaTime);
	void RefreshHookedCatchVisual();
	/** What a catch looks like on a hook */
	UStaticMesh* MeshFor(ESeaCatchType Type, float Kg, FVector& OutScale) const;
	float WaveClock = 0.f;
	float SplashRingAlpha = 0.f;
	float SplashClock = 0.f;
	float CreakClock = 0.f;
	float TickClock = 0.f;
	float Taut = 0.f;
	float Redness = -1.f;
	float FishRoll = 0.f;
	uint8 LookSerial = 0;
	bool bWarned = false;
	bool bJumping = false;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> LineInk;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> LineSegs;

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
};

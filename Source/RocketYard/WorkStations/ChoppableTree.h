#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "ChoppableTree.generated.h"

class UStaticMeshComponent;
class UCapsuleComponent;
class USphereComponent;
class USoundBase;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UMaterialBillboardComponent;
class UProceduralMeshComponent;
class ACH_Prisoner;

/** F4-03: replicated life cycle of a choppable tree (late joiners rebuild the look from it) */
UENUM(BlueprintType)
enum class ETreeState : uint8
{
	Standing,
	Falling,
	Stump,
	Regrowing
};

/** Physical fallen log spawned when a tree crashes down — auto-collects on touch OR [E] interact! */
UCLASS(Blueprintable)
class ROCKETYARD_API AFallenLogPickup : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AFallenLogPickup();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> LogMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<USphereComponent> PickupSphere;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 WoodAmount = 1;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float LifeSpanSeconds = 120.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float BlinkLeadSeconds = 10.f;

	/** G-03: anyone may take a log, but walking over it only picks it up this long after it appeared, so the one
	 *  standing where the logs land does not swallow them all in the frame they fall ([E] works at once) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float TouchPickupDelaySeconds = 0.45f;

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** G-15: when the server lets the log go (server clock), so every machine blinks it at the same time */
	UPROPERTY(Replicated)
	float ExpireServerTime = 0.f;
	virtual FText GetInteractPrompt_Implementation() const override;

private:
	UFUNCTION()
	void OnPickupOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);

	/** Server: the touch delay is over; whoever already stands on the log gets it (the nearest) */
	void EnableTouchPickup();
	/** The last seconds of its life: the log starts blinking (Tick runs only from here on) */
	void StartBlinking();

	void CollectByPrisoner(ACH_Prisoner* Prisoner);
	bool bCollected = false;
	bool bBlinkVisible = true;
	bool bTouchPickupOn = false;
	FTimerHandle TouchTimer;
	FTimerHandle BlinkTimer;
};

/** G-84: a saw in a trunk, in the world: what every machine lays the shown saw by */
struct FRYSawCut
{
	/** The trunk's middle at the height of the cut, and how thick the trunk is there */
	FVector Middle = FVector::ZeroVector;
	float Radius = 30.f;
	/** Level, from the sawyer into the trunk */
	FVector Into = FVector::ForwardVector;
	/** How far the wood is cut on his side (cm) */
	float Depth = 0.f;
};

/** G-212: a trunk on its way down, as a line that turns about its hinge (world, cm). Only arithmetic: the server asks it who is really under the tree */
struct FRYTrunkFall
{
	/** The far edge of the cut, where it hangs until it lies on the ground */
	FVector Hinge = FVector::ZeroVector;
	/** Which way it falls: level, length 1 */
	FVector Dir = FVector::ForwardVector;
	/** The middle of the wood is so far behind the hinge */
	double Back = 0.0;
	double Length = 450.0;
	/** At the cut; at the thin end it is half of that */
	double Radius = 27.0;

	/** Its two ends when it leans so far: 0 = it stands, 90 = level */
	void At(double Degrees, FVector& OutRoot, FVector& OutTip) const;
	/** Does the wood touch an upright body (middle, half height, radius) anywhere between these two leans? */
	bool Meets(double FromDegrees, double ToDegrees, const FVector& Middle, double HalfHeight, double BodyRadius) const;
	/** Level, from the trunk's line to the side on which this point is */
	FVector SideOf(const FVector& Point) const;

	/** Which way a tree falls: Blows is the sum of all level blow directions, each as long as the wood it took; Last, the direction of the last one, counts LastWeight blows more.
	 *  Blows that cancel out: the last one decides */
	static FVector Weigh(const FVector& Blows, const FVector& Last, double LastWeight);
};

/** Choppable forest tree: swings of the axe cut into the trunk (a blow on the small sparkle counts double, G-68), then it breaks at the cut and falls (knocking players), logs, regrowth */
UCLASS(Blueprintable)
class ROCKETYARD_API AChoppableTree : public AActor
{
	GENERATED_BODY()

public:
	AChoppableTree();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<USceneComponent> RootPivot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> TreeMesh;

	/** Remaining tree stump visible while felled and during early regrowth */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> StumpMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UCapsuleComponent> TrunkCollider;

	/** G-33: how many swings of a first-level axe fell the tree (a better one needs fewer: G-82, DT_ToolUpgrades.ChopPower) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 MaxHealth = 8;

	/** G-15: also drives how deep the notch is cut (replicated, every machine draws the same notch) */
	UPROPERTY(ReplicatedUsing = OnRep_Notch, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float CurrentHealth = 8.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 LogsToSpawn = 3;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	float RespawnDelaySeconds = 95.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> ChopHitSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> TreeFallSound;

	/** F5-06 co-op: a tree felled while another prisoner chops it too drops this many extra logs */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 CoopExtraLogs = 1;

	/** F5-06 (tests): how many logs the last fall dropped */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Woodcutting")
	int32 GetLastLogsDropped() const { return LastLogsDropped; }

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Woodcutting")
	void ApplyAxeHit(ACH_Prisoner* Chopper, const FVector& ImpactPoint, const FVector& SwingDir);

	// ------------------------------------------------------------ G-84: the chainsaw (UCOMP_ChainSaw)

	/** Seconds in which a saw goes through an untouched tree */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	float SawSeconds = 1.4f;

	/** A tree that was at least half sawn drops this many logs more */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 SawExtraLogs = 2;

	/** How far from the bark the sawyer may stand (cm, on the flat) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	float SawReach = 115.f;

	/** The cut was begun with a saw: a narrow slit instead of the axe's open wedge */
	UPROPERTY(ReplicatedUsing = OnRep_Notch, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	bool bSawn = false;

	bool IsInSawReach(const ACH_Prisoner* Sawyer, const FVector& At) const;
	/** Server: the saw runs in the trunk for so many seconds */
	void ApplySawCut(ACH_Prisoner* Sawyer, const FVector& ImpactPoint, float Seconds);
	/** Every machine: where the saw of somebody who aims at AimedAt lies in this trunk; false = there is nothing to saw */
	bool GetSawCut(const ACH_Prisoner* Sawyer, const FVector& AimedAt, FRYSawCut& Out);
	/** This machine's eyes: the tree trembles under the saw */
	void ShakeFromSaw(const FVector& Into, float Strength, bool bLeaves);
	/** Server: how many logs it drops if it falls now */
	int32 CountLogs() const;

	// ------------------------------------------------------------ G-212: which way it falls, and who is under it

	/** All blows together say which way it falls; the last one counts for so many more */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting|Fall", meta = (ClampMin = "0"))
	float LastBlowWeight = 3.f;

	/** So much of its height is trunk that knocks somebody over; the rest is thin twigs and leaves */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting|Fall", meta = (ClampMin = "0.1", ClampMax = "1"))
	float TrunkPart = 0.75f;

	/** Whoever is under it is thrown aside so fast, and up (cm/s) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting|Fall")
	float PushSide = 430.f;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting|Fall")
	float PushUp = 170.f;

	/** ... and is on his feet again after this long (s); the last 1.2 s of it he is getting up (ACH_Prisoner), so he lies there for 1.8 */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting|Fall", meta = (ClampMin = "2.5"))
	float KnockSeconds = 3.f;

	/** One-off hit effects. Kind: 0 a chop, 1 a chop on the sparkle, 3 the felling blow, 4 sawn through */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_OnTreeHit(const FVector& ImpactPoint, uint8 Kind, ACH_Prisoner* Chopper);

	// ------------------------------------------------------------ G-15: the notch, the chips and the fall

	/** Height of the notch above the tree's base (cm, replicated; 0 = no notch yet). Set by the first chop that counts. */
	UPROPERTY(ReplicatedUsing = OnRep_Notch, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float NotchHeight = 0.f;

	/** Which side of the trunk the notch faces (yaw relative to the tree, degrees, replicated): the first chopper's side */
	UPROPERTY(ReplicatedUsing = OnRep_Notch, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float NotchYaw = 0.f;

	/** How deep the notch is cut, 0 (none) .. 1 (through): from the health the chops took off */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Woodcutting")
	float GetNotchDepth() const;

	/** This machine (tests): how deep the notch is drawn here (cm into the trunk) and whether the fall's thud played */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float LocalNotchDrawnDepthCm = 0.f;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	int32 LocalChipBursts = 0;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	int32 LocalFallThuds = 0;

	/** The trunk cracking on the felling blow (null: a procedural crack) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> TrunkCrackSound;

	/** The crown hitting the ground (null: a procedural thud) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> FallThudSound;

	/** Players closer than this to where the crown lands feel the fall (camera shake, weaker further off) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	float FallShakeRadius = 1800.f;

	/** F3-10: world time (on this machine) the last chop sound played */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Tree")
	float LastHitFXTime = -1.f;

	/** F4-03: where the tree is in its life cycle; replicated with the server time the state began */
	UPROPERTY(ReplicatedUsing = OnRep_TreeState, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	ETreeState TreeState = ETreeState::Standing;

	/** Server world time (GameState clock) when TreeState was entered */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float StateStartServerTime = 0.f;

	UPROPERTY(Replicated)
	FVector_NetQuantizeNormal FallDirWorld = FVector(1.f, 0.f, 0.f);

	/** G-68: a small point of light on the bark (actor space, zero = none). The server puts it where the chopper can see it. */
	UPROPERTY(ReplicatedUsing = OnRep_Spark, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	FVector_NetQuantize10 SparkAt = FVector::ZeroVector;

	/** How many blows a blow on the sparkle counts for, how near the aim must pass (cm) and how big it is drawn (cm) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	int32 SparkBlows = 2;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float SparkRadius = 9.f;
	/** G-71: how far to either side of the first blow it may stand (cm) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float SparkSideCm = 10.f;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	float SparkSizeCm = 6.f;

	/** Editor pictures and checks only: shows the tree after some blows (cut height in cm, side in degrees) and, with FallSeconds >= 0, that far into its fall */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	FString Debug_ShowForEditorPicture(int32 Blows, float Height, float Yaw, float FallSeconds, bool bSaw = false);
	/** Editor checks only: where the logs of this tree would lie if it fell towards Yaw */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	TArray<FTransform> Debug_LogPlaces(float Yaw) const;

	/** The trunk comes down in the first 80 %, then lies there for a moment */
	static constexpr float FallDuration = 1.9f;
	static constexpr float RegrowDuration = 0.9f;

private:
	UFUNCTION()
	void OnRep_TreeState();

	UFUNCTION()
	void OnRep_Notch();

	/** Server: who works on it (two at once: co-op) */
	void NoteChopper(ACH_Prisoner* Chopper);
	/** Server: the first blow or bite says where the cut is */
	void StartNotch(const FVector& ImpactPoint, const ACH_Prisoner* Chopper, bool bSaw);
	/** How high above the ground a tool that hits the trunk there begins the cut (cm) */
	float CutHeight(const FVector& At, bool bSaw) const;
	/** G-212, server: a blow or bite in this direction took so much wood */
	void NoteBlow(const FVector& Dir, float Wood);
	/** Server: through. Dir: the last blow */
	void Fell(const FVector& Dir);
	/** How far the blade is in at this depth (0 .. 1), in the tree mesh's cm */
	float CutDepthCm(float Depth) const;
	/** How steeply the upper and the lower face of the cut open */
	float CutOpenUp() const;
	float CutOpenDown() const;
	/** The heap of sawdust at its foot grows with the cut */
	void UpdatePile();

	/** Draws the cut in the trunk (and, once felled, the broken stump) for the replicated notch */
	void UpdateNotchVisual();
	/** The crown hits the ground: thud, dust, leaves, shake for players near */
	void PlayFallImpactFx();
	void PlayChopFx(const FVector& ImpactPoint, uint8 Kind, ACH_Prisoner* Chopper);
	FVector TrunkAxisPoint(float Height) const;

	// ---- G-68: the cut is a real hole: the tree gets a material that leaves the wedge out, and a mesh fitted to the
	//      bark shows the fresh wood inside. Made on each machine at the first blow; an untouched tree costs nothing.
	/** The standing tree's transform in the actor's space (the mesh leans while it shakes or falls) */
	FTransform TreeRest() const;
	bool PrepareCutMaterials();
	/** Where the trunk really stands at the height of the cut, and how thick it is (in the tree mesh's own space) */
	bool MeasureTrunk();
	void BuildCut(float Depth, bool bBroken);
	void ShowWholeTree();
	void AddScar(const FVector& ImpactPoint);
	/** Where the falling trunk turns (actor space) and how far down it goes on this ground */
	void PrepareFall();
	float FallAngle(float Elapsed) const;

	/** The cut's, marks' and chips' assets, held from the start: the first blow must not wait for them */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UObject>> ChopArt;
	void LoadChopArt();

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInterface>> TreeMaterials;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> CutMids;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> LowerMids;
	/** The part of the trunk below the cut, left standing as the stump */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> LowerTrunk;
	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> CutOnTree;
	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> CutOnStump;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Scars;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Pile;
	/** Server: how much of MaxHealth the saw took */
	float SawnHealth = 0.f;
	FVector DrawnCut = FVector(-1.f);
	FVector TrunkKey = FVector(-1.f);
	bool bTrunkMeasured = false;
	FVector CutFront = FVector::ForwardVector;
	FVector CutCentre = FVector::ZeroVector;
	float CutRadius = 28.f;
	FVector FallHinge = FVector::ZeroVector;
	float FallEndDeg = 86.f;
	bool bFallPrepared = false;

	// ---- G-68: the sparkle
	UFUNCTION()
	void OnRep_Spark();
	/** Server: a new point on the bark the chopper sees (none when the tree is down) */
	void PlaceSpark();
	/** Is the bark under the sparkle gone? */
	bool IsSparkCutAway();
	/** Where the lips of the drawn cut are on the bark, above and below its middle (cm) */
	void CutLips(float YawFromCut, float& OutLow, float& OutHigh) const;
	bool IsSparkHit(const FVector& ImpactPoint, const FVector& SwingDir) const;
	void UpdateSparkVisual();
	UPROPERTY(Transient)
	TObjectPtr<UMaterialBillboardComponent> SparkSprite;

	float TreeHeightCm = 600.f;
	bool bFallThudDone = false;

	/** Server: enters a state, stamps the time and applies it locally */
	void SetTreeState(ETreeState NewState);
	/** Shows the look of the current state, `Elapsed` seconds into it (also used by late joiners) */
	void ApplyStateVisuals(float Elapsed, bool bPlayEffects);
	float ServerNow() const;
	float StateElapsed() const;
	void UpdateTickNeed();
	void ServerFallFinished();
	void ServerStartRegrow();
	void ServerRegrowFinished();
	void SpawnFallenLogs();
	/** Lays a log on the ground beside the fallen trunk; both of its ends follow the slope */
	FTransform LogPlace(const FVector& Dir, int32 Index, float Offset, float Turn) const;
	/** G-212, server: the trunk as it falls now */
	FRYTrunkFall TrunkNow() const;
	/** Server, every frame of the fall: whoever the trunk has come down on since the last one is knocked over, each of them once */
	void SweepTrunk(float Elapsed);
	/** The speed that throws him out from under it to where he can lie: not into a wall, another tree or the sea, not over an edge */
	FVector PushOut(const ACH_Prisoner& Who, const FVector& Aside) const;
	/** G-03: the stump and the standing trunk have the same footprint, so the stump that appears when the tree
	 *  starts to fall does not come up inside the prisoners who stand against the trunk (they were thrown on top) */
	void FitStumpToTrunk();

	// ---- G-212, server
	FVector BlowSum = FVector::ZeroVector;
	float SweptTo = 0.f;
	bool bSwept = true;
	TArray<TWeakObjectPtr<ACH_Prisoner>> Struck;

	bool bVisualsReady = false;
	float HitWobbleTimer = 0.f;
	float TrunkSurfaceRadius = 30.f;
	FTimerHandle StateTimer;

	FVector WobbleAxis = FVector::RightVector;
	float WobbleSize = 1.f;
	FVector SavedInitialLoc = FVector::ZeroVector;
	FVector SavedInitialScale = FVector::OneVector;
	FRotator SavedInitialRot = FRotator::ZeroRotator;
	TWeakObjectPtr<ACH_Prisoner> LastChopper;

	/** F5-06: someone else chopped this tree along with the feller (server) */
	bool bCoopFell = false;
	TArray<TWeakObjectPtr<ACH_Prisoner>> CoopChoppers;
	int32 LastLogsDropped = 0;

	friend class FRYTreeFallTest;
};

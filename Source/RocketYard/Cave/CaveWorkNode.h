#pragma once

#include "CoreMinimal.h"
#include "UI/WorkNode_K2.h"
#include "Tactile/RYTactileStation.h"
#include "CaveWorkNode.generated.h"

class ACaveMinecart;
class ACaveNoiseManager;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
class UNiagaraSystem;
class USoundBase;

/** G-15: the dig on the rock itself, replicated so every machine draws the same crack */
USTRUCT(BlueprintType)
struct FRYCaveDigState
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly) bool bActive = false;
	UPROPERTY(BlueprintReadOnly) int32 SessionId = 0;
	UPROPERTY(BlueprintReadOnly) int32 SpotIndex = 0;
	UPROPERTY(BlueprintReadOnly) int32 Hits = 0;
	UPROPERTY(BlueprintReadOnly) int32 Misses = 0;
	/** Server world time the current crack came up (weak spot) */
	UPROPERTY(BlueprintReadOnly) double SpotStartServerTime = 0.0;
	UPROPERTY(BlueprintReadOnly) float SpotTimeLimit = 0.f;
	UPROPERTY(BlueprintReadOnly) double SessionStartServerTime = 0.0;
	/** The rock face the dig is laid out on: the 520 x 250 dig area maps onto it at Scale cm per unit */
	UPROPERTY(BlueprintReadOnly) FVector FaceCenter = FVector::ZeroVector;
	UPROPERTY(BlueprintReadOnly) FVector FaceNormal = FVector::ForwardVector;
	UPROPERTY(BlueprintReadOnly) FVector FaceRight = FVector::RightVector;
	UPROPERTY(BlueprintReadOnly) FVector FaceUp = FVector::UpVector;
	UPROPERTY(BlueprintReadOnly) float Scale = 0.25f;
};

UENUM(BlueprintType)
enum class ECaveVeinMode : uint8
{
	WeakSpotCrack		UMETA(DisplayName = "Catlak Vurusu (Normal Damar)"),
	PrecisionDiamond	UMETA(DisplayName = "Elmas Damari (Kazmayla Kirilir)")
};

UCLASS(Blueprintable)
class ROCKETYARD_API ACaveWorkNode : public AWorkNode_K2, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ACaveWorkNode();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	ECaveVeinMode VeinMode = ECaveVeinMode::WeakSpotCrack;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TObjectPtr<ACaveNoiseManager> LinkedNoiseManager;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TObjectPtr<ACaveMinecart> LinkedMinecart;

	/** Seconds before a depleted vein regenerates and can be mined again. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float RespawnCooldownSeconds = 18.f;

	/** Maximum interaction distance validated on the server. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float MaxMineDistance = 420.f;

	/** Minimum seconds required before a cave mining result is accepted by the server. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cave")
	float MinMineDuration = 1.5f;

	// ---- F5-07: the weak-spot dig is judged on the server ----
	// The spot layout comes from the session id, so the client draws exactly what the server checks. The client
	// only says where it clicked; the server decides hit or miss and runs each spot's time limit on its own clock.

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	int32 WeakSpotRequiredHits = 4;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	int32 WeakSpotMaxMisses = 3;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float WeakSpotTimePerSpot = 2.6f;

	/** Extra seconds the server allows past a spot's time limit (network jitter) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float WeakSpotTimeGrace = 0.4f;

	/** The rock area the spots are laid out in, in widget units */
	static constexpr float RockAreaWidth = 520.f;
	static constexpr float RockAreaHeight = 250.f;

	/** Where spot number SpotIndex (after HitsSoFar hits) sits in the rock area; the same on every machine */
	static FBox2D GetWeakSpotRect(int32 SessionId, int32 SpotIndex, int32 HitsSoFar);

	/** GetWeakSpotRect for Blueprint and tests */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	static void GetWeakSpotRectFor(int32 SessionId, int32 SpotIndex, int32 HitsSoFar, FVector2D& OutMin, FVector2D& OutMax);

	/** How long spot number HitsSoFar stays up */
	float GetWeakSpotTimeLimit(int32 HitsSoFar) const;

	/** Client click events: a real click, the screen opened, or the spot ran out on the client */
	static constexpr float ClickTimedOut = -1.f;
	static constexpr float ClickReady = -2.f;

	/** Server: one click of the active miner. Returns true when the dig ended with it (bOutSuccess tells how) */
	bool HandleWeakSpotClick(AController* Miner, int32 SessionId, FVector2D ClickPos, bool& bOutEnded, float HitMarginUnits = 0.f);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	int32 GetServerWeakHits() const { return WeakHits; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	int32 GetServerWeakMisses() const { return WeakMisses; }

	double GetMineSessionStartTime() const { return MineSessionStartTime; }
	int32 GetActiveSessionId() const { return ActiveSessionId; }

	UPROPERTY(ReplicatedUsing = OnRep_VeinState, BlueprintReadOnly, Category = "RocketYard|Cave")
	bool bIsDepleted = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Cave")
	bool bIsBeingMined = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Cave")
	double CooldownEndServerTime = 0.0;

	// ---- G-25: a diamond is broken out with the plain pickaxe, like the mine's ore (no session, no mini-game) ----

	/** Whether this vein holds a diamond: worked with the pickaxe's own swings, never as a weak-spot dig */
	virtual bool IsDiamond() const { return VeinMode == ECaveVeinMode::PrecisionDiamond; }

	/** Server: one landed pickaxe blow of Miner on the diamond (the swing already checked range, stamina and pace).
	 *  Blows of several prisoners add up; the last one frees the diamond and gets it offered. */
	void ApplyPickaxeHit(ACH_Prisoner* Miner, const FVector& HitLocation);

	/** Pickaxe blows a diamond takes (the mine's iron ore takes 5) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cave")
	int32 DiamondMaxHits = 8;

	/** Blows landed on the diamond so far (the rock shrinks with them) */
	UPROPERTY(ReplicatedUsing = OnRep_VeinState, BlueprintReadOnly, Category = "RocketYard|Cave")
	int32 DiamondHits = 0;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	bool IsActiveMiner(const AController* Controller) const;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void FinishMiningSession(AController* Interactor, bool bDepleteNode);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void CancelMiningSession(AController* Interactor);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual void Tick(float DeltaSeconds) override;

	// ---- G-15: the dig happens on the rock, with the pickaxe in hand ----
	// [E] starts a tactile session. Weak spot: a glowing crack shows on the rock face, LMB swings the pickaxe and
	// the server checks where its own view ray meets the face (the same crack layout and judge as F5-07, the click
	// position now comes from the server's aim).

	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual float TactileRange() const override { return MaxMineDistance; }
	virtual FText TactileHint() const override;
	/** G-18: the dig for the HUD (hits, misses, the crack's time left) from the replicated DigState */
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	UPROPERTY(ReplicatedUsing = OnRep_DigState, BlueprintReadOnly, Category = "RocketYard|Cave")
	FRYCaveDigState DigState;

	/** Whether the current dig runs on the rock (G-15): the old screen RPCs are refused then */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	bool IsTactileDig() const { return DigState.bActive; }

	/** World point of the current crack's centre (weak spot), for tests and aiming help */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	FVector GetWeakSpotWorldCenter() const;

	/** Dig-area position (the 520 x 250 units F5-07 judges in) of a world point on the face */
	FVector2D FaceToArea(const FVector& WorldPoint) const;
	FVector AreaToFace(const FVector2D& AreaPoint) const;

	/** Seconds between two accepted pickaxe blows */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cave")
	float TactileSwingInterval = 0.42f;

	/** Seconds the first crack waits after the dig starts (to look at the rock) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cave")
	float TactileStartGrace = 0.8f;

	/** Longest a rock dig may run before the server calls it off (an idle miner must not hold the vein) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cave")
	float TactileMaxSessionSeconds = 30.f;

	/** How far (cm) around the glowing crack a blow still counts: a pickaxe is not a mouse pointer */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Cave")
	float TactileHitMargin = 6.f;

	/** Optional art: the blow, the crack mark, the diamond coming free (null: built-in shapes, bursts and sounds) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> StrikeSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> StrikeNiagara;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> DiamondFreeNiagara;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> CrackMarkMesh;

	/** Local counter for tests: physical rock chips thrown here */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cave")
	int32 LocalRockChipBursts = 0;

	/** Test/debug counters (server) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cave")
	int32 TactileBlows = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cave")
	int32 TactileIgnoredBlows = 0;

	/** Client: how many strike effects played here (tests) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cave")
	int32 LocalStrikeFx = 0;

protected:
	UFUNCTION()
	void OnRep_VeinState();

	UFUNCTION()
	void OnRep_DigState();

	/** Server: the diamond is out. Spends the vein and offers the find to Miner */
	virtual void GiveDiamond(APC_PrisonerController* Miner);

	/** Sets the rock's size from its state (spent, or chipped down by the blows on a diamond) */
	void ApplyVeinVisuals();

	/** The rock's full size */
	FVector BaseMeshScale = FVector::OneVector;

	/** One blow's effect for everyone. Kind: 0 crack hit, 1 bare rock, 2 a pickaxe blow on a diamond (Count: blows so far) */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_StrikeFx(FVector_NetQuantize Loc, FVector_NetQuantizeNormal Normal, uint8 Kind, uint8 Count, APawn* Striker);

	/** The diamond came free. Reliable: an embedded find is gone right after it, and a queued effect would be lost with it */
	UFUNCTION(NetMulticast, Reliable)
	void Multicast_DiamondFreed(FVector_NetQuantize Loc, FVector_NetQuantizeNormal Normal, APawn* Striker);

private:
	void HandleRespawnTimer();
	void RefreshStaleLock();
	double GetCurrentWorldTime() const;

	TWeakObjectPtr<AController> ActiveMiner;
	int32 ActiveSessionId = 0;
	double MineSessionStartTime = 0.0;

	// F5-07: the server's own tally of the weak-spot dig
	int32 WeakHits = 0;
	int32 WeakMisses = 0;
	int32 WeakSpotIndex = 0;
	double WeakSpotStart = 0.0;
	bool bWeakSpotReady = false;
	void ApplyWeakSpotTimeouts(double Now);

	// G-15
	void BeginTactileDig(AController* Interactor);
	void SetupDigFace(const APawn* Miner);
	void SyncDigState(bool bForce = false);
	void EndTactileDig(APC_PrisonerController* PC, bool bResolve);
	bool IsDigOverdue() const;
	void HandleTactileBlow(APC_PrisonerController* PC, const FRYTactileAim& Aim);
	void UpdateDigVisuals();
	void HideDigVisuals();
	UStaticMeshComponent* MakeDigMesh(const FName& Name, UStaticMesh* Mesh);
	void PlayStrikeFxNow(FVector Loc, FVector Normal, uint8 Kind, uint8 Count, APawn* Striker);
	FVector StickToRock(const FVector& FacePoint, FVector* OutNormal = nullptr) const;
	double LastTactileBlowTime = -1.0;

	// G-18, the miner's machine: the HUD's memory of the last frame (cosmetic only)
	mutable int32 HudSession = -1;
	mutable int32 HudHits = 0;
	mutable int32 HudMisses = 0;
	mutable double HudHitTime = -100.0;
	mutable double HudMissTime = -100.0;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> CrackMarks;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> CrackMids;
	FTimerHandle RespawnTimerHandle;
};

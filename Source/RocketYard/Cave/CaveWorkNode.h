#pragma once

#include "CoreMinimal.h"
#include "UI/WorkNode_K2.h"
#include "CaveWorkNode.generated.h"

class ACaveMinecart;
class ACaveNoiseManager;

UENUM(BlueprintType)
enum class ECaveVeinMode : uint8
{
	WeakSpotCrack		UMETA(DisplayName = "Catlak Vurusu (Normal Damar)"),
	PrecisionDiamond	UMETA(DisplayName = "Hassas Elmas Sokme (Derin Oda)")
};

UCLASS(Blueprintable)
class ROCKETYARD_API ACaveWorkNode : public AWorkNode_K2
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
	bool HandleWeakSpotClick(AController* Miner, int32 SessionId, FVector2D ClickPos, bool& bOutEnded);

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

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	bool IsActiveMiner(const AController* Controller) const;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void FinishMiningSession(AController* Interactor, bool bDepleteNode);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void CancelMiningSession(AController* Interactor);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	UFUNCTION()
	void OnRep_VeinState();

private:
	void ApplyVeinVisuals();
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
	FVector BaseMeshScale = FVector::OneVector;
	FTimerHandle RespawnTimerHandle;
};

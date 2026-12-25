#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileFX.h"
#include "WorkStations/CaughtSeaActor.h"
#include "FishingNet.generated.h"

class ACH_Prisoner;
class UDataTable;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/** G-87: DT_FishingNet, row "Default" */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FFishingNetRow : public FTableRowBase
{
	GENERATED_BODY()

	/** So many come into one throw at most; each throw draws its own number between the two */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Catch") int32 FishMin = 4;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Catch") int32 FishMax = 7;
	/** Seconds in the water until the first one, and from one to the next (a third more or less) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Catch") float FirstAfter = 1.6f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Catch") float Every = 1.1f;
	/** One in so many (0..1) is an old boot */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Catch") float BootShare = 0.08f;
	/** Seconds of pulling with an empty net, and more for each catch in it */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Haul") float HaulSeconds = 3.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Haul") float HaulSecondsPerFish = 0.45f;
	/** Seconds the button is held for the furthest throw, and its speeds (cm/s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Throw") float ChargeSeconds = 0.8f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Throw") float ThrowMin = 430.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Throw") float ThrowMax = 880.f;
	/** Seconds to fold it before the next throw */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Throw") float RestSeconds = 2.5f;
};

UENUM(BlueprintType)
enum class EFishingNetPhase : uint8
{
	Flying,
	/** Spread in the water: the fish come */
	Soaking,
	/** Drawn together, on the way to the shore */
	Hauled,
	/** Emptied before his feet */
	Spilled,
	/** It fell on dry land */
	Missed
};

/**
 * G-87: the throw net while it is out (UCOMP_FishingNet has it in the hand).
 *
 * The server flies it, lets the fish in, pulls it for as long as the button is held and lays the fish before his feet. Every
 * machine draws the rest from Phase, Progress and Caught: it opens in the air, closes round the fish and hangs full on its rope.
 */
UCLASS()
class ROCKETYARD_API AFishingNet : public AActor
{
	GENERATED_BODY()

public:
	AFishingNet();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static const FFishingNetRow& Settings();

	/** Server */
	void Throw(ACH_Prisoner* By, const FVector& Velocity);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing") EFishingNetPhase GetPhase() const { return Phase; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing") int32 GetNumCaught() const { return Caught.Num(); }
	/** 0 = where it fell .. 1 = at his feet */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing") float GetProgress() const { return Progress; }

	/** Tests (server): so many will come into this throw */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Debug") void Debug_SetShoal(int32 Num) { Shoal = Num; }
	/** Tests, this machine: catches drawn in the net, 1 when the full net is shown, how far open it is */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug") int32 GetShownFish() const;
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug") bool IsShownFull() const;
	/** Tests (server): fish laid on the shore by the last net of this game */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Debug") int32 LastSpilled = 0;

	/** Pictures in the editor (never in a game): the net in this phase, with these many fish, this far pulled; drawn after Seconds */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void Debug_Picture(EFishingNetPhase InPhase, float InProgress, int32 Fish, float Seconds, const FVector& RopeEnd);

protected:
	UPROPERTY(VisibleAnywhere, Category = "Net") TObjectPtr<UStaticMeshComponent> OpenMesh;
	UPROPERTY(VisibleAnywhere, Category = "Net") TObjectPtr<UStaticMeshComponent> FullMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Net") TObjectPtr<UDataTable> Table;
	/** By ESeaCatchType: mackerel, snapper, boot */
	UPROPERTY(EditDefaultsOnly, Category = "Net") TArray<TObjectPtr<UStaticMesh>> CatchMeshes;
	UPROPERTY(EditDefaultsOnly, Category = "Net") TObjectPtr<UStaticMesh> RopeMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Net") TObjectPtr<USoundBase> SplashSound;
	UPROPERTY(EditDefaultsOnly, Category = "Net") TObjectPtr<USoundBase> SpillSound;

	/** Pulled from here on it closes, and no more fish come in; from CloseBy on it is drawn full */
	static constexpr float CloseBy = 0.22f;
	/** The last part of the way it hangs on the rope */
	static constexpr float LiftFrom = 0.78f;
	/** Half the width of SM_Net_Open (cm) */
	static constexpr float OpenRadius = 220.f;

private:
	void ServerFly(float Dt);
	void ServerSoak(float Dt);
	void ServerHaul(float Dt);
	void ServerSpill();
	void ServerTellLost();
	void SetPhase(EFishingNetPhase New);
	/** The thrower's word, only as long as he can hold it */
	bool IsPulled() const;

	void Draw(float Dt);
	void DrawRope(const FVector& Hand);
	void PlayChanges();
	void SplashRound(float Radius, int32 Points, int32 Drops) const;

	UPROPERTY(Replicated) TObjectPtr<ACH_Prisoner> Thrower;
	UPROPERTY(Replicated) EFishingNetPhase Phase = EFishingNetPhase::Flying;
	UPROPERTY(Replicated) TArray<ESeaCatchType> Caught;
	UPROPERTY(Replicated) float Progress = 0.f;

	// Server
	FVector Velocity = FVector::ZeroVector;
	FVector FellAt = FVector::ZeroVector;
	float WaterZ = 0.f;
	int32 Shoal = 0;
	float NextFish = 0.f;
	float PhaseTime = 0.f;

	// Looks, every machine for itself
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> FishMeshes;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> RopePieces;
	float Clock = 0.f;
	float DrawnPhaseTime = 0.f;
	/** A fish has just swum into it */
	float Twitch = 0.f;
	EFishingNetPhase DrawnPhase = EFishingNetPhase::Flying;
	int32 DrawnFish = 0;
	bool bDrawnFull = false;
	float DripClock = 0.f;
	FRYSoundThrottle Creak;
};

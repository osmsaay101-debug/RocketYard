#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FishingBobber.generated.h"

class USceneComponent;
class UStaticMeshComponent;
class USoundBase;
class ACH_Prisoner;

UENUM(BlueprintType)
enum class EFishingBobberState : uint8
{
	Flying,
	Floating,
	Biting,
	LandedOnGround
};

/** Physical Hurda-Pop fishing bobber: charge-cast arc, ocean splash/bite tug-of-war, loot/contraband rolls, and co-op teammate hook yank! */
UCLASS(Blueprintable)
class ROCKETYARD_API AFishingBobber : public AActor
{
	GENERATED_BODY()

public:
	AFishingBobber();

	virtual void BeginPlay() override;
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

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float WaterSurfaceZ = 65.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> SplashSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> BiteSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> CatchSound;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<ACH_Prisoner> CasterPrisoner;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	EFishingBobberState BobberState = EFishingBobberState::Flying;

	/** Server: Initialize launch velocity & caster reference */
	void LaunchFromCaster(ACH_Prisoner* InCaster, const FVector& InitialVelocity);

	/** Server: Called when the caster clicks Left Mouse to reel / tug the line */
	void HandleReelInput();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayFishingSFX(int32 SfxType, const FVector& Location);

private:
	void UpdateFishingLineVisual();
	void AwardCatchAndFinish();

	FVector Velocity = FVector::ZeroVector;
	float StateTimer = 0.f;
	float BiteWaitDuration = 4.f;
	float BiteEscapeTimer = 0.f;
	float SplashRingAlpha = 0.f;
	float WaveClock = 0.f;

	int32 RequiredPulls = 1;
	int32 PullsRemaining = 1;
	bool bIsBigCatch = false;
};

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
 * - Hold/pulse [Left Click] to keep reel speed in the GREEN medium sweet spot (0.32..0.68)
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

	/** Surface of the water the bobber landed in (from the sea water volume it hit) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float WaterSurfaceZ = 65.f;

	/** F4-06: after the bite the angler has this long to press the reel, or the fish takes the bait and is gone */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float BiteWindowSeconds = 0.8f;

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

	/** Current reel speed gauge value [0..1]; medium green zone is [0.32 .. 0.68]. */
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
	/** The reel rules, the same on every machine: holding speeds the reel up, letting go slows it down */
	static void StepReelSim(float Dt, bool bHeld, float& Speed, float& Progress, float& Danger);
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
	void RefreshHookedCatchVisual();
	void SpawnShoreCatchAndFinish();

	FVector Velocity = FVector::ZeroVector;
	FVector WaterHookLoc = FVector::ZeroVector;
	float StateTimer = 0.f;
	float BiteWaitDuration = 4.f;
	float SplashRingAlpha = 0.f;
	float WaveClock = 0.f;
};

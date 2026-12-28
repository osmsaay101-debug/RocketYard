// Rocket Yard - G-49: the secret rock door of the mountain cave. G-268: it stands behind the fallen stones, between the tunnel from the first hall and the
// hidden workshop; from the workshop to the rocket silo the way is open.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "CaveSecretDoor.generated.h"

class ACaveSecretDoor;
class ACH_Prisoner;
class APC_PrisonerController;
class UBoxComponent;
class UMaterialInstanceDynamic;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Everything the other machines need to pose the door, replicated in one piece. Times are the server's clock, so a late
 * joiner computes the same pose as everybody else.
 */
USTRUCT()
struct FCaveSecretDoorState
{
	GENERATED_BODY()

	/** Where the slab is going (or already is) */
	UPROPERTY()
	bool bOpen = false;

	/** Where on its way the slab was when this movement started: 0 closed .. ACaveSecretDoor::TravelSeconds open */
	UPROPERTY()
	float FromTravel = 0.f;

	/** When this movement started */
	UPROPERTY()
	double MotionStart = -1000.0;

	/** When each lever was last pulled */
	UPROPERTY()
	double OuterPull = -1000.0;

	UPROPERTY()
	double InnerPull = -1000.0;
};

/**
 * One [E] spot of the secret door. The door spawns both on every machine (not replicated: the server's own copy takes
 * the [E], each client's copy only shows the prompt). All the rules live in ACaveSecretDoor::PullLever.
 */
UCLASS(NotPlaceable)
class ROCKETYARD_API ACaveSecretLever : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACaveSecretLever();

	void Setup(ACaveSecretDoor* InDoor, bool bInOuter, const FVector& Extent);

	bool IsOuter() const { return bOuter; }

	/** Distance (cm) from a point to the lever's box; 0 inside it */
	float DistanceTo(const FVector& Point) const;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Pull; }

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	TWeakObjectPtr<ACaveSecretDoor> Door;
	bool bOuter = true;
};

/**
 * The door. Local space: the origin is the middle of the doorway on the floor, +X the tunnel from the first hall, -X the hidden
 * workshop. Whoever pulls a lever opens it for everyone, the next pull closes it. It also closes by itself, but never on
 * a prisoner or a tuktuk.
 */
UCLASS()
class ROCKETYARD_API ACaveSecretDoor : public AActor
{
	GENERATED_BODY()

public:
	ACaveSecretDoor();

	/** The world's secret door, or null */
	static ACaveSecretDoor* Get(const UWorld* World);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;

	/** Server: a prisoner pressed [E] at a lever. Checks who, how far and how often. */
	void PullLever(APC_PrisonerController* Player, const ACaveSecretLever* Lever);

	/** Editor pictures / debug, this machine only: poses the slab and both levers (0 closed .. 1 open), nothing ticks */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void Debug_ShowOpen(float Alpha);

	/** True while the door is open or opening */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	bool IsOpen() const { return State.bOpen; }

	/** Seconds the slab travels, without the shudder before and the settling after */
	static constexpr float BackSeconds = 0.7f;
	static constexpr float SideSeconds = 1.6f;
	static constexpr float TravelSeconds = BackSeconds + SideSeconds;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> SlabMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> OuterLeverRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> LampBracketMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> LampArmMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> InnerLeverRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> LeverBaseMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> LeverHandleMesh;

	/** How long the door stays open once it is fully open (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave", meta = (ClampMin = "1.0"))
	float OpenSeconds = 20.f; // G-268: whoever pulled it still has to get into the tuktuk

	/** The slab first goes this far back (-X), then this far sideways (+Y), in cm */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	float SlideBack = 75.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	float SlideSide = 365.f;

	/** The crooked lantern in the tunnel, in the door's space */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	FTransform OuterLeverTransform = FTransform(FVector(6.0, -235.0, 185.0));

	/** The lever in the workshop, in the door's space */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	FTransform InnerLeverTransform = FTransform(FRotator(0.0, 180.0, 0.0), FVector(-268.0, -236.0, 0.0));

	/** Where the turning part's own origin sits, in its lever's space */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	FVector LampArmPivot = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	FVector LeverHandlePivot = FVector(0.0, 0.0, 28.0);

	/** Pitch (degrees) of the lantern arm when pulled down, and of the handle at rest / pulled */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	float LampPullPitch = -35.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	float HandleRestPitch = -35.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	float HandlePullPitch = 35.f;

	/** The [E] boxes (centre and half size), in their lever's space */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	FVector OuterBoxCenter = FVector(30.0, 0.0, -10.0);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	FVector OuterBoxExtent = FVector(32.0, 34.0, 48.0);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	FVector InnerBoxCenter = FVector(0.0, 0.0, 65.0);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	FVector InnerBoxExtent = FVector(42.0, 34.0, 65.0);

	/** Server: the farthest a lever can be pulled from (cm, from the prisoner's eyes to the lever's box) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	float LeverUseDistance = 260.f;

	/** Server: the shortest time between two pulls of one lever (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave|Levers")
	float LeverCooldown = 0.6f;

	/** The art; a missing mesh is simply not shown */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Cave|Art")
	TSoftObjectPtr<UStaticMesh> SlabArt;

	UPROPERTY(EditAnywhere, Category = "RocketYard|Cave|Art")
	TSoftObjectPtr<UStaticMesh> LampBracketArt;

	UPROPERTY(EditAnywhere, Category = "RocketYard|Cave|Art")
	TSoftObjectPtr<UStaticMesh> LampArmArt;

	UPROPERTY(EditAnywhere, Category = "RocketYard|Cave|Art")
	TSoftObjectPtr<UStaticMesh> LeverBaseArt;

	UPROPERTY(EditAnywhere, Category = "RocketYard|Cave|Art")
	TSoftObjectPtr<UStaticMesh> LeverHandleArt;

private:
	UPROPERTY(ReplicatedUsing = OnRep_State)
	FCaveSecretDoorState State;

	UFUNCTION()
	void OnRep_State();

	/** Gives the meshes their art and puts the levers where the properties say */
	void ApplyArt();

	double ServerNow() const;

	// ---- server ----
	void StartMotion(bool bOpen, float FromTravel);
	void StartCloseTimer(float HoldSeconds);
	void OnCloseTimer();
	/** Starts closing; false if a prisoner or a tuktuk is in the way: then it closes as soon as the way is clear */
	bool TryClose();
	/** Is a prisoner or a tuktuk where the slab has to pass to close from Travel */
	bool IsPathBlocked(float Travel) const;

	// ---- every machine ----
	/** The replicated state changed (or the game began): picks up the new movement / lever pulls */
	void HandleStateChanged();
	/** Poses everything for the present moment; false once nothing moves any more */
	bool UpdatePose();
	float TravelAfter(float Elapsed) const;
	/** The slab's offset from its closed place, in the door's space */
	FVector SlabOffset(float Travel) const;
	void PoseSlab(const FVector& Offset, float Travel);
	/** Prisoners the moving slab ran into pass through it until they are clear of it, so nobody is ever stuck in it */
	void UpdateSlipping(bool bSlabMoves);
	void PlayMotionFx(float Before, float Now, float Travel);
	float LampPitch(float SincePull) const;
	float HandlePitch(float SincePull) const;
	/** The slab at its closed place, in the door's space */
	FBox SlabBox() const;
	/** Does the prisoner's capsule touch a box of the door's space (Slack > 0: also when only near it) */
	bool Touches(const ACH_Prisoner* Prisoner, const FBox& Box, float Slack) const;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> SlabMaterials;

	UPROPERTY(Transient)
	TArray<TObjectPtr<ACaveSecretLever>> Levers;

	TArray<TWeakObjectPtr<ACH_Prisoner>> Slipping;

	FTimerHandle CloseTimer;
	double NextPull[2] = { 0.0, 0.0 };
	/** Server: who has already been told where the passage leads (APS_Prisoner::GetPlayerKey) */
	TSet<FString> ToldPlayers;

	// What this machine has already picked up from State
	double SeenMotion = -2000.0;
	double SeenPull[2] = { -2000.0, -2000.0 };
	float PitchAtPull[2] = { 0.f, 0.f };
	float LastElapsed = 0.f;
	double NextGrind = 0.0;
	double NextDust = 0.0;
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "WorkStations/SeaCatch.h"
#include "CaughtSeaActor.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
class USphereComponent;
class USoundBase;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class ACH_Prisoner;

UENUM(BlueprintType)
enum class ECaughtSeaState : uint8
{
	FlyingToShore,
	FloppingOnGround,
	RestingOnGround,
	HeldInHand
};

/**
 * Physical catch spawned on shore when reeling succeeds:
 * - The fish flops toward the ocean and escapes if not picked up in time.
 * - Pressing [E] picks up the wriggling fish in-hand; slapping it twice ([LMB] only, G-177) turns it into goods (FRYSeaCatch::FishItem).
 * - G-181: it is held upright, head up. The first slap comes from the right, the second one from the left (FRYFishSlap); after that it hangs limp
 *   for a moment before it is his.
 * G-163: junk is a thing of its own (UCOMP_SeaJunk::Land), the shark too (ASeaShark).
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ACaughtSeaActor : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACaughtSeaActor();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void OnRep_AttachmentReplication() override;
	virtual void OnRep_ReplicatedMovement() override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	void InitCatch(ESeaCatchType InType, const FVector& InLaunchStart, const FVector& InShoreTarget, const FVector& InSeaReturnLoc, float InWaterZ, ACH_Prisoner* InOriginalCaster, float InKg = 0.f);

	/** G-86, server: the Index-th of NumFish fish of one cast. It flops where it fell until those before it had their time
	 *  (StillSecondsEach), and only then makes for the sea; the first one tells the angler how many there are */
	void SetPlaceInCatch(int32 Index, int32 NumFish);
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float StillSecondsEach = 4.f;

	/** G-158, server: right off the line into this friend's hands (or his basket): his to put away */
	void GrabFromLine(ACH_Prisoner& Friend);
	/** ... he can: nothing in his hands, or a basket with room for it. Else what to tell him */
	static bool CanGrabFromLine(const ACH_Prisoner& Friend, ESeaCatchType Type, FString& OutWhyNot);
	/** G-158, server: nobody has it before the others */
	void LetAnybody() { bPutDown = true; }

	/** Dry ground before the angler for the Index-th thing he pulls out: the first straight ahead, the others to both sides.
	 *  Where there is none (the edge of a pier) it is at his feet */
	static FVector ShoreSpot(const ACH_Prisoner& Angler, int32 Index, const AActor* Ignore = nullptr);

	/** A fish of this kind as goods, the way every catch is counted (rod and net); Kg = 0: an average one */
	static FInventoryItemData FishItem(ESeaCatchType Type, float Kg = 0.f) { return FRYSeaCatch::FishItem(Type, Kg); }

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Fishing")
	void ApplySlapFromHolder(ACH_Prisoner* Holder);

	/** G-181, the holder's own machine: he clicked. Shows the slap at once and returns true when the server is to be told; a click while the last
	 *  slap is still on its way is kept and comes right after it */
	bool WantSlap();

	/** Between his hands: upright, the head thrown aside by a slap. DeltaTime 0: only where it is, as soon as it hangs there */
	void ShowInHands(float DeltaTime = 0.f);

	/** Server: the holder lets go (tased, knocked down): the fish falls at its feet and flops again.
	 *  G-103: bOnPurpose = the drop key: anybody may take it from then on, and it lies there for StillSecondsEach before it makes
	 *  for the sea; false = there is no dry ground, he keeps it */
	virtual bool DropFromHolder(ACH_Prisoner* Holder, bool bOnPurpose = false);

	/** F4-06: for this long after it is caught, only the angler who caught it can pick it up */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Fishing")
	float CatcherOnlySeconds = 10.f;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	bool IsLivingFish() const { return IsMole() || FRYSeaCatch::IsFish(CatchType); }
	/** G-341: no fish at all (ACaughtMole): held and slapped like one, but never goods, never weighed */
	virtual bool IsMole() const { return false; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	int32 GetSlapsRemaining() const { return SlapsRemaining; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	ECaughtSeaState GetCatchState() const { return CatchState; }
	ESeaCatchType GetCatchType() const { return CatchType; }
	float GetWeightKg() const { return WeightKg; }

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayCatchSFX(uint8 SfxMode, const FVector& Loc);
	// SfxMode: 0 = Catch, 1 = SplashEscape, 2 = the first slap begins, 3 = the second one (G-181: heard when the hand is there)

	UPROPERTY(ReplicatedUsing = OnRep_CatchVisuals, BlueprintReadOnly, Category = "RocketYard|Fishing")
	ESeaCatchType CatchType = ESeaCatchType::Mackerel;

	/** G-163: how heavy it is; its size shows it */
	UPROPERTY(ReplicatedUsing = OnRep_CatchVisuals, BlueprintReadOnly, Category = "RocketYard|Fishing")
	float WeightKg = 0.f;

	UPROPERTY(ReplicatedUsing = OnRep_CatchVisuals, BlueprintReadOnly, Category = "RocketYard|Fishing")
	ECaughtSeaState CatchState = ECaughtSeaState::FlyingToShore;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Fishing")
	int32 SlapsRemaining = 2;

	UPROPERTY(ReplicatedUsing = OnRep_CatchVisuals, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<ACH_Prisoner> HoldingPrisoner;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<UStaticMeshComponent> CatchMesh;

	/** What the use key hits: the models have no collision of their own, and a small fish that hops is hard to aim at */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<USphereComponent> GrabShape;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Audio")
	TObjectPtr<USoundBase> CatchSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Audio")
	TObjectPtr<USoundBase> SplashSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Fishing|Audio")
	TObjectPtr<USoundBase> SlapSound;

	UFUNCTION()
	void OnRep_CatchVisuals();

	/** The box of what is held, unscaled, in the directions of the fish: head +X, back +Z. False: nothing to show yet */
	virtual bool GetModelBox(FBox& Out) const;
	virtual void BendTail(float Part);
	virtual void RefreshMeshAndCollision();
	/** Server: into his hand, wriggling */
	void PutInHandOf(ACH_Prisoner& Who);
	virtual FString GetGrabbedLine() const;
	/** G-158, server: who held it is gone (he left the game): it falls down where it is and is everybody's */
	virtual void DropByItself();
	/** Server: he has it now, as goods; this one is gone */
	virtual void GiveFishTo(ACH_Prisoner* To);
	/** G-177, server: he has it. It is given once, whoever slaps or reaches for it in the frame it goes */
	bool bGiven = false;

private:
	float HeldByNobody = 0.f;
	// ---- G-181: the slaps, on every machine; nothing here decides anything
	void StartSlap(int32 Index);
	void UpdateSlap(float DeltaTime);
	/** G-235: how far a slap has thrown it aside (radians), and how much life is in it: both ease back */
	double ShownThrow = 0.0;
	float ShownLife = 1.f;
	/** Its skin with a tail that bends (M_Shark), only while it lives on this screen */
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> LivingSkin;
	UPROPERTY()
	TObjectPtr<UMaterialInterface> BendingSkin;
	TWeakObjectPtr<ACH_Prisoner> BeforeHandsOf;
	/** The slap that is shown (0, 1), and since when; long ago = none */
	int32 SlapIndex = INDEX_NONE;
	float SlapTime = 100.f;
	bool bSlapWanted = false;
	/** Server: knocked out, his in a moment */
	FTimerHandle KnockedOutTimer;
	void GiveKnockedOut();
	/** Server: it gets away in that moment: awake again, one more slap */
	void WakeUp();

	FVector LaunchStartLoc = FVector::ZeroVector;
	FVector ShoreTargetLoc = FVector::ZeroVector;
	FVector SeaReturnLoc = FVector::ZeroVector;
	float WaterSurfaceZ = 65.f;
	float FlightAlpha = 0.f;
	float FlopClock = 0.f;
	float FlopTotalTime = 0.f;
	/** G-86: so long it stays where it fell */
	float StillFor = 0.f;
	/** G-86: fish that came with it, itself too; 0 = another one tells the angler */
	int32 FishToTell = 1;
	TWeakObjectPtr<ACH_Prisoner> OriginalCaster;
	/** G-103: its catcher put it down himself: it is everybody's */
	bool bPutDown = false;
};

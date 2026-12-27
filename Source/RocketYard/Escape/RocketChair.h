#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "RocketChair.generated.h"

class ACH_Prisoner;
class ARocketSiteBase;
class UStaticMeshComponent;

UENUM()
enum class ERocketChairPlace : uint8 { OnGround, Carried, Tied };

USTRUCT()
struct FRocketChairSpot
{
	GENERATED_BODY()

	UPROPERTY() ERocketChairPlace Kind = ERocketChairPlace::OnGround;
	/** OnGround: in the world */
	UPROPERTY() FVector At = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	/** Tied: the place on the rocket's floor */
	UPROPERTY() int32 Slot = INDEX_NONE;
	UPROPERTY() TObjectPtr<ACH_Prisoner> Carrier;
};

/**
 * G-53: one of the team's chairs (up to eight, each of its own look). It comes from the smuggler and stands beside the rocket;
 * [E] takes it in both hands, [E] in the rocket ties it to the nearest free place on the floor, [E] elsewhere puts it down.
 * Tied down it is a seat for the flight: [F] sits, [G] unties it and takes it again.
 * Spot is all that is replicated; every machine puts the chair where Spot says. What is done with it is decided on the server.
 */
UCLASS(NotPlaceable)
class ROCKETYARD_API ARocketChair : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ARocketChair();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;
	/** Sitting down needs no hand */
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override
	{
		return Spot.Kind == ERocketChairPlace::Tied ? ERYHandGesture::None : ERYHandGesture::Grab;
	}

	/** Server, once: Slot -1 = loose, beside the rocket */
	void ServerSetup(ARocketSiteBase* InSite, int32 InLook, int32 Slot);

	int32 GetLook() const { return Look; }
	/** 0..7 if it is tied down, else INDEX_NONE */
	int32 GetSlot() const { return Spot.Kind == ERocketChairPlace::Tied ? Spot.Slot : INDEX_NONE; }
	USceneComponent* GetSeatPoint() const { return SeatPoint; }
	ARocketSiteBase* GetSite() const { return Site; }
	/** Who sits in it */
	ACH_Prisoner* GetSitter() const;

	static ARocketChair* CarriedBy(const ACH_Prisoner* Prisoner);
	static ARocketChair* SatOn(const ACH_Prisoner* Prisoner);
	/** The red button if he sits on a rocket chair and looks at it. Only true to life on his own machine */
	static const class ARocketLaunchButton* ButtonFromSeat(const ACH_Prisoner* Prisoner);
	/** The empty tied chair he looks at with free hands: [G] would untie it */
	static ARocketChair* UntiableBy(const ACH_Prisoner* Prisoner);
	/** HUD: what the key does for the one who carries or sits in a chair */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);
	/** Walking speed factor of the one who carries a chair */
	static float PaceOf(const ACH_Prisoner* Prisoner);

	/** Server: [E] of the one who carries a chair, [F] of the one who sits in it; true = it was meant for the chair */
	static bool HandleInteract(ACH_Prisoner* Prisoner);
	/** Server: [G] */
	static void HandleUntie(ACH_Prisoner* Prisoner);
	/** G-103, server: [Q] with a chair in the hands: always down, never tied; false = he carries none */
	static bool HandleDrop(ACH_Prisoner* Prisoner);

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Chair") TObjectPtr<UStaticMeshComponent> Body;
	/** The sitter's feet, +X = where he looks (the models' front is -Y) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Chair") TObjectPtr<USceneComponent> SeatPoint;
	/** From the back legs to the hook in the floor */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Chair") TArray<TObjectPtr<UStaticMeshComponent>> Straps;
	/** Only for the one who carries it: where it would stand */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Chair") TObjectPtr<UStaticMeshComponent> Ghost;

	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Models;
	UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> OtherPaint;
	UPROPERTY() TObjectPtr<UMaterialInterface> GhostMaterial;

	UPROPERTY(Replicated) TObjectPtr<ARocketSiteBase> Site;
	UPROPERTY(ReplicatedUsing = OnRep_Look) uint8 Look = 0;
	UPROPERTY(Replicated) FRocketChairSpot Spot;

	UFUNCTION() void OnRep_Look();
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Sound(bool bTied);

private:
	void ApplyPlace();
	void UpdateGhost();
	void UseWhileCarried();
	void UseFromSeat(ACH_Prisoner* Sitter);
	void TakeUp(ACH_Prisoner* Who);
	/** Takes it out of the carrier's hands; Spot is set by the caller afterwards */
	void Release();
	void Tie(int32 Slot);
	/** false = no room before him and he may keep it (bMust: it has to go somewhere) */
	bool PutDown(bool bMust);
	void PutBeside();
	/** Free, looked at and in reach on this machine */
	static bool HandsAreFree(const ACH_Prisoner* Prisoner);
	static AActor* LookedAt(const ACH_Prisoner* Prisoner, const AActor* Ignored);
};

// Rocket Yard - G-217: a helicopter brings the ordered parts at night and drops them on a parachute through the crater of the volcano.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "RocketDelivery.generated.h"

class ARocketSiteBase;
class UAudioComponent;
class UBoxComponent;
class UPointLightComponent;
class USpotLightComponent;
class UStaticMeshComponent;

/** Where everything is so many seconds after the helicopter came in sight: plain maths, the same on every machine. Cm from the place where
 *  the pallet lands; the directions are the world's (test: RocketYard.RocketDelivery) */
struct ROCKETYARD_API FRocketDropPlan
{
	static constexpr double Arrives = 16.0;
	static constexpr double Releases = 20.0;
	static constexpr double Lands = 34.0;
	static constexpr double Gone = 44.0;
	/** The helicopter's skids over the crater */
	static constexpr double Hover = 5250.0;
	/** The pallet hangs so far under them until it is let go */
	static constexpr double Rope = 330.0;

	static FVector HeliAt(double T);
	static FRotator HeliTurn(double T);
	/** The underside of the pallet; 0 once it has landed */
	static double LoadHeight(double T);
	/** 0 shut .. 1 open */
	static double ChuteOpen(double T);
};

/**
 * One delivery. The server says when it began, which parts are in it and whether it was opened; every machine computes the rest from the
 * server's clock, so a late joiner is in the middle of it too. Landed, [E] cuts the net: each part lies beside the pallet (ARocketCargo).
 * The next delivery takes its place.
 */
UCLASS(NotPlaceable)
class ROCKETYARD_API ARocketDelivery : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ARocketDelivery();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Grab; }

	/** Server, before BeginPlay; bLiesThere: it came some other day */
	void ServerSetup(ARocketSiteBase* InSite, const TArray<uint8>& InParts, bool bLiesThere);
	/** Server: the net off, the parts beside it; also in the air (the next one comes, the game is saved) */
	void ServerOpen();

	bool IsOpened() const { return bOpened; }
	/** Seconds since the helicopter came in sight, by the server's clock */
	double GetAge() const;

	/** Pictures (Tools/UE5) and tests: it is this old now */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_SetAge(float Seconds, bool bOpen);

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<USceneComponent> LoadRoot;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UStaticMeshComponent> Pallet;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UStaticMeshComponent> Net;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UStaticMeshComponent> Chute;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UStaticMeshComponent> ChuteDown;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UStaticMeshComponent> Flare;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UPointLightComponent> FlareLight;
	/** Solid once it lies: the pallet, and the net over the load, which is what [E] finds */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UBoxComponent> PalletBox;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UBoxComponent> NetBox;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UStaticMeshComponent> Heli;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UStaticMeshComponent> Rotor;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UStaticMeshComponent> TailRotor;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UStaticMeshComponent> Rope;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<USpotLightComponent> SearchLight;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Delivery") TObjectPtr<UAudioComponent> RotorSound;

	UPROPERTY(Replicated) TObjectPtr<ARocketSiteBase> Site;
	UPROPERTY(Replicated) TArray<uint8> Parts;
	/** The server's clock (AGameStateBase::GetServerWorldTimeSeconds) */
	UPROPERTY(ReplicatedUsing = OnRep_Shown) double StartedAt = 0.0;
	UPROPERTY(ReplicatedUsing = OnRep_Shown) bool bOpened = false;

	UFUNCTION() void OnRep_Shown() { SetActorTickEnabled(true); Show(0.f); }

private:
	void Show(float DeltaSeconds);
	/** Server: nobody and nothing may be where it comes down */
	void ClearGround();

	bool bCleared = false;
	/** This machine saw it in the air: the landing is worth a thud */
	bool bSawFall = false;
};

// Rocket Yard - G-330, G-331, G-332: what a prisoner can use on a ship besides its trade: the chairs, sofas and stools he sits on with [F],
// and the binoculars or the telescope he looks through with [E]. One actor per ship, the same for every ship: the places come from the
// ship's row of DT_ShipFits (Seats, Scopes), which the models write (Tools/Blender/build_ship_*_g50.py).
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "ShipSeats.generated.h"

class ACH_Prisoner;
class UBoxComponent;
class UCOMP_BoatVoyage;
struct FRYShipFitRow;

/**
 * Made by the server when the ship begins, sails with it as a passenger. Who sits where is the prisoner's own replicated seat
 * (ACH_Prisoner::SitInSeat); who looks through which glass is Lookers.
 */
UCLASS(NotPlaceable)
class ROCKETYARD_API AShipSeats : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AShipSeats();

	static constexpr int32 MaxSeats = 48;
	static constexpr int32 MaxScopes = 2;

	/** Server: the seats of Ship, whose voyage has fitted itself out with the row Fit of DT_ShipFits */
	static AShipSeats* SpawnFor(AActor* Ship, FName Fit);
	/** The one whose seat he sits on (null: none) */
	static AShipSeats* SatOn(const ACH_Prisoner* Prisoner);
	/** The one whose glass he looks through (null: none) */
	static AShipSeats* LooksThrough(const ACH_Prisoner* Prisoner);
	/** Where the eyes of who sits there are, from the seat point (X the way he faces, Z up from the floor) */
	static FVector GetSeatEye(const ACH_Prisoner* Prisoner);
	/** His own machine: what stands beside his hands while he sits or looks ("[F] Kalk") */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);

	/** Server: up and onto a free spot beside the seat */
	void StandUp(ACH_Prisoner* Prisoner);
	/** Server: takes his eye off the glass */
	void StopLooking(ACH_Prisoner* Prisoner);

	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// IInteractableInterface
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override;

	/** Tests: how many seats and glasses this ship has */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	int32 GetNumSeats() const;
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	int32 GetNumScopes() const;
	/** Tests, server: sits him on that seat as [F] would */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_Sit(ACH_Prisoner* Prisoner, int32 Seat) { SitDown(Prisoner, Seat); }

	// ---- settings
	/** Field of view through a glass (degrees) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Ship", meta = (ClampMin = "2.0", ClampMax = "60.0"))
	float ScopeFov = 11.f;
	/** Who walks farther than this from a glass does not look through it any more (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Ship", meta = (ClampMin = "60.0"))
	float ScopeReach = 170.f;

private:
	UPROPERTY(Replicated)
	TObjectPtr<AActor> Ship;

	UPROPERTY(Replicated)
	FName FitName;

	/** By glass: who looks through it */
	UPROPERTY(Replicated)
	TArray<TObjectPtr<ACH_Prisoner>> Lookers;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Ship")
	TObjectPtr<USceneComponent> Root;

	/** Seats and [F] boxes in one, their middle on the floor. Made in the constructor: the same names on every machine, a seat is replicated by name */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Ship")
	TArray<TObjectPtr<UBoxComponent>> SeatBoxes;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Ship")
	TArray<TObjectPtr<UBoxComponent>> ScopeBoxes;

	const FRYShipFitRow* Fit = nullptr;
	UPROPERTY(Transient)
	TObjectPtr<UCOMP_BoatVoyage> Voyage;

	/** Every machine, until the ship has said which one it is */
	bool GoAboard();
	void SitDown(ACH_Prisoner* Prisoner, int32 Seat);
	int32 SeatIndexOf(const UActorComponent* Component) const;
	int32 ScopeIndexOf(const UActorComponent* Component) const;
	ACH_Prisoner* SeatedIn(int32 Seat) const;
	/** What his look hits on this ship (false: nothing of it) */
	bool LookOf(const ACH_Prisoner* Prisoner, FHitResult& OutHit) const;

	// ---- his own machine: the picture through the glass
	bool bLocalLooks = false;
	bool bEyeAway = false;
	float FovBefore = 90.f;
	void TickLocalLook(float DeltaSeconds);
	double NextWatch = 0.0;
};

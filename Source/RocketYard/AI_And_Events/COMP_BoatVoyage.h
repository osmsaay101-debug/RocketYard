#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_BoatVoyage.generated.h"

/** F5-01: where a boat is on its trip to the island */
UENUM(BlueprintType)
enum class EBoatVoyageState : uint8
{
	/** Out at sea: the boat model is hidden */
	Away,
	/** Sailing in from the open sea to its mooring */
	Arriving,
	/** Moored; trade is open */
	Docked,
	/** Pulling away to the open sea */
	Leaving
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnBoatVoyageChanged, EBoatVoyageState, NewState);

/**
 * F5-01: sails a boat that is placed on the map (one or more static mesh actors that move as one) in from the open
 * sea, moors it and sails it away again, with a light wave bob while it is visible.
 *
 * Only the state and the server time it started replicate. Every machine finds the same map actors and computes
 * the same pose from those two values, so the motion is smooth everywhere and costs no movement replication.
 * The bob is visual only and is skipped on a dedicated server.
 *
 * The mooring is where the boat stands on the map. Arrival comes from behind the boat's stern, TravelLength away,
 * shifted OutwardOffset to the sea side, and curves in to end on the boat's heading. Leaving pushes off to the sea
 * side while turning and goes back out the same way.
 */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_BoatVoyage : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_BoatVoyage();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	float ArriveSeconds = 26.f;

	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	float LeaveSeconds = 24.f;

	/** How far behind the mooring (along the boat's heading) the trip starts and ends, cm */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	float TravelLength = 7000.f;

	/** How far the trip's end lies to the sea side of the boat, cm */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	float OutwardOffset = 3000.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	float BobHeight = 9.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	float BobRollDegrees = 1.2f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	float BobPeriod = 4.6f;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Voyage")
	FOnBoatVoyageChanged OnVoyageChanged;

	/** Every machine: the map actors that are this boat. By static mesh names, or by actor tag when MeshNames is empty.
	 *  The sea side (XY) points from the pier to the water on the boat's side: from the owner to the boat when
	 *  bSeaSideFromOwner, else none (the trip runs straight along the boat's heading). */
	void SetBoatActors(const TArray<FName>& MeshNames, FName ActorTag, bool bSeaSideFromOwner);

	/** Also moves map actors of these classes standing within Radius of the boat (props that belong on it) */
	void AddRidersOfClass(const TArray<UClass*>& Classes, float Radius = 1500.f);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Voyage")
	void StartArrive();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Voyage")
	void StartLeave();

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	EBoatVoyageState GetVoyageState() const { return VoyageState; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	bool IsDocked() const { return VoyageState == EBoatVoyageState::Docked; }

	/** Seconds since the current state began (server clock) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	float GetStateAge() const;

	/** Number of map actors moved as this boat (0 = none found) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	int32 GetNumBoatActors() const { return Boats.Num(); }

	/** Where the first boat actor is now / where it moors (for tests and markers) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	FVector GetBoatLocation() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	FVector GetMooredLocation() const { return Moored.GetLocation(); }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	bool IsBoatShown() const;

	/** F5-11: the first (lead) map actor this boat moves, or null */
	AActor* GetLeadBoatActor() const { return Boats.Num() > 0 ? Boats[0].Actor.Get() : nullptr; }

protected:
	UPROPERTY(ReplicatedUsing = OnRep_Voyage)
	EBoatVoyageState VoyageState = EBoatVoyageState::Away;

	UPROPERTY(ReplicatedUsing = OnRep_Voyage)
	float StateStartServerTime = 0.f;

	UFUNCTION()
	void OnRep_Voyage();

private:
	struct FBoatPiece
	{
		TWeakObjectPtr<AActor> Actor;
		/** The piece's map transform relative to the lead piece's map transform */
		FTransform RelToLead;
	};
	TArray<FBoatPiece> Boats;
	/** Each piece's transform on the map, taken the first time it is seen */
	TMap<TWeakObjectPtr<AActor>, FTransform> MapPoses;
	FTransform Moored;
	FVector SeaDir = FVector::RightVector;
	EBoatVoyageState LastBroadcast = EBoatVoyageState::Away;
	bool bShown = true;

	void SetState(EBoatVoyageState NewState);
	double ServerNow() const;
	/** Pose of the lead piece for the current state and age */
	FTransform ComputeLeadPose(float Age) const;
	void ApplyPose(const FTransform& Lead, bool bShow);
	void FinishBoatSetup(bool bSeaSideFromOwner);
};

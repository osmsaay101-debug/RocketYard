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

class ABoatRouteActor;
class ACH_Prisoner;
class UStaticMeshComponent;
class UPointLightComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UStaticMesh;
class UDataTable;
struct FRYShipFitRow;

/**
 * F5-01: sails a boat that is placed on the map (one or more static mesh actors that move as one) in from the open
 * sea, moors it and sails it away again, with a light wave bob while it is visible.
 *
 * Only the state and the server time it started replicate. Every machine finds the same map actors and computes
 * the same pose from those two values, so the motion is smooth everywhere and costs no movement replication.
 * The bob is visual only, is skipped on a dedicated server and dies down as the boat moors (G-09: people walk aboard).
 *
 * The mooring is where the boat stands on the map. F5-12: when the map has a route for the boat (ABoatRouteActor,
 * matched by the hull mesh) it follows the route's arrival and departure splines. Otherwise arrival comes from behind
 * the boat's stern, TravelLength away, shifted OutwardOffset to the sea side, and curves in to end on the boat's
 * heading; leaving pushes off to the sea side while turning and goes back out the same way.
 * G-28: a night boat moors at one of the dorm pier's berths (ABoatRouteActor::Berth) that the server gives it for the night;
 * its place on the map is then only where it waits.
 * G-09: a moored boat lays out its gangplank; whoever is still aboard when it casts off is put back on the pier.
 * While it sails, every machine but a dedicated server leaves a foam wake on the water (visual only).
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

	/** G-28: the berth this boat likes best; bOnlyHomeBerth when its gangplank fits no other */
	int32 HomeBerth = INDEX_NONE;
	bool bOnlyHomeBerth = false;

	/** G-28: from the pier's centre line to the middle of the moored hull, cm */
	float BerthGap = 700.f;

	/** G-28 (server): the berth for the next trip */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Voyage")
	void SetBerth(int32 NewBerth);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	int32 GetBerth() const { return BerthIndex; }

	/** G-09, every machine: something inside the boat that is not on the map (the trader with his counter, a dice table):
	 *  it sails with the boat and is hidden with it. Place: relative to the hull. Call after SetBoatActors. */
	void AddPassenger(AActor* Passenger, const FTransform& PlaceOnHull);

	/** G-09, every machine: the gangplank, in the hull's own space and made for a pier on the hull's +Y side. For the
	 *  other side it is mirrored, or LeftMesh is used if the boat has one. It is there only while the boat is moored. */
	void SetBoarding(UStaticMesh* Mesh, UStaticMesh* LeftMesh = nullptr);

	/** G-50, every machine: puts the ship's inside on the hull: the parts and lamps of its DT_ShipFits row, with
	 *  collision and the same names everywhere (people walk on them). Call after SetBoatActors. Null: no such row. */
	const FRYShipFitRow* FitOut(FName Ship);

	/** G-50: a ship without a pier berth puts the people left aboard here when it casts off (zero: nowhere) */
	FVector ShoreSpot = FVector::ZeroVector;

	/** The ground at ShoreSpot, that far along the beach */
	FVector ShoreGround(const FVector& Offset) const;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> ShipFitsTable;

	/** G-09: stands in the boat (not on the pier or the gangplank); true when the map has no model for this boat */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	bool IsAboard(const AActor* Who) const;

	/** G-09 (server): time to cast off so that the boat is gone by dawn. Warns the people aboard shortly before. */
	bool IsTimeToLeave(float SecondsBeforeDawn);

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

	/** F5-12 (tests): the map actors this boat moves, the lead (hull) first */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	TArray<AActor*> GetBoatActors() const
	{
		TArray<AActor*> Out;
		for (const FBoatPiece& Piece : Boats)
		{
			if (AActor* A = Piece.Actor.Get())
			{
				Out.Add(A);
			}
		}
		return Out;
	}

	/** Where the first boat actor is now / where it moors (for tests and markers) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	FVector GetBoatLocation() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	FVector GetMooredLocation() const { return Moored.GetLocation(); }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	bool IsBoatShown() const;

	/** F5-11: the first (lead) map actor this boat moves, or null */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	AActor* GetLeadBoatActor() const { return Boats.Num() > 0 ? Boats[0].Actor.Get() : nullptr; }

	/** F5-12: the lead piece's pose on its trip, without the wave bob. Arrival: Alpha 0 = out at sea, 1 = moored;
	 *  departure: 0 = moored, 1 = out at sea (eased the way the trip runs). For tests and the wake. */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	FTransform GetPathPose(bool bArriving, float Alpha) const;

	/** F5-12: the boat follows a route placed on the map */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	bool HasPlacedRoute() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	FTransform GetMooredTransform() const { return Moored; }

	/** F5-12 (tests): foam puffs on the water right now on this machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voyage")
	int32 GetActiveWakePuffs() const;

	/** F5-12: one foam puff every this many cm the boat sails */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	float WakeSpacing = 190.f;

	/** F5-12: seconds a foam puff lasts */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	float WakeLife = 3.6f;

protected:
	UPROPERTY(ReplicatedUsing = OnRep_Voyage)
	EBoatVoyageState VoyageState = EBoatVoyageState::Away;

	UPROPERTY(ReplicatedUsing = OnRep_Voyage)
	float StateStartServerTime = 0.f;

	UFUNCTION()
	void OnRep_Voyage();

	UPROPERTY(ReplicatedUsing = OnRep_Berth)
	int32 BerthIndex = INDEX_NONE;

	UFUNCTION()
	void OnRep_Berth();

private:
	struct FBoatPiece
	{
		TWeakObjectPtr<AActor> Actor;
		/** The piece's map transform relative to the lead piece's map transform */
		FTransform RelToLead;
	};
	TArray<FBoatPiece> Boats;
	/** Each piece's transform on the map, taken the first time it is seen. G-28: shared by all boats, because a boat at a
	 *  berth lies over the places where others wait: a late joiner's setup must look at the map places, not at today's. */
	static TMap<TWeakObjectPtr<AActor>, FTransform> MapPoses;
	static FVector MapLocation(const AActor* Actor);
	/** Puts the actor back on its map place, or remembers where it stands when it is seen the first time */
	static void RestoreMapPose(AActor* Actor);
	FTransform Moored;
	/** G-28: where the boat stands on the map (Moored, until it has a berth) */
	FTransform MapMooring;
	FVector SeaDir = FVector::RightVector;
	EBoatVoyageState LastBroadcast = EBoatVoyageState::Away;
	bool bShown = true;

	TWeakObjectPtr<ABoatRouteActor> Route;

	/** F5-12: adds the small map actors standing on the lead hull (deck lanterns, people, lights) as pieces */
	void AddDeckRiders();

	/** Pose without bob: Alpha is already eased */
	void PathPoseNoBob(EBoatVoyageState State, float S, FVector& OutPos, float& OutYaw) const;

	// F5-12 wake (visual only)
	struct FWakePuff
	{
		TObjectPtr<UStaticMeshComponent> Mesh;
		TObjectPtr<UMaterialInstanceDynamic> MID;
		float Age = 0.f;
		float Life = 0.f;
		float StartSize = 100.f;
		float EndSize = 300.f;
		float StartOpacity = 0.6f;
		bool bActive = false;
	};
	TArray<FWakePuff> WakePuffs;
	FVector LastWakeStern = FVector::ZeroVector;
	FVector LastWakeBow = FVector::ZeroVector;
	bool bWakeStarted = false;
	float HullHalfLength = 350.f;
	float HullHalfWidth = 140.f;
	float WaterZ = 0.f;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> WakeMesh;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> WakeMaterial;
	void TickWake(float DeltaTime);
	void SpawnWakePuff(const FVector& At, float StartSize, float EndSize, float Opacity, float Life);

	void SetState(EBoatVoyageState NewState);
	double ServerNow() const;
	struct FPassenger
	{
		TWeakObjectPtr<AActor> Actor;
		FTransform OnHull;
	};
	TArray<FPassenger> Passengers;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Gangplank;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> BoardingRight;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> BoardingLeft;
	/** Lays the gangplank out or takes it in, on the side where the pier is */
	void UpdateGangplank();
	static bool IsPlankPiece(const AActor* Piece);
	/** G-169: the ship's lamps that cast shadows, but only while the local camera is near: a shadow map costs the GPU every frame */
	TArray<TWeakObjectPtr<UPointLightComponent>> ShadowLamps;
	FTimerHandle ShadowLampTimer;
	void CheckShadowLamps();
	/** Server: whoever is aboard or on the gangplank goes back on the pier.
	 *  G-169: bOnlyStuck: only who is inside the solid hull, a swimmer the ship came in over */
	void EvacuateToPier(bool bOnlyStuck = false);
	bool IsStuckInHull(const ACH_Prisoner* Prisoner) const;
	double NextEvacuation = 0.0;
	bool bWarnedAboard = false;
	/** Moored and in place: nothing moves any more */
	bool bSettled = false;
	/** Pose of the lead piece for the current state and age */
	FTransform ComputeLeadPose(float Age) const;
	void ApplyPose(const FTransform& Lead, bool bShow);
public:
	/** G-02: shows or hides what other actors attached to the boat pieces (a trader's night-look bulbs and lights):
	 *  hiding a map actor does not hide components that belong to another actor, so they stayed on the empty pier */
	void SyncAttachedVisibility();
	/** G-169: whether a ship's shadow lamp casts its shadow for a camera at this distance (cm) */
	static bool WantsLampShadow(bool bHasShadow, double Distance);
private:
	void FinishBoatSetup(bool bSeaSideFromOwner);

	/** G-28: the mooring and the route: the berth's, or else the boat's own on the map */
	void ResolveMooring();
};

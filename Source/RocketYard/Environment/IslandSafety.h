// Rocket Yard - G-169: the edges of the islands. The islands are open shells: whoever gets through a gap or falls through the ground is below them,
// swims about in the dark or falls for good. On the server this looks at every prisoner twice a second and puts him back up; the mines are left
// alone. It also knows how far a swimmer is from the shore, and lets the shark come up (AOpenSeaShark). The numbers are in DT_IslandSafety.
// The ground of the islands used to end in open water like a sheet: here the rest of the sea floor is laid out, down into the deep.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "Subsystems/WorldSubsystem.h"
#include "IslandSafety.generated.h"

class ACH_Prisoner;
class UPrimitiveComponent;
class UStaticMesh;

/** The one row ("Default") of DT_IslandSafety. Centimetres and seconds */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FIslandSafetyRow : public FTableRowBase
{
	GENERATED_BODY()

	/** The ground of the islands, by how the names of its meshes begin: nobody belongs below one of these */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ground")
	TArray<FString> Ground = { TEXT("SM_MainIsland_V2"), TEXT("SM_Nature_Volcano"), TEXT("SM_Nature_Seabed"), TEXT("SM_DormIsland_Grass"),
		TEXT("SM_DormIsland_Beach"), TEXT("SM_DormIsland_Cliff_"), TEXT("SM_DormIsland_Seabed") };
	/** Halls that were built into that ground, by the names of their meshes: down to their floor everybody is where he belongs */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ground")
	TArray<FString> Rooms = { TEXT("SM_RocketMineSilo_Workshop") };
	/** What is a shore for a swimmer besides that ground: piers, the bridge and the rocks off the coast. A ship that is there counts by itself */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ground")
	TArray<FString> Piers = { TEXT("SM_Fish_GrandPier"), TEXT("SM_Dorm_Pier_Mid"), TEXT("SM_Dorm_Pier_End"), TEXT("SM_Dorm_WoodPier"),
		TEXT("SM_WoodenBridge"), TEXT("SM_Dorm_Rock_SeaStack") };
	/** The sea floor that is laid out at the origin of the world when the level begins (Tools/Blender/build_seabed_g169.py) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ground")
	TArray<TSoftObjectPtr<UStaticMesh>> Seabed = { TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Art/DormIsland/SM_DormIsland_Seabed.SM_DormIsland_Seabed"))),
		TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Art/MainIsland/Nature/SM_Nature_Seabed_Slope.SM_Nature_Seabed_Slope"))) };

	/** The server looks this often */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Below") float CheckEvery = 0.5f;
	/** The floors of the mine behind the portal are all higher than this: who is lower has fallen through them */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Below") float LowestMineZ = 40.f;
	/** Back to where he stood last if that is no farther away than this, else onto the nearest ground above him */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Below") float BackRange = 1500.f;
	/** So far round him that ground is looked for */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Below") float SearchRange = 4000.f;
	/** Below the island again within this time: not back to the same place; the third time he wakes up in the dorm */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Below") float AgainSeconds = 20.f;

	/** G-175, "Sıkıştım" in the pause menu: he stands still so long first (s), then again only after UnstuckEvery, to ground at least UnstuckAway off;
	 *  UnstuckLeave: he has got away by himself */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Stuck") float UnstuckWait = 5.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Stuck") float UnstuckEvery = 60.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Stuck") float UnstuckAway = 300.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Stuck") float UnstuckLeave = 300.f;

	/** Ground no deeper under water than this is shore: he can stand there */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shore") float StandingDepth = 120.f;
	/** The shore is kept as points this far apart */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shore") float ShoreStep = 300.f;

	/** Never fails: without the table it is these numbers */
	static const FIslandSafetyRow& Get();
};

/** Everything the rule "is he below the island" reads (RocketYard.IslandSea.Safety tests it without a map) */
struct FIslandPlace
{
	/** Surfaces of one ground over him that look up, and those that look down: under an overhang there are as many of both */
	int32 LooksUp = 0;
	int32 LooksDown = 0;
	/** In the day's mine with its lift, or on a trial map with a mine of its own */
	bool bInDailyMine = false;
	/** In a hall built into the ground */
	bool bInRoom = false;
	/** In the mine behind the portal of the volcano, as far as its outline goes: that has no floor */
	bool bInPortalMine = false;
	double Z = 0.0;

	bool IsBelow(const FIslandSafetyRow& Rules) const
	{
		return LooksUp > LooksDown && !bInDailyMine && !bInRoom && !(bInPortalMine && Z > Rules.LowestMineZ);
	}
};

enum class EIslandWayBack : uint8
{
	LastPlace,
	NearestGround,
	Dorm
};

/** The outline of the islands for a swimmer: points on everything a prisoner can stand on */
struct ROCKETYARD_API FRYShore
{
	TArray<FVector2f> Points;
	float Step = 300.f;

	/** cm from here to the nearest of them, 0 on it; OutNearest is that point. Without any shore it is -1 */
	double Distance(const FVector2D& From, FVector2D* OutNearest = nullptr) const;
};

UCLASS()
class ROCKETYARD_API URYIslandSafety : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static URYIslandSafety* Get(const UObject* WorldContext);

	/** Server: this place lies below the ground of an island and in none of the mines */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Island")
	bool IsBelowIsland(const FVector& At) const;

	/** Server: cm to the nearest shore, pier or ship; -1 while the shore is not known (a map without islands) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Island")
	float GetShoreDistance(const FVector& At) const;
	double ShoreDistance(const FVector& At, FVector2D& OutNearest) const;

	/** Server: the nearest ground under the open sky with room for a standing prisoner; OutFeet is on it, at least From away */
	bool FindGroundNear(const FVector& At, FVector& OutFeet, double From = 0.0) const;

	/** Server: the firm, dry ground he stood on last */
	bool GetLastPlace(const ACH_Prisoner* Who, FVector& OutFeet) const;

	/** How often he was put back since the level began (for tests) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Island")
	int32 GetTimesPutBack() const { return TimesPutBack; }

	/** Falls: how often he has been below within AgainSeconds, this time included */
	static EIslandWayBack ChooseWayBack(const FIslandSafetyRow& Rules, int32 Falls, bool bHasPlace, double PlaceAway);

	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

private:
	struct FWatched
	{
		/** The ground under his feet when he stood firm and dry last */
		FVector Place = FVector::ZeroVector;
		bool bHasPlace = false;
		int32 Falls = 0;
		double FellAt = -1000.0;
	};

	/** On every machine: it is ground like the rest, a guest walks on it and sees it */
	static void LaySeabed(UWorld& World);
	/** Finds the ground and the piers once and measures the shore; false while the meshes have no collision yet */
	bool Survey();
	void Check();
	/** On his own feet, or swimming or falling: nobody else moves him */
	static bool MovesByHimself(const ACH_Prisoner& Who);
	FIslandPlace Look(const FVector& At) const;
	bool IsGround(const UPrimitiveComponent* What) const;
	bool HasRoom(const ACH_Prisoner& Who, const FVector& Feet) const;
	void PutBack(ACH_Prisoner& Who, FWatched& Watch);

	TArray<TWeakObjectPtr<UPrimitiveComponent>> Ground;
	TArray<TWeakObjectPtr<UPrimitiveComponent>> Rooms;
	FRYShore Shore;
	TMap<TWeakObjectPtr<ACH_Prisoner>, FWatched> Watched;
	float Wait = 0.f;
	int32 TimesPutBack = 0;
	bool bSurveyed = false;
};

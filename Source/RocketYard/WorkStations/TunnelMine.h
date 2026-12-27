// Rocket Yard - G-41: trial of the new mine. One floor: a hall with the elevator cage, a main gallery and five tunnels
// that are dug slice by slice. The rock only opens along a tunnel, so nobody can sneak past a slice without its support.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Engine/DataTable.h"
#include "Core/InteractableInterface.h"
#include "TunnelMine.generated.h"

class ACH_Prisoner;
class AMineCreature;
class APC_PrisonerController;
class UDataTable;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UPointLightComponent;
class UProceduralMeshComponent;
class USoundBase;
class UStaticMeshComponent;
enum class EMineCreatureType : uint8;

/** Tuning of the tunnel mine (DT_TunnelMine, row "Default") */
USTRUCT(BlueprintType)
struct FTunnelMineRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Slices to dig in each tunnel, behind its open mouth (at most ATunnelMine::MaxSlices) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tunnel") int32 SlicesPerTunnel = 5;
	/** How long the ceiling of the first slice holds without support, and how much less each deeper one does */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tunnel") float CeilingSeconds = 45.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tunnel") float CeilingSecondsLessPerSlice = 5.f;
	/** A single player gets this much more time */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tunnel") float SoloTimeFactor = 1.6f;
	/** Depth (cm) a blow takes out of the rock, anywhere / on the crack */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tunnel") float DigDepthCm = 60.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tunnel") float CrackDepthCm = 150.f;
	/** The slice opens when this part of it is dug; the rest falls by itself */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tunnel") float OpenAtFraction = 0.75f;
	/** Wood a post or a beam costs (0 = free, for the trial) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tunnel") int32 WoodPerPiece = 0;
	/** Iron ore in the first slice of an ordinary tunnel; every second slice gives one more, a rich tunnel double */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tunnel") int32 IronPerSlice = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creatures") int32 StartBats = 3;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creatures") int32 StartCrabs = 2;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creatures") int32 MaxCreatures = 7;
	/** Chance that a newly opened slice lets a rat out, and the pause between rats that come along the gallery (0 = none) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creatures") float RatChancePerSlice = 0.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Creatures") float RatEverySeconds = 75.f;
};

/** One tunnel, as the server decides it and every machine draws it */
USTRUCT()
struct FTunnelState
{
	GENERATED_BODY()

	/** Open slices counted from the mouth (the mouth itself is always open and supported) */
	UPROPERTY() uint8 Open = 1;
	/** Support pieces of the deepest open slice: 1 = left post, 2 = right post, 4 = beam */
	UPROPERTY() uint8 Support = 7;
	/** 0 = poor, 1 = ordinary, 2 = rich */
	UPROPERTY() uint8 Richness = 1;
	/** The crack on the face, in the face's own 0..255 coordinates */
	UPROPERTY() uint8 CrackU = 128;
	UPROPERTY() uint8 CrackZ = 128;
	/** Server time the unsupported ceiling was opened / comes down (0 = it holds) */
	UPROPERTY() float CrackleFrom = 0.f;
	UPROPERTY() float CollapseAt = 0.f;
	/** Depth dug out of the next slice, on a FaceW x FaceH grid (255 = the whole slice) */
	UPROPERTY() TArray<uint8> Dig;
};

UCLASS(Blueprintable)
class ROCKETYARD_API ATunnelMine : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ATunnelMine();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** [E]: a support piece, or the bell on the cage that starts a new trip */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override { return FText::GetEmpty(); }
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	/** The prompt of the part that is looked at (HUD) */
	FText GetDynamicInteractPrompt(const UPrimitiveComponent* HitComp) const;

	/** Server: a pickaxe blow on the mine's rock (the tools component traced it) */
	void HandlePickaxeHit(ACH_Prisoner* Miner, const FVector& HitWorldLoc);

	/** The tunnel a point is in (INDEX_NONE = gallery or hall) */
	int32 GetTunnelAt(const FVector& WorldLoc) const;
	/** The next point on the way through the open mine from one place to another (the mine has no nav mesh) */
	FVector GetWayPoint(const FVector& FromWorld, const FVector& ToWorld) const;
	/** Length of that way */
	float GetWayLength(const FVector& FromWorld, const FVector& ToWorld) const;
	/** The dark end of the gallery nearest to a point; rats come from there and flee to it */
	FVector GetGalleryEnd(const FVector& NearWorld) const;
	/** Where somebody who fainted in the mine wakes up */
	FVector GetHallWakeLocation() const;

	static ATunnelMine* Get(const UWorld* World);

	/** Builds the mine in an editor world (no play session) for pictures */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void Debug_BuildForEditorPicture();
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void Debug_SetTunnel(int32 Tunnel, int32 OpenSlices, int32 SupportMask, float DugFraction, int32 Richness);

	static constexpr int32 NumTunnels = 5;
	static constexpr int32 MaxSlices = 5;
	static constexpr int32 FaceW = 8;
	static constexpr int32 FaceH = 7;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|TunnelMine") TObjectPtr<USceneComponent> RootScene;
	/** The elevator cage standing in the hall; its bell starts a new trip */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|TunnelMine") TObjectPtr<UStaticMeshComponent> CageMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|TunnelMine") TObjectPtr<UInstancedStaticMeshComponent> Posts;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|TunnelMine") TObjectPtr<UInstancedStaticMeshComponent> Beams;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|TunnelMine") TObjectPtr<UInstancedStaticMeshComponent> Lamps;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|TunnelMine") TObjectPtr<UInstancedStaticMeshComponent> OreLumps;
	/** Translucent support pieces waiting to be put up: 3 per tunnel (left post, right post, beam) */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|TunnelMine") TArray<TObjectPtr<UStaticMeshComponent>> Ghosts;
	/** The glowing crack on each face */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|TunnelMine") TArray<TObjectPtr<UProceduralMeshComponent>> Cracks;
	UPROPERTY(Transient) TArray<TObjectPtr<UProceduralMeshComponent>> GalleryChunks;
	UPROPERTY(Transient) TArray<TObjectPtr<UProceduralMeshComponent>> TunnelChunks;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> SliceLights;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables") TObjectPtr<UDataTable> SettingsTable;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|TunnelMine") TObjectPtr<UMaterialInterface> RockMaterial;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|TunnelMine") TObjectPtr<USoundBase> PickSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|TunnelMine") TObjectPtr<USoundBase> BreakSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|TunnelMine") TObjectPtr<USoundBase> HammerSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|TunnelMine") TObjectPtr<USoundBase> BellSound;

	UPROPERTY(ReplicatedUsing = OnRep_Tunnels) TArray<FTunnelState> Tunnels;
	UFUNCTION() void OnRep_Tunnels();

	/** 0 = blow, 1 = blow on the crack, 2 = slice opened, 3 = support piece, 4 = collapse, 5 = bell */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_FX(FVector_NetQuantize Loc, uint8 Kind);

private:
	// ---- shape (local space: X along the gallery, tunnels leave it along +Y or -Y; V = distance from the gallery's axis) ----
	float TunnelX(int32 T) const;
	float TunnelSide(int32 T) const;
	/** Tunnel space (U across, V along, Z up) <-> actor space */
	FVector ToLocal(int32 T, float U, float V, float Z) const;
	float DugDepthAt(int32 T, float U, float Z) const;
	/** > 0 inside rock, < 0 in air, about centimetres */
	float RockAt(const FVector& P) const;
	float FaceV(int32 T) const;
	/** Where the visible face is at (U, Z) */
	float FindFaceV(int32 T, float U, float Z) const;
	void BuildChunk(UProceduralMeshComponent* Mesh, const FIntVector& From, const FIntVector& To);
	void BuildTunnelChunk(int32 T, int32 K);
	void BuildGalleryChunk(int32 K);
	void BuildCrack(int32 T);

	void BuildAll();
	/** Redraws what changed between Shown and Tunnels */
	void ShowChanges();
	void ShowSupports();

	// ---- server ----
	const FTunnelMineRow& Settings() const;
	void NewTrip();
	void ServerStep();
	void OpenSlice(int32 T, ACH_Prisoner* Miner);
	void Collapse(int32 T);
	void PlaceCrack(int32 T);
	void InstallPiece(int32 T, int32 Piece, APC_PrisonerController* PC);
	void SpawnStartCreatures();
	AMineCreature* SpawnCreature(EMineCreatureType Type, const FVector& LocalLoc, float Yaw);
	int32 CountCreatures() const;
	void Changed();
	float Now() const;
	const UPrimitiveComponent* TraceAimed(const AController* Interactor) const;

	TArray<FTunnelState> Shown;
	TArray<float> NextDust;
	TMap<TWeakObjectPtr<AController>, double> LastUse;
	FTimerHandle StepTimer;
	float NextRatAt = 0.f;
	int32 StepCount = 0;
	/** Deepest slice whose ore has been dropped, per tunnel: a collapsed slice gives none the second time (server) */
	TArray<uint8> Emptied;
	/** The bell wipes everybody's tunnels: it needs a second press and rings at most every 30 s (server) */
	double NextTripAt = 0.0;
	double ConfirmUntil = 0.0;
	TWeakObjectPtr<AController> ConfirmBy;
	bool bBuilt = false;
};

#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "CaveCarvableWall.generated.h"

class ACaveEmbeddedFindActor;
class ACaveMinecart;
class ACaveNoiseManager;
class UProceduralMeshComponent;

USTRUCT(BlueprintType)
struct FCaveCarveStamp
{
	GENERATED_BODY()

	UPROPERTY()
	FVector LocalHitPos = FVector::ZeroVector;

	UPROPERTY()
	float Radius = 80.f;

	UPROPERTY()
	float Depth = 42.f;
};

/**
 * Seamless, organic carvable dirt/rock wall (NO cubes!).
 * Swinging the pickaxe with Left Click carves smooth craters right out of the dirt/rock mesh
 * and updates collision in real time, physically uncovering half-buried ores and absurd props
 * that are embedded inside the soil!
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ACaveCarvableWall : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACaveCarvableWall();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|CarveWall")
	TObjectPtr<UProceduralMeshComponent> WallMesh;

	/** Width of the carvable wall face along local Y (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	float WallWidth = 1120.f;

	/** Height of the carvable wall face along local Z (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	float WallHeight = 390.f;

	/** Maximum depth vertices can be carved inward (-X) before hitting unbreakable Bedrock (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	float MaxCarveDepth = 450.f;

	/** Grid subdivisions for smooth organic sculpting (no blocky cubes!). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	int32 SegsY = 56;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	int32 SegsZ = 16;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	int32 LayoutSeed = 2026;

	/** Number of hidden ores/props buried inside this wall at varying depths. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	int32 EmbeddedFindCount = 7;

	/** Probability boost for Diamonds in deeper rooms (0.20 = CentralHall, 0.45 = CrystalChamber). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	float RareFindBias = 0.20f;

	/** If true, carving deep enough breaks through to open the permanent Rocket Silo passage! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	bool bIsSecretPassageWall = false;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	TObjectPtr<ACaveNoiseManager> LinkedNoiseManager;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|CarveWall")
	TObjectPtr<ACaveMinecart> LinkedMinecart;

	UPROPERTY(ReplicatedUsing = OnRep_CarveStamps, BlueprintReadOnly, Category = "RocketYard|CarveWall")
	TArray<FCaveCarveStamp> ReplicatedCarves;

	UPROPERTY(ReplicatedUsing = OnRep_PassageOpened, BlueprintReadOnly, Category = "RocketYard|CarveWall")
	bool bPassageBrokenThrough = false;

	/** Called by CH_Prisoner::Server_PickaxeSwing when pickaxe hits this organic wall. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|CarveWall")
	void HandlePickaxeCarve(AController* Interactor, const FVector& WorldImpactPoint, const FVector& WorldImpactNormal);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }

protected:
	UFUNCTION()
	void OnRep_CarveStamps();

	UFUNCTION()
	void OnRep_PassageOpened();

private:
	void BuildBaseSurface();
	void BuildBedrockBackingSection();
	void ApplyStampToDepths(const FCaveCarveStamp& Stamp, bool& OutHitBedrock, float& OutMaxLocalDepth);
	void RebuildMeshSection();
	void SpawnEmbeddedFindsServer();
	void ApplyWallMaterial();

	TArray<float> VertexDepths;   // Carve depth (>= 0, pushes vertex along local -X)
	TArray<float> BaseRelief;     // Organic uneven rock/dirt starting relief
	TArray<FVector> Vertices;
	TArray<int32> Triangles;
	TArray<FVector> Normals;
	TArray<FVector2D> UVs;
	TArray<FLinearColor> VertexColors;
	int32 AppliedStampCount = 0;
};

// Rocket Yard - G-150: the racks where a prisoner takes his tools: pick and headlamp at the mine, the axe at the wood workshop, the rod at the fishing pier.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "ToolStand.generated.h"

class UBoxComponent;
class UDataTable;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/** Which rack it is; that says what hangs on it as well */
UENUM(BlueprintType)
enum class EToolStandKind : uint8
{
	/** The pick and the headlamp */
	Mine,
	/** The axe */
	Wood,
	/** The fishing rod */
	Shore,
	Num UMETA(Hidden)
};

/** One rack on the island (DT_ToolStands) */
USTRUCT(BlueprintType)
struct FToolStandRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ToolStand") EToolStandKind Kind = EToolStandKind::Mine;
	/** On the ground under the middle of the rack */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ToolStand") FVector Location = FVector::ZeroVector;
	/** Its front looks this way */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ToolStand") float Yaw = 0.f;
};

/** Everybody takes his own tool here; the rack never runs empty. Who owns what: UCOMP_PrisonerTools::HasTool. The game mode puts the racks there. */
UCLASS()
class ROCKETYARD_API AToolStand : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AToolStand();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Take; }

	/** Server: one rack for each row of DT_ToolStands. From then on a prisoner owns only what he has taken */
	static void SpawnAll(UWorld* World);
	/** The tools (a bit for each of UCOMP_PrisonerTools::Pick...) that a rack of this world hands out; the others everybody has from the start */
	static uint8 OfferedIn(const UWorld* World);
	/** A rack with this tool is so near that he is likely there for it */
	static bool IsNearStandOf(const AActor* Who, int32 ToolIndex);

	uint8 GetTools() const;

	/** Pictures in the editor (never in a game) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void SetKindForTest(EToolStandKind NewKind);

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|ToolStand") TObjectPtr<UStaticMeshComponent> Rack;
	/** What the use key finds and nobody walks through */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|ToolStand") TObjectPtr<UBoxComponent> Block;
	/** The tools as they hang on it, and the reel of the rod */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|ToolStand") TArray<TObjectPtr<UStaticMeshComponent>> Shown;

	UPROPERTY(ReplicatedUsing = OnRep_Kind, EditAnywhere, Category = "RocketYard|ToolStand") EToolStandKind Kind = EToolStandKind::Mine;
	UFUNCTION() void OnRep_Kind();

	/** cm from the rack; a bit more than the use key reaches (UCOMP_PrisonerInteraction::InteractRange) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|ToolStand") float Reach = 345.f;
	/** Seconds between two uses of one prisoner */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|ToolStand") float UseEvery = 0.5f;
	/** See IsNearStandOf, cm */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|ToolStand") float WorkRange = 2200.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|ToolStand") TObjectPtr<UDataTable> Places;
	/** In the order of EToolStandKind */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|ToolStand") TArray<TObjectPtr<UStaticMesh>> Racks;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|ToolStand") TArray<TObjectPtr<USoundBase>> TakeSounds;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|ToolStand") TObjectPtr<USoundAttenuation> NearSound;

	UFUNCTION(NetMulticast, Unreliable) void Multicast_Taken();

private:
	void Dress();

	/** Server: when each player used it last */
	TMap<TWeakObjectPtr<AController>, double> LastUse;
};

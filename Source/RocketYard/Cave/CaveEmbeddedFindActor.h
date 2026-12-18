#pragma once

#include "CoreMinimal.h"
#include "Cave/CaveAbsurdPropActor.h"
#include "Cave/CaveWorkNode.h"
#include "CaveEmbeddedFindActor.generated.h"

class UPointLightComponent;

UENUM(BlueprintType)
enum class ECaveEmbeddedFindKind : uint8
{
	IronOre			UMETA(DisplayName = "Demir Cevheri"),
	GoldNugget		UMETA(DisplayName = "Ham Altin Kulcesi"),
	DiamondCluster	UMETA(DisplayName = "Parlayan Elmas Damari"),
	AbsurdProp		UMETA(DisplayName = "Gomulu Garip Cisim")
};

/**
 * Half-buried ore or absurd prop sticking out of a freshly dug dirt/rock wall.
 * Player interacts with [E] to play the extraction mini-game and free it from the soil!
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ACaveEmbeddedFindActor : public ACaveWorkNode
{
	GENERATED_BODY()

public:
	ACaveEmbeddedFindActor();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UPointLightComponent> FindGlowLight;

	UPROPERTY(ReplicatedUsing = OnRep_FindSetup, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	ECaveEmbeddedFindKind FindKind = ECaveEmbeddedFindKind::GoldNugget;

	UPROPERTY(ReplicatedUsing = OnRep_FindSetup, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	ECaveAbsurdPropType EmbeddedPropType = ECaveAbsurdPropType::OldPrisonRadio;

	/** Called by PC_PrisonerController_K2 when the player completes the extraction minigame. Returns true if handled. */
	bool HandleExtractionComplete(AController* Interactor, bool bSuccess, bool bPerfectExtract, int32 MissCount);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	UFUNCTION()
	void OnRep_FindSetup();

	virtual FText DiamondFindName() const override;

private:
	void ApplyEmbeddedVisuals();
	void SettleDiamondKind();
};

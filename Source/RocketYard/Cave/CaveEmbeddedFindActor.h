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
 * A diamond is broken out with the pickaxe's own swings instead (G-25).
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
	bool HandleExtractionComplete(AController* Interactor, bool bSuccess, int32 MissCount);

	/** The kind says it on every machine (VeinMode is the server's, and late there: the wall sets the kind after the spawn) */
	virtual bool IsDiamond() const override { return FindKind == ECaveEmbeddedFindKind::DiamondCluster; }

	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	UFUNCTION()
	void OnRep_FindSetup();

	virtual void GiveDiamond(APC_PrisonerController* Miner) override;

private:
	void ApplyEmbeddedVisuals();
};

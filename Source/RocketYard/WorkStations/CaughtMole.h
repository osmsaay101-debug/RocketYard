#pragma once

#include "CoreMinimal.h"
#include "WorkStations/CaughtSeaActor.h"
#include "CaughtMole.generated.h"

/**
 * G-341: the mole that came out of the ground with the cob: it kicks in his hands like a fish, is slapped like one ([LMB] twice), and then it
 * brings up the cob and what the moles took that day. Let go before that it digs itself in with all of it.
 * Everything about holding and slapping is ACaughtSeaActor; this is only another body and another end.
 */
UCLASS()
class ROCKETYARD_API ACaughtMole : public ACaughtSeaActor
{
	GENERATED_BODY()

public:
	ACaughtMole();

	/** Server: into his empty hands, with this in its belly */
	static bool PutInHands(ACH_Prisoner& Who, const FVector& From, const TArray<FInventoryItemData>& InBelly);
	/** "2 Mısır, 1 Mor Tomurcuk" */
	static FString TextOf(const TArray<FInventoryItemData>& Things);

	virtual bool IsMole() const override { return true; }
	virtual bool DropFromHolder(ACH_Prisoner* Holder, bool bOnPurpose = false) override;
	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	virtual bool GetModelBox(FBox& Out) const override;
	virtual void BendTail(float Part) override;
	virtual void RefreshMeshAndCollision() override;
	virtual FString GetGrabbedLine() const override;
	virtual void DropByItself() override;
	virtual void GiveFishTo(ACH_Prisoner* To) override;

private:
	/** Out of the hands and into the ground; bWithLoot: what it has is gone with it */
	void Leave(ACH_Prisoner* From, bool bWithLoot);

	/** Turns the standing mole of the field into the directions of a held fish */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> Stand;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> Head;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> ArmLeft;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> ArmRight;

	/** Server */
	TArray<FInventoryItemData> Belly;
};

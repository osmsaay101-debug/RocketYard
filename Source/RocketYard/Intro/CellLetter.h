// Rocket Yard - G-310, G-311: a sheet of paper one looks at and reads with [E]. One lies on the bed of every cell, from somebody who sat there before,
// with a lock pick beside it: who has read it knows how to open his lock and keeps that for good. The other hangs among the plans of the hidden workshop,
// and on the bench there lies the journal that tells how the rocket is built (G-350).
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "CellLetter.generated.h"

class ASolitaryCell;
class UBoxComponent;
class UStaticMeshComponent;

UENUM()
enum class ERYLetter : uint8
{
	Cell,
	Workshop,
	/** G-350: the rocket journal; UWBP_Journal has what is written in it */
	Journal
};

UCLASS()
class ROCKETYARD_API ACellLetter : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACellLetter();

	/** Server: one on the bed of every cell and the two in the workshop. No cells (a small test map): none at all */
	static void SpawnAll(UWorld* World, const TArray<TObjectPtr<ASolitaryCell>>& Cells);

	/** What is written on it. The journal has pages of its own */
	static FString TextOf(ERYLetter Kind);

	/** The lock wants somebody who has read the letter. Not in unattended runs: the tests of the lock are older (ry.LockSkill) */
	static bool LockWantsSkill();

	ERYLetter GetKind() const { return Kind; }

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override;

protected:
	virtual void BeginPlay() override;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Sheet;

	/** Only seen by who has not learnt it yet */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Pick;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(Replicated)
	ERYLetter Kind = ERYLetter::Cell;
};

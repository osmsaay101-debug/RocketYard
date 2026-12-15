#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Core/ServerSessions.h"
#include "WorkNodeBase.generated.h"

class APC_PrisonerController;

UCLASS(Blueprintable)
class ROCKETYARD_API AWorkNodeBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AWorkNodeBase();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|WorkNode")
	EWorkJobType JobType = EWorkJobType::Fishing;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|WorkNode")
	FInventoryItemData NormalDrop;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|WorkNode")
	TArray<FInventoryItemData> ContrabandDrops;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|WorkNode")
	float BaseContrabandChance = 0.2f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|WorkNode")
	float CoopBonusChance = 0.2f;

	/** Minimum seconds required before a work mini-game session can be completed on the server. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|WorkNode")
	float MinWorkDuration = 1.2f;

	/** Seconds before an idle work mini-game session expires. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|WorkNode")
	float WorkSessionTimeout = 35.f;

	/** Brief per-player cooldown after completing work at this node. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|WorkNode")
	float WorkCooldownSeconds = 1.5f;

	/** Server-only: opens a work session for Worker and returns its SessionId (0 if rejected). */
	int32 BeginWorkSession(APC_PrisonerController* Worker);

	/** Server-only: cancels an active work session for Worker. */
	void CancelWorkSession(APC_PrisonerController* Worker);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|WorkNode")
	bool CompleteWorkMiniGame(APC_PrisonerController* Worker, int32 SessionId);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|WorkNode")
	void BP_StartWorkMiniGame(APC_PrisonerController* Worker);

protected:
	RocketYardSessions::TSessionStore<RocketYardSessions::FWorkNodeSession> ActiveWorkSessions;
	TMap<TWeakObjectPtr<const APC_PrisonerController>, double> PlayerCooldownEndTimes;
};

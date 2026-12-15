#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "GameFramework/Actor.h"
#include "PrisonMiniGameActor.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;

UENUM()
enum class EPrisonMiniGame : uint8
{
	LockPick,   // Stop the needle in three shrinking zones; input 1 = lock opened, 0 = given up
	Cooking,    // Stop the rising heat in the green zone; input = 2 perfect, 1 edible, 0 burnt
	Dice,       // Pick a bet; input = the bet
	ArmWrestle, // Mash; input = presses since the last message
};

/** A spot in the world that starts a small game. The screen runs on the client, stakes and rewards stay on the server. */
UCLASS(Abstract)
class ROCKETYARD_API APrisonMiniGameActor : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	APrisonMiniGameActor();

	virtual EPrisonMiniGame GetMiniGame() const { return EPrisonMiniGame::LockPick; }

	/** Near enough, conscious and allowed to play; checked for every input */
	virtual bool CanPlay(const APC_PrisonerController* Player) const;

	/** Server: input from a player who passed CanPlay */
	virtual void HandleInput(APC_PrisonerController* Player, int32 Value) {}

protected:
	static ACH_Prisoner* GetPrisoner(const APC_PrisonerController* Player);
	static void Tell(APC_PrisonerController* Player, const FString& Message, ENotifySeverity Severity = ENotifySeverity::Info);

	float PlayRange = 450.f;
};

#include "Player/RYPlayerInput.h"
#include "Activities/Instrument.h"
#include "Core/RYKeys.h"
#include "GameFramework/PlayerController.h"

bool URYPlayerInput::InputKey(const FInputKeyEventArgs& Params)
{
	if (ARYInstrument::HandleKey(GetOuterAPlayerController(), Params.Key, Params.Event))
	{
		return true; // G-323: while he plays an instrument the keys are its notes
	}
	const FKey Meaning = RYKeys::Meant(Params.Key);
	if (Meaning == Params.Key)
	{
		return Super::InputKey(Params);
	}
	if (!Meaning.IsValid())
	{
		return false; // he has given its job to another key
	}
	FInputKeyEventArgs Mine = Params;
	Mine.Key = Meaning;
	return Super::InputKey(Mine);
}

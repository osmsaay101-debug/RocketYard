#include "Player/RYPlayerInput.h"
#include "Core/RYKeys.h"

bool URYPlayerInput::InputKey(const FInputKeyEventArgs& Params)
{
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

#pragma once

#include "CoreMinimal.h"
#include "InputCoreTypes.h"

/**
 * G-246: the player's own keys. The whole game goes on naming the keys as they are written in it ("[E]", EKeys::Tab): those are the MEANINGS.
 * What he really presses is turned into a meaning before anything sees it (URYPlayerInput; windows ask Meant), and a meaning is
 * turned into his key where it is drawn (RYKit::Key, FRYKeyMark, notices). So a new key needs one line in the list of RYKeys.cpp and nothing else.
 * The mouse's own two buttons, Esc and Enter are fixed.
 */
namespace RYKeys
{
	enum class EGroup : uint8 { Move, Use, Tools, Other };

	struct FAction
	{
		const TCHAR* Id;      // in the settings file
		FKey Key;             // the meaning, also the key he has before he changes it
		const TCHAR* Written; // as the texts of the game write it
		const TCHAR* Words;   // in the settings
		EGroup Group;
	};

	ROCKETYARD_API const TArray<FAction>& Actions();
	/** His key for every action, in the order of Actions() */
	ROCKETYARD_API TArray<FKey> Current();
	ROCKETYARD_API TArray<FKey> Defaults();
	/** Uses them from now on and writes them down */
	ROCKETYARD_API void Save(const TArray<FKey>& Keys);
	/** Gives an action a key; whoever has that key now takes the old one of this action. False: this key cannot be used */
	ROCKETYARD_API bool Give(TArray<FKey>& Keys, int32 Action, const FKey& Key);

	/** What the pressed key means; an invalid key when it means nothing any more */
	ROCKETYARD_API FKey Meant(const FKey& Pressed);
	/** His key for that meaning */
	ROCKETYARD_API FKey KeyFor(const FKey& Meaning);
	/** As it stands on a key: "E", "BOŞLUK", "SOL SHIFT" */
	ROCKETYARD_API FString Label(const FKey& Key);
	/** "E" or "7 / Q" as the game writes it -> with his keys. Anything else stays */
	ROCKETYARD_API FString Shown(const FString& Written);
	/** Every "[E]" in a sentence -> his key */
	ROCKETYARD_API FString InText(const FString& Sentence);
	/** Counts the changes: who drew a key looks whether it is still the right one */
	ROCKETYARD_API int32 Revision();
	DECLARE_MULTICAST_DELEGATE(FOnChanged);
	ROCKETYARD_API FOnChanged& OnChanged();
}

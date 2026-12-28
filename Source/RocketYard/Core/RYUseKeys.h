#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "InputCoreTypes.h"

/**
 * G-94: which key does what to a thing. This is the only place that decides it: the key bindings, the server's check, the
 * prompts and the key list of the settings all ask here.
 *   E: takes a thing into the hand and puts it down again; doors, buttons, sellers, stations.
 *   F: gets on a vehicle, a cart or a seat and off again; opens and shuts the tuktuk's tailgate ([E] loads there); takes hold of a basket or a cart's box and lets go of it.
 * G-246: these are meanings, the player may have put them on other keys (RYKeys).
 * With nothing to get on or to hold in front of him, F is the shove.
 *   Q (G-103): lets go of what is in his hands, whatever it is: it lies on the ground before him.
 */
namespace RYUseKeys
{
	/** The key that gets on and holds, not the one that takes and uses */
	inline bool IsHoldKey(ERYUse Use) { return Use == ERYUse::Ride || Use == ERYUse::Hold; }
	inline FKey KeyOf(ERYUse Use) { return IsHoldKey(Use) ? EKeys::F : EKeys::E; }
	/** G-53: takes a tied rocket chair off its hook. A ball has no key of its own: empty hands kick and throw with the left mouse button (G-113) */
	inline FKey UntieKey() { return EKeys::G; }
	inline FKey DropKey() { return EKeys::Q; }

	inline FString Tag(const FKey& Key) { return FString::Printf(TEXT("[%s]"), *Key.GetFName().ToString()); }
	/** "[F]", for a line that names several keys */
	inline FString Tag(ERYUse Use) { return Tag(KeyOf(Use)); }
	/** A prompt: "[F] Tuktuku Sur" */
	inline FText Line(ERYUse Use, const FString& Words) { return FText::FromString(Tag(Use) + TEXT(" ") + Words); }

	/** Takes the "[F] " off the front of a prompt and returns "F"; empty when the prompt names no key */
	inline FString TakeKeyOff(FString& InOutLine)
	{
		int32 End = INDEX_NONE;
		if (!InOutLine.StartsWith(TEXT("[")) || !InOutLine.FindChar(TEXT(']'), End))
		{
			return FString();
		}
		const FString Key = InOutLine.Mid(1, End - 1);
		InOutLine = InOutLine.Mid(End + 1).TrimStart();
		return Key;
	}
}

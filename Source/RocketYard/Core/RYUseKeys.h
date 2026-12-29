#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "InputCoreTypes.h"

/**
 * G-94: which key does what to a thing. This is the only place that decides it: the key bindings, the server's check, the
 * prompts and the key list of the settings all ask here.
 *   E: takes a thing into the hand, whatever it is (a log, a basket, a cart's box), and puts it where it belongs; doors, buttons, sellers, stations.
 *   F: sits down or gets on, and gets up or off again, whatever it is (a game table, a bed, a cart); pushes and rights a vehicle; the tuktuk's
 *      tailgate ([E] loads there).
 * G-293: docs/TUSLAR.md has the whole table; nothing may take, sit or leave with another key than these.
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

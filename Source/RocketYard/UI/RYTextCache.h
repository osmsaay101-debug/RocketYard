#pragma once

#include "CoreMinimal.h"
#include "Components/TextBlock.h"

/**
 * F7-10: remembers the last string each text block got, so a widget that recomputes its texts every frame
 * only calls SetText (which invalidates layout) when the value really changed.
 */
struct FRYTextCache
{
	/** Sets Text to Value if it differs from what this cache last gave it. Returns true when it changed. */
	bool Set(UTextBlock* Text, const FString& Value)
	{
		if (!Text)
		{
			return false;
		}
		if (FString* Last = LastValues.Find(Text))
		{
			if (*Last == Value)
			{
				return false;
			}
			*Last = Value;
		}
		else
		{
			LastValues.Add(Text, Value);
		}
		Text->SetText(FText::FromString(Value));
		return true;
	}

	/** Forgets one text block (call when something else wrote to it) or everything. */
	void Forget(const UTextBlock* Text) { LastValues.Remove(Text); }
	void Reset() { LastValues.Reset(); }

private:
	TMap<const UTextBlock*, FString> LastValues;
};

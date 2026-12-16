#include "Cave/CaveStateSubsystem.h"

void UCaveStateSubsystem::SaveCart(FName Key, int32 StoredOreCount, float TrackProgress)
{
	FCaveCartSavedState& S = Carts.FindOrAdd(Key);
	S.StoredOreCount = StoredOreCount;
	S.TrackProgress = TrackProgress;
}

bool UCaveStateSubsystem::RestoreCart(FName Key, int32& OutStoredOreCount, float& OutTrackProgress) const
{
	if (const FCaveCartSavedState* S = Carts.Find(Key))
	{
		OutStoredOreCount = S->StoredOreCount;
		OutTrackProgress = S->TrackProgress;
		return true;
	}
	return false;
}

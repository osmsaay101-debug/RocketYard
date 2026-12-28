#include "Core/RY_SaveGame.h"
#include "Escape/RocketSiteBase.h"
#include "Player/COMP_PrisonerTools.h"

void URY_SaveGame::Upgrade()
{
	if (SaveVersion < 2)
	{
		// G-53: the five parts became twelve. An old part stands for the new parts of its place; the tasks done in the
		// unfinished stage were one new part each
		static const int32 PartsAtStage[] = { 0, 3, 6, 9, 11, ARocketSiteBase::PartCount };
		const int32 Stage = FMath::Clamp(static_cast<int32>(RocketStage), 0, 5);
		RocketPartsBuilt = Stage >= 4 ? PartsAtStage[Stage] : FMath::Min(PartsAtStage[Stage] + FMath::Clamp(RocketTasksDone, 0, 3), 11);

		static const FName OldParts[] = { TEXT("RocketFrame"), TEXT("TitaniumHull"), TEXT("FuelTanks"), TEXT("RocketEngine"), TEXT("NavChip") };
		TArray<FName> Owned;
		for (int32 Old = 0; Old < UE_ARRAY_COUNT(OldParts); ++Old)
		{
			for (int32 Number = PartsAtStage[Old] + 1; RocketPartsOwned.Contains(OldParts[Old]) && Number <= PartsAtStage[Old + 1]; ++Number)
			{
				if (Number > RocketPartsBuilt)
				{
					Owned.AddUnique(ARocketSiteBase::GetPartAt(Number));
				}
			}
		}
		RocketPartsOwned = Owned;

		// The old seats were part of the rocket: they become chairs that are tied down already
		RocketChairs.Reset();
		for (int32 i = 0; i < FMath::Clamp(RocketSeatCapacity, 0, ARocketSiteBase::MaxSeats); ++i)
		{
			FRYSavedChair Chair;
			Chair.Look = static_cast<uint8>(i);
			Chair.Slot = i;
			RocketChairs.Add(Chair);
		}
	}
	if (SaveVersion < 3)
	{
		// G-150: until then everybody had all tools from the first minute; he keeps them
		for (FRYPrisonerRecord& Player : Players)
		{
			Player.OwnedTools = UCOMP_PrisonerTools::AllTools;
		}
	}
	if (SaveVersion < 4)
	{
		// G-218: until then the parts went on in the order of their numbers; what was bought lies at the pallet now
		RocketPartsMask = (1 << FMath::Clamp(RocketPartsBuilt, 0, ARocketSiteBase::PartCount)) - 1;
	}
	if (SaveVersion < 5)
	{
		// G-268: until then nothing stood in the way to the rocket. Whoever has begun with it keeps his way
		const bool bRocketBegun = RocketPartsBuilt > 0 || RocketPartsMask != 0 || RocketPartsOwned.Num() > 0 || RocketPartsOrdered.Num() > 0 || RocketChairs.Num() > 0 || RocketFits.Num() > 0;
		TunnelStones.Reset();
		if (bRocketBegun)
		{
			TunnelStones.Add(0);
		}
	}
	SaveVersion = CurrentVersion;
}

// Rocket Yard - G-173: what a prisoner did in this match
#include "Core/RYMatchStats.h"

#include "Core/PS_Prisoner.h"
#include "GameFramework/Controller.h"
#include "GameFramework/Pawn.h"

namespace
{
	int32* FieldOf(FRYMatchStats& Of, ERYStat What)
	{
		switch (What)
		{
		case ERYStat::Fish: return &Of.Fish;
		case ERYStat::Corn: return &Of.Corn;
		case ERYStat::Wood: return &Of.Wood;
		case ERYStat::Stone: return &Of.Stone;
		case ERYStat::Goods: return &Of.Goods;
		case ERYStat::Gems: return &Of.Gems;
		case ERYStat::Earned: return &Of.Earned;
		case ERYStat::Gambled: return &Of.Gambled;
		case ERYStat::Caught: return &Of.Caught;
		case ERYStat::RocketParts: return &Of.RocketParts;
		default: return nullptr;
		}
	}

	/** What a hard-working prisoner brings in one match: it makes fish and money comparable */
	double UsualOf(ERYStat What)
	{
		switch (What)
		{
		case ERYStat::Fish: return 20.0;
		case ERYStat::Corn: return 39.0;
		case ERYStat::Wood: return 50.0;
		case ERYStat::Stone: return 25.0;
		case ERYStat::Goods: return 6.0;
		case ERYStat::Gems: return 3.0;
		case ERYStat::Earned: return 800.0;
		case ERYStat::Gambled: return 300.0;
		case ERYStat::Caught: return 2.0;
		case ERYStat::RocketParts: return 3.0;
		default: return 1.0;
		}
	}

	const TCHAR* TitleOf(ERYStat What, int32 Count)
	{
		switch (What)
		{
		case ERYStat::Fish: return TEXT("Balıkların Kâbusu");
		case ERYStat::Corn: return TEXT("Tarla Faresi");
		case ERYStat::Wood: return TEXT("İki Ayaklı Testere");
		case ERYStat::Stone: return TEXT("İnsan Köstebek");
		case ERYStat::Goods: return TEXT("Kaçakçı Başı");
		case ERYStat::Gems: return TEXT("Pırlanta Parmak");
		case ERYStat::Earned: return TEXT("Para Babası");
		case ERYStat::Gambled: return Count > 0 ? TEXT("Şansı Yaver") : TEXT("Kumarhanenin Sponsoru");
		case ERYStat::Caught: return TEXT("Hücrenin Demirbaşı");
		case ERYStat::RocketParts: return TEXT("Roket Ustası");
		default: return TEXT("");
		}
	}
}

int32 FRYMatchStats::Get(ERYStat What) const
{
	const int32* Field = FieldOf(const_cast<FRYMatchStats&>(*this), What);
	return Field ? *Field : 0;
}

void FRYMatchStats::Add(ERYStat What, int32 Count)
{
	if (int32* Field = FieldOf(*this, What))
	{
		constexpr int64 Most = 999999999;
		*Field = static_cast<int32>(FMath::Clamp<int64>(static_cast<int64>(*Field) + Count, What == ERYStat::Gambled ? -Most : 0, Most));
	}
}

APS_Prisoner* RYStats::PlayerOf(AActor* Who)
{
	if (!IsValid(Who))
	{
		return nullptr;
	}
	if (const APawn* Pawn = Cast<APawn>(Who))
	{
		return Pawn->GetPlayerState<APS_Prisoner>();
	}
	if (const AController* Controller = Cast<AController>(Who))
	{
		return Controller->GetPlayerState<APS_Prisoner>();
	}
	return Cast<APS_Prisoner>(Who);
}

void RYStats::Add(AActor* Who, ERYStat What, int32 Count)
{
	if (APS_Prisoner* Player = Count != 0 ? PlayerOf(Who) : nullptr; Player && Player->HasAuthority())
	{
		Player->Stats.Add(What, Count);
	}
}

void RYStats::AddSale(AActor* Seller, FName ItemId, int32 Pieces, int32 Money)
{
	Add(Seller, IsGem(ItemId) ? ERYStat::Gems : ERYStat::Goods, Pieces);
	Add(Seller, ERYStat::Earned, Money);
}

bool RYStats::IsGem(FName ItemId)
{
	static const TSet<FName> Gems = { TEXT("Diamond"), TEXT("Emerald"), TEXT("MineRuby"), TEXT("VolcanoDiamond"), TEXT("RarePearl") };
	return Gems.Contains(ItemId);
}

TArray<FText> RYStats::Titles(TConstArrayView<FRYMatchStats> Players)
{
	// Of all that is left the one who stands out most gets his title, then the next. Who has less than half of what the best one has of a
	// thing is no champion of it
	constexpr double NearTheBest = 0.5;
	constexpr int32 NumStats = static_cast<int32>(ERYStat::Num);

	TArray<FText> Out;
	Out.SetNum(Players.Num());
	double Best[NumStats] = {};
	for (int32 What = 0; What < NumStats; ++What)
	{
		for (const FRYMatchStats& Player : Players)
		{
			Best[What] = FMath::Max(Best[What], FMath::Abs(static_cast<double>(Player.Get(static_cast<ERYStat>(What)))));
		}
	}
	TArray<bool> Named;
	Named.SetNumZeroed(Players.Num());
	bool bGiven[NumStats] = {};
	for (int32 Round = 0; Round < Players.Num(); ++Round)
	{
		int32 Who = INDEX_NONE, Which = INDEX_NONE;
		double Most = 0.0;
		for (int32 i = 0; i < Players.Num(); ++i)
		{
			for (int32 What = 0; What < NumStats && !Named[i]; ++What)
			{
				const double Has = FMath::Abs(static_cast<double>(Players[i].Get(static_cast<ERYStat>(What))));
				const double Worth = Has / UsualOf(static_cast<ERYStat>(What));
				if (!bGiven[What] && Has > 0.0 && Has >= Best[What] * NearTheBest && Worth > Most)
				{
					Most = Worth;
					Who = i;
					Which = What;
				}
			}
		}
		if (Who == INDEX_NONE)
		{
			break;
		}
		Named[Who] = bGiven[Which] = true;
		Out[Who] = FText::FromString(TitleOf(static_cast<ERYStat>(Which), Players[Who].Get(static_cast<ERYStat>(Which))));
	}
	for (int32 i = 0; i < Players.Num(); ++i)
	{
		if (!Named[i])
		{
			bool bDidAnything = false;
			for (int32 What = 0; What < NumStats; ++What)
			{
				bDidAnything |= Players[i].Get(static_cast<ERYStat>(What)) != 0;
			}
			Out[i] = FText::FromString(bDidAnything ? TEXT("Eli Boş Durmaz") : TEXT("Güneşlenmeye Gelmiş"));
		}
	}
	return Out;
}

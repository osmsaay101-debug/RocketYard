// G-172 without starting the game: the team's goals grow with its size and the prisoners' own things do not, the biggest size stays and is
// saved, the pay of the quota, the smuggler's stages, and a trader who is asked absurd prices.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Economy; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/COMP_Trader.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardScaling.h"
#include "Core/RYEconomy.h"
#include "Core/RYTrade.h"
#include "Core/TestIsland.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerState.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYEconomyTeamTest, "RocketYard.Economy.Team", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYEconomyHagglingTest, "RocketYard.Economy.Haggling", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace EconomyTest
{
	template <typename T>
	T* Spawn(const FRYTestIsland& Island, const FVector& At)
	{
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		return Island.World->SpawnActor<T>(T::StaticClass(), At, FRotator::ZeroRotator, Always);
	}

	/** A prisoner with a player of his own */
	APC_PrisonerController* Join(const FRYTestIsland& Island, int32 Id)
	{
		APC_PrisonerController* PC = Spawn<APC_PrisonerController>(Island, FVector::ZeroVector);
		PC->Possess(Spawn<ACH_Prisoner>(Island, FVector(0.f, Id * 400.f, 100.f)));
		PC->PlayerState->SetPlayerId(Id);
		return PC;
	}

	UCOMP_PrisonerStash* StashOf(const APC_PrisonerController* PC)
	{
		return CastChecked<ACH_Prisoner>(PC->GetPawn())->GetStashComponent();
	}

	FInventoryItemData Good(FName ItemId, int32 Quantity)
	{
		FInventoryItemData Item;
		Item.ItemId = ItemId;
		Item.Category = EItemCategory::Contraband;
		Item.Quantity = Quantity;
		return Item;
	}
}

bool FRYEconomyTeamTest::RunTest(const FString& Parameters)
{
	using namespace EconomyTest;
	const TCHAR* const Prefix = TEXT("RYEconomyTest");
	const FRYEconomyRow& Economy = FRYEconomyRow::Get();
	const TPair<int32, float> Sizes[] = { { 1, 1.f }, { 2, 1.65f }, { 4, 2.95f }, { 6, 4.25f }, { 8, 5.55f } }; // G-204: 1 + 0.65 x (prisoners - 1)
	for (const TPair<int32, float>& Size : Sizes)
	{
		TestEqual(FString::Printf(TEXT("the factor of %d"), Size.Key), Economy.GetTeamFactor(Size.Key), Size.Value, 0.001f);
	}
	for (const int32 Between : { 3, 5, 7 })
	{
		TestEqual(FString::Printf(TEXT("%d is half way"), Between), Economy.GetTeamFactor(Between), 0.5f * (Economy.GetTeamFactor(Between - 1) + Economy.GetTeamFactor(Between + 1)), 0.001f);
	}
	TestEqual(TEXT("nobody more than eight"), Economy.GetTeamFactor(12), Economy.GetTeamFactor(8));

	FRYTestIsland::Clean(Prefix);
	{
		FRYTestIsland Island(Prefix, false);
		if (!TestNotNull(TEXT("the game mode"), Island.GM) || !TestNotNull(TEXT("the island state"), Island.State))
		{
			return false;
		}
		TestTrue(TEXT("the phases are as long as the table says"), Island.GM->DayDuration == Economy.DaySeconds && Island.GM->NightDuration == Economy.NightSeconds && Island.State->DayDuration == Economy.DaySeconds);

		ARocketSiteBase* Site = Spawn<ARocketSiteBase>(Island, FVector(-7000.0, 0.0, 0.0));
		ABlackMarketShipBase* Ship = Spawn<ABlackMarketShipBase>(Island, FVector(7000.0, 0.0, 0.0));
		const auto Offered = [Ship]()
		{
			TMap<FName, int32> Prices;
			for (const FBlackMarketItemRow& Offer : Ship->GetOffers())
			{
				Prices.Add(Offer.ItemId, Offer.CoinPrice);
			}
			return Prices;
		};
		const auto CountParts = [&Offered]()
		{
			int32 Parts = 0;
			for (const TPair<FName, int32>& Offer : Offered())
			{
				Parts += ARocketSiteBase::GetPartNumber(Offer.Key) > 0 ? 1 : 0;
			}
			return Parts;
		};

		// The smuggler's stages: two on the first night, one more on each later one
		for (int32 Day = 1; Day <= 4; ++Day)
		{
			Island.State->CurrentDay = Day;
			Ship->SetDocked(true);
			TestEqual(FString::Printf(TEXT("rocket parts on night %d"), Day), CountParts(), FMath::Min(Day + 1, 4) * ARocketSiteBase::TasksPerStage);
			Ship->SetDocked(false);
		}
		Ship->SetDocked(true);
		Island.State->CurrentDay = 1;

		// The same island with more and more prisoners
		TMap<FName, int32> Alone;
		for (const TPair<int32, float>& Size : Sizes)
		{
			TestEqual(TEXT("only a bigger team counts"), Island.State->RaisePeakPlayers(Size.Key), Size.Key > 1);
			Island.GM->SetQuotaTeam(Size.Key);
			Island.GM->InitializeDailyQuotas();
			for (const TPair<FName, int32>& Base : TMap<FName, int32>{ { TEXT("Wood"), 12 }, { TEXT("Stone"), 6 }, { TEXT("Hay"), 10 }, { TEXT("Fish"), 4 } })
			{
				const FResourceQuotaEntry* Entry = Island.State->DailyQuotas.FindByPredicate([&Base](const FResourceQuotaEntry& E) { return E.ResourceId == Base.Key; });
				TestEqual(FString::Printf(TEXT("%s for %d"), *Base.Key.ToString(), Size.Key), Entry ? Entry->TargetAmount : 0, FMath::RoundToInt(Base.Value * URocketYardScalingLibrary::GetTeamQuotaMultiplier(Island.GM->GetQuotaDayScaling(), Size.Key)));
			}
			for (const TPair<FName, int32>& Offer : Offered())
			{
				if (ARocketSiteBase::GetPartNumber(Offer.Key) > 0)
				{
					const float Exact = ARocketSiteBase::GetPartCost(Offer.Key) * Size.Value;
					TestEqual(FString::Printf(TEXT("%s for %d"), *Offer.Key.ToString(), Size.Key), static_cast<float>(Offer.Value), Exact, 0.5f * Economy.PriceStep + 0.01f);
					TestEqual(TEXT("the HUD says the same"), ARocketSiteBase::GetPartPrice(Island.State, Offer.Key), Offer.Value);
				}
				else
				{
					const int32 First = Alone.FindOrAdd(Offer.Key, Offer.Value);
					TestEqual(FString::Printf(TEXT("%s costs %d the same"), *Offer.Key.ToString(), Size.Key), Offer.Value, First);
				}
			}
			const int32 Tools[] = { 150, 350, 650, 0 }; // G-203: three upgrades, then nothing
			for (int32 i = 0; i < 4; ++i)
			{
				TestEqual(TEXT("a better tool costs everybody the same"), UCOMP_PrisonerTools::GetUpgradePrice(i + 1), Tools[i]);
			}
		}
		TestTrue(TEXT("the chair is among the prisoners' own things"), Alone.Contains(ABlackMarketShipBase::RocketChairId));
		TestFalse(TEXT("a smaller team changes nothing"), Island.State->RaisePeakPlayers(3));
		TestEqual(TEXT("the biggest size stays"), Island.State->PeakPlayers, 8);
	}

	// Friends who come later: what is paid stays paid, the rest gets dearer; a bot is no friend
	FRYTestIsland::Clean(Prefix);
	{
		FRYTestIsland Island(Prefix, false);
		ARocketSiteBase* Site = Spawn<ARocketSiteBase>(Island, FVector(-7000.0, 0.0, 0.0));
		const FName First = ARocketSiteBase::GetPartAt(1), Second = ARocketSiteBase::GetPartAt(2);
		const APC_PrisonerController* Host = Join(Island, 1);
		Island.GM->ApplyPlayerCountScaling();
		TestEqual(TEXT("one prisoner"), Island.State->PeakPlayers, 1);
		const int32 CheapPart = ARocketSiteBase::GetPartPrice(Island.State, Second);
		const int32 SmallQuota = Island.State->DailyQuotaTarget;
		Island.State->OrderRocketPart(First);

		APC_PrisonerController* Friend = Join(Island, 2);
		Join(Island, 3)->PlayerState->SetIsABot(true);
		Island.GM->ApplyPlayerCountScaling();
		TestEqual(TEXT("two prisoners and a bot"), Island.State->PeakPlayers, 2);
		TestTrue(TEXT("what is paid stays paid"), Site->IsPartOwnedOrInstalled(First));
		TestTrue(TEXT("the next part is dearer"), ARocketSiteBase::GetPartPrice(Island.State, Second) > CheapPart);
		TestTrue(TEXT("today's quota is the one for two"), Island.State->DailyQuotaTarget > SmallQuota);

		// The pay: 40 for each of the goods as soon as it is full, once, and 60 at nightfall
		UCOMP_PrisonerStash* Pocket = StashOf(Host);
		const int32 Before = Pocket->PersonalBlackMarketCoins;
		const int32 BigQuota = Island.State->DailyQuotaTarget;
		TArray<FResourceQuotaEntry> Today = Island.State->DailyQuotas;
		Island.GM->AddResourceToQuota(Today[0].ResourceId, Today[0].TargetAmount - 1);
		TestEqual(TEXT("one short: nothing yet"), Pocket->PersonalBlackMarketCoins - Before, 0);
		APC_PrisonerController* Third = Join(Island, 4);
		Island.GM->ApplyPlayerCountScaling();
		TestEqual(TEXT("a third prisoner in the middle of the work"), Island.State->PeakPlayers, 3);
		// G-289: the quota follows him, what was brought stays; when he leaves it waits two minutes for him
		TestTrue(TEXT("today's quota is the one for three"), Island.State->DailyQuotaTarget > BigQuota);
		TestEqual(TEXT("what was brought stays"), Island.State->DailyQuotas[0].CurrentAmount, Today[0].TargetAmount - 1);
		const int32 ForThree = Island.State->DailyQuotaTarget;
		Third->PlayerState->Destroy();
		Island.GM->ApplyPlayerCountScaling();
		TestEqual(TEXT("he may be back in a moment"), Island.State->DailyQuotaTarget, ForThree);
		Island.World->TimeSeconds += 125.0;
		Island.GM->ApplyPlayerCountScaling();
		TestTrue(TEXT("he stays away"), Island.State->DailyQuotaTarget < ForThree && Island.State->DailyQuotaTarget >= BigQuota);
		Today = Island.State->DailyQuotas;
		Island.GM->AddResourceToQuota(Today[0].ResourceId, Today[0].TargetAmount - Today[0].CurrentAmount);
		TestEqual(TEXT("the first good is full"), Pocket->PersonalBlackMarketCoins - Before, 40);
		TestEqual(TEXT("everybody gets it"), StashOf(Friend)->PersonalBlackMarketCoins, Pocket->PersonalBlackMarketCoins);
		Island.GM->AddResourceToQuota(Today[0].ResourceId, 5);
		TestEqual(TEXT("only once"), Pocket->PersonalBlackMarketCoins - Before, 40);
		for (const FResourceQuotaEntry& Entry : Today)
		{
			Island.GM->AddResourceToQuota(Entry.ResourceId, Entry.TargetAmount);
		}
		TestEqual(TEXT("all four"), Pocket->PersonalBlackMarketCoins - Before, 160);
		Island.GM->AdvancePhase();
		Island.GM->AdvancePhase();
		TestTrue(TEXT("nightfall"), Island.State->CurrentPhase == EDayPhase::Night);
		TestEqual(TEXT("and the rest at nightfall"), Pocket->PersonalBlackMarketCoins - Before, 220);

		// Those who leave do not make it cheaper
		Friend->Destroy();
		Island.GM->ApplyPlayerCountScaling();
		TestEqual(TEXT("one has left"), Island.State->PeakPlayers, 3);
		TestTrue(TEXT("the island is saved"), Island.GM->SaveIslandNow());
	}
	{
		FRYTestIsland Again(Prefix, true);
		TestEqual(TEXT("after loading"), Again.State->PeakPlayers, 3);
		URY_SaveSubsystem* Saves = Again.Game->GetSubsystem<URY_SaveSubsystem>();
		if (URY_SaveGame* Old = Saves->LoadSave())
		{
			Old->PeakPlayers = 0; // a save from before G-172 knows only its prisoners
			Old->Players.SetNum(5);
			TestTrue(TEXT("an older save"), Saves->WriteSave(Old));
		}
	}
	{
		FRYTestIsland Older(Prefix, true);
		TestEqual(TEXT("an older save counts its prisoners"), Older.State->PeakPlayers, 5);
	}
	FRYTestIsland::Clean(Prefix);
	return true;
}

bool FRYEconomyHagglingTest::RunTest(const FString& Parameters)
{
	using namespace EconomyTest;
	const TCHAR* const Prefix = TEXT("RYEconomyTest");
	const FRYHaggleRow& Haggle = FRYTrade::GetHaggle();
	TestEqual(TEXT("absurd is below"), Haggle.AbsurdBelow, 0.35f);
	if (!TestEqual(TEXT("two cuts"), Haggle.AbsurdCuts.Num(), 2))
	{
		return false;
	}
	TestTrue(TEXT("the first is 12-15 %"), Haggle.AbsurdCuts[0] >= 0.12f && Haggle.AbsurdCuts[0] <= 0.15f);
	TestTrue(TEXT("the second 20-25 % more"), Haggle.AbsurdCuts[1] >= 0.2f && Haggle.AbsurdCuts[1] <= 0.25f);

	// G-201: every good is in its tier. G-202: a buyer who likes it pays 1.25 to 1.5 times the value, and nobody 1.7 times, asked for anything
	struct FTier { int32 Least, Most; TArray<FName> Goods; };
	const FTier Tiers[] = {
		{ 45, 95, { TEXT("Weed_Green"), TEXT("SilverOre"), TEXT("GoldenTooth"), TEXT("GoldNugget"), TEXT("ContrabandRum"), TEXT("GoldWatch"), TEXT("RarePearl") } },
		{ 110, 180, { TEXT("Weed_Purple"), TEXT("GoldNecklace"), TEXT("MineRuby"), TEXT("Weed_Gold") } },
		{ 240, 380, { TEXT("Diamond"), TEXT("VolcanoDiamond"), TEXT("Emerald") } } };
	int32 InTiers = 0;
	for (const FName Id : FRYTrade::GetSellableIds())
	{
		const FRYTradeGoodsRow* Row = FRYTrade::FindGoods(Id);
		const FTier* Tier = nullptr;
		for (const FTier& Each : Tiers)
		{
			Tier = Each.Goods.Contains(Id) ? &Each : Tier;
		}
		if (Tier)
		{
			++InTiers;
			TestTrue(FString::Printf(TEXT("%s is in its tier"), *Id.ToString()), Row->Value >= Tier->Least && Row->Value <= Tier->Most);
		}
		else
		{
			TestEqual(TEXT("only the fake diamond has no tier"), Id, FName(TEXT("FoolsDiamond")));
		}
		TArray<FName> Buyers;
		Row->BuyerPrices.GetKeys(Buyers);
		for (const FName Buyer : Buyers)
		{
			const float Times = static_cast<float>(Row->BuyerPrices[Buyer]) / Row->Value;
			TestTrue(FString::Printf(TEXT("%s pays %.2f times the value for %s"), *Buyer.ToString(), Times, *Id.ToString()), Times >= 1.25f && Times <= 1.5f);
		}
		Buyers.Add(FRYTrade::BlackMarket);
		for (const FName Buyer : Buyers)
		{
			const int32 Price = FRYTrade::GetPrice(Buyer, Good(Id, 1));
			for (int32 Asked = FMath::FloorToInt(1.7f * Row->Value) + 1; Asked < 3 * Row->Value; ++Asked)
			{
				if (FRYTrade::GetChance(Asked, Price, 1.f, FRYTrade::GetMostOver(Buyer, Id)) > 0.f)
				{
					AddError(FString::Printf(TEXT("%s might pay %d for %s"), *Buyer.ToString(), Asked, *Id.ToString()));
					break;
				}
			}
		}
	}
	TestEqual(TEXT("all goods of the tiers are sold"), InTiers, 14);

	FRYTestIsland::Clean(Prefix);
	{
		FRYTestIsland Island(Prefix, false);
		const FName Diamond(TEXT("Diamond")), Emerald(TEXT("Emerald"));
		APC_PrisonerController* Seller = Join(Island, 1);
		APC_PrisonerController* Friend = Join(Island, 2);
		AActor* Stall = Spawn<AActor>(Island, FVector::ZeroVector);
		UCOMP_Trader* Trader = NewObject<UCOMP_Trader>(Stall);
		Trader->RegisterComponent();
		Trader->BuyerId = FRYTrade::BlackMarket;
		Trader->SetOpen(true);
		const auto Fill = [&]()
		{
			for (const APC_PrisonerController* PC : { Seller, Friend })
			{
				StashOf(PC)->SecretStash = { Good(Diamond, 5), Good(Emerald, 5) };
			}
		};
		const auto Ask = [&](APC_PrisonerController* Who, FName ItemId, int32 Asked)
		{
			Fill();
			int32 Paid = 0;
			return Trader->Offer(Who, ItemId, 1, Asked, false, Paid);
		};
		const FInventoryItemData D = Good(Diamond, 1), E = Good(Emerald, 1);
		const int32 Price = Trader->GetPrice(D), Other = Trader->GetPrice(E);
		TestEqual(TEXT("a diamond"), Price, 320);
		TestTrue(TEXT("the slider ends below 1.7 times"), Trader->GetMostAsked(D) > Price && Trader->GetMostAsked(D) <= 1.7f * Price);

		// Asked a little too much: he says yes or no, and a no costs patience only
		const int32 ALittle = FMath::RoundToInt(Price * 1.25f);
		const float Chance = Trader->GetChance(Seller->PlayerState, D, ALittle);
		TestTrue(TEXT("a reasonable offer"), Chance >= Haggle.AbsurdBelow && Chance < 1.f);
		ERYSaleAnswer Answer = ERYSaleAnswer::Sold;
		for (int32 i = 0; i < 200 && Answer == ERYSaleAnswer::Sold; ++i)
		{
			Answer = Ask(Seller, Diamond, ALittle);
		}
		TestTrue(TEXT("a no to it"), Answer == ERYSaleAnswer::TooDear);
		TestEqual(TEXT("costs patience as before"), 1.f - Trader->GetPatience(Seller->PlayerState), FRYTrade::GetRefusalCost(ALittle, Price), 0.001f);
		TestEqual(TEXT("and not the price"), Trader->GetPrice(D), Price);

		// Twice the price: there is no chance, he is offended and pays less for diamonds, whoever sells them
		Trader->SetOpen(false);
		Trader->SetOpen(true);
		Answer = Ask(Seller, Diamond, Price * 2);
		TestTrue(TEXT("an absurd offer"), Answer == ERYSaleAnswer::Offended);
		TestEqual(TEXT("costs more patience"), 1.f - Trader->GetPatience(Seller->PlayerState), FRYTrade::GetRefusalCost(Price * 2, Price) + Haggle.AbsurdPatience, 0.001f);
		const int32 Cut = Trader->GetPrice(D);
		TestEqual(TEXT("and a part of the price"), Cut, FMath::RoundToInt(Price * (1.f - Haggle.AbsurdCuts[0])));
		TestEqual(TEXT("other goods keep theirs"), Trader->GetPrice(E), Other);
		TestEqual(TEXT("his friend's patience is whole"), Trader->GetPatience(Friend->PlayerState), 1.f);

		// The second one, from the friend: still less, or no diamonds any more; after a third never again tonight
		Answer = Ask(Friend, Diamond, Cut * 2);
		TestTrue(TEXT("the second one"), Answer == ERYSaleAnswer::Offended || Answer == ERYSaleAnswer::NotThis);
		TestEqual(TEXT("he had enough of it"), Trader->RefusesGood(Diamond), Answer == ERYSaleAnswer::NotThis);
		TestEqual(TEXT("two strikes"), Trader->GetPrice(D), FMath::RoundToInt(Price * (1.f - Haggle.AbsurdCuts[0]) * (1.f - Haggle.AbsurdCuts[1])));
		if (Answer == ERYSaleAnswer::Offended)
		{
			Answer = Ask(Friend, Diamond, Cut * 2);
			TestTrue(TEXT("after the last cut he buys no more of it"), Trader->RefusesGood(Diamond) && Answer != ERYSaleAnswer::Sold);
		}
		const float Left = Trader->GetPatience(Seller->PlayerState);
		TestTrue(TEXT("not even for one dollar"), Ask(Seller, Diamond, 1) == ERYSaleAnswer::NotThis);
		TestEqual(TEXT("which costs nothing more"), Trader->GetPatience(Seller->PlayerState), Left);
		TestEqual(TEXT("the window shows no chance"), Trader->GetChance(Seller->PlayerState, D, 1), 0.f);
		TestTrue(TEXT("the other goods he still buys"), Ask(Seller, Emerald, Other) == ERYSaleAnswer::Sold);

		Trader->SetOpen(false);
		Trader->SetOpen(true);
		TestEqual(TEXT("a new night"), Trader->GetPrice(D), Price);
		TestFalse(TEXT("he buys them again"), Trader->RefusesGood(Diamond));
	}
	FRYTestIsland::Clean(Prefix);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS

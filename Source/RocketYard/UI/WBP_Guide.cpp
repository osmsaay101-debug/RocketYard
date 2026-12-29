#include "UI/WBP_Guide.h"

#include "AI_And_Events/BlackMarketShipBase.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PS_Prisoner.h"
#include "Core/RYKeys.h"
#include "EngineUtils.h"
#include "Escape/RocketChair.h"
#include "Misc/ConfigCacheIni.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Tactile/RYTactileComponent.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RYKit.h"
#include "UI/RYScrapStyle.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/WBP_TradeWindow.h"
#include "WorkStations/CaveOddity.h"

namespace
{
	const TCHAR* const GuideSection = TEXT("/Script/RocketYard.Guide");

	/** The first one that is not done and fits the moment is on the card */
	enum EGuideStep : int32 { Letter, Lock, Walk, Evening, Hide, Night, Market, Quota, Work, Rocket, Chair, NumGuideSteps };
	const struct { const TCHAR* Id; const TCHAR* Title; } GuideSteps[NumGuideSteps] = {
		{ TEXT("Letter"), TEXT("MEKTUP") }, { TEXT("Lock"), TEXT("KİLİT") },
		{ TEXT("Walk"), TEXT("YÜRÜ") }, { TEXT("Evening"), TEXT("AKŞAM") }, { TEXT("Hide"), TEXT("KAÇAK EŞYA") }, { TEXT("Night"), TEXT("GECE") },
		{ TEXT("Market"), TEXT("KARA BORSA") }, { TEXT("Quota"), TEXT("KOTA") }, { TEXT("Work"), TEXT("İŞ") }, { TEXT("Rocket"), TEXT("ROKET") },
		{ TEXT("Chair"), TEXT("SANDALYE") } };

	constexpr uint32 AllDone = (1u << NumGuideSteps) - 1u;
	constexpr double WalkEnough = 700.0;
	constexpr float PraiseSeconds = 1.6f;
	constexpr float LookSeconds = 0.25f;
	constexpr float CardWidth = 330.f;

	bool HoldsGoods(const ACH_Prisoner* Me)
	{
		const ACaveOddity* Held = ACaveOddity::CarriedBy(Me);
		return Held && Held->IsGoodsPiece();
	}
}

TSharedRef<SWidget> UWBP_Guide::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_Guide::BuildLayout()
{
	SetVisibility(ESlateVisibility::Collapsed);
	Card = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("Guide_Card"));
	Card->SetBrush(RYKit::Plate());
	Card->SetPadding(FMargin(22.f, 15.f, 24.f, 19.f)); // the plate's own shadow is below
	WidgetTree->RootWidget = Card;
	UVerticalBox* Rows = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("Guide_Rows"));
	Card->SetContent(Rows);

	Title = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Guide_Title"), FString(), 16, RYStyle::Warn);
	Rows->AddChildToVerticalBox(Title);
	Words = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Guide_Words"), FString(), 15, RYStyle::TextMain);
	Words->SetAutoWrapText(false);
	Words->SetWrapTextAt(CardWidth);
	if (UVerticalBoxSlot* S = Rows->AddChildToVerticalBox(Words))
	{
		S->SetPadding(FMargin(0.f, 4.f, 0.f, 0.f));
	}

	UHorizontalBox* Away = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Guide_Away"));
	if (UHorizontalBoxSlot* S = Away->AddChildToHorizontalBox(RYKit::Key(WidgetTree, TEXT("Guide_Key"), TEXT("CAPS"), 10)))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 7.f, 0.f));
	}
	UTextBlock* AwayWords = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Guide_AwayWords"), TEXT("Öğreticiyi kapat"), 12, RYStyle::TextDim);
	AwayWords->SetAutoWrapText(false);
	if (UHorizontalBoxSlot* S = Away->AddChildToHorizontalBox(AwayWords))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	if (UVerticalBoxSlot* S = Rows->AddChildToVerticalBox(Away))
	{
		S->SetPadding(FMargin(0.f, 9.f, 0.f, 0.f));
	}
}

void UWBP_Guide::Load()
{
	bLoaded = true;
	FString Line;
	if (GConfig)
	{
		GConfig->GetBool(GuideSection, TEXT("Closed"), bClosed, GGameUserSettingsIni);
		GConfig->GetString(GuideSection, TEXT("Done"), Line, GGameUserSettingsIni);
	}
	TArray<FString> Ids;
	Line.ParseIntoArray(Ids, TEXT(","));
	for (int32 i = 0; i < NumGuideSteps; ++i)
	{
		Done |= Ids.Contains(GuideSteps[i].Id) ? 1u << i : 0u;
	}
}

void UWBP_Guide::Save() const
{
	if (GConfig)
	{
		GConfig->SetBool(GuideSection, TEXT("Closed"), bClosed, GGameUserSettingsIni);
		GConfig->SetString(GuideSection, TEXT("Done"), *GetDoneSteps(), GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
}

FString UWBP_Guide::GetDoneSteps() const
{
	TArray<FString> Ids;
	for (int32 i = 0; i < NumGuideSteps; ++i)
	{
		if (Done & (1u << i))
		{
			Ids.Add(GuideSteps[i].Id);
		}
	}
	return FString::Join(Ids, TEXT(","));
}

FString UWBP_Guide::GetShownStep() const
{
	return GetVisibility() != ESlateVisibility::Collapsed && Shown != INDEX_NONE ? GuideSteps[Shown].Id : FString();
}

void UWBP_Guide::StartOver()
{
	bLoaded = true;
	bClosed = false;
	Done = 0;
	Shown = INDEX_NONE;
	Praise = UntilLook = 0.f;
	Walked = 0.0;
}

void UWBP_Guide::Toggle()
{
	if (Done == AllDone && Praise <= 0.f)
	{
		return; // he knows it all
	}
	bClosed = !bClosed;
	UntilLook = 0.f;
	Save();
}

FString UWBP_Guide::WordsOf(int32 Step) const
{
	const AGS_IslandState* Island = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	switch (Step)
	{
	case Letter: return TEXT("Yatağının üstünde bir mektup var. Ona bakıp [E] ile oku.");
	case Lock: return TEXT("Artık kilit açmayı biliyorsun. Hücre kapısındaki kilide bak, [E] ile aç.");
	case Walk: return TEXT("[W] [A] [S] [D] ile yürü, [SHIFT] ile koş.");
	case Evening: return TEXT("Gündüz bitti. Kapı kapanmadan köprüden koğuş adasına geç.");
	case Hide: return TEXT("Çantanda kaçak eşya var, [TAB] ile bak. Akşam köprüdeki X-Ray'den geçir, gece tekneye sat.");
	case Night: return Island && Island->IsQuotaComplete() ? TEXT("Kota tuttu, koğuşun kapısı açık. İskeleye yanaşan tekneye git.")
		: TEXT("Koğuş kilitli. Koridorun sonundaki posterin arkasından çık, gardiyanlara görünmeden iskeleye git.");
	case Market: return TEXT("Kara Borsa gemisi bu gece iskelede. Roket parçası, sandalye ve alet satar.");
	case Quota: return TEXT("Topladığını kota kutusuna götür, kutuya bakıp [E] ile teslim et.");
	case Work: return TEXT("Günün kotası sağ altta yazıyor. Odun kes, taş kır, mısır topla ya da balık tut. Aletini iş yerindeki stanttan al.");
	case Rocket: return TEXT("Roket parçaları helikopterle yanardağın içine iner. Oradan al, rokete götürüp tak.");
	case Chair: return TEXT("Roketle ancak sandalyede oturan kaçar. Sandalyeyi rokete taşı, [E] ile bağla, [F] ile otur.");
	default: return FString();
	}
}

bool UWBP_Guide::Fits(int32 Step, const ACH_Prisoner* Me) const
{
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	if (!Island)
	{
		return Step == Walk;
	}
	const bool bDay = Island->CurrentPhase == EDayPhase::Day, bNight = Island->CurrentPhase == EDayPhase::Night;
	const APS_Prisoner* Mine = Me->GetPlayerState<APS_Prisoner>();
	const bool bInCell = Me->GetStashComponent() && Me->GetStashComponent()->bIsInSolitaryCell;
	switch (Step)
	{
	case Letter: return bInCell && Mine && !Mine->bKnowsLocks;
	case Lock: return bInCell && Mine && Mine->bKnowsLocks;
	case Walk: return true;
	case Evening: return Island->CurrentPhase == EDayPhase::EveningBridgeCheck;
	case Hide: return Me->GetStashComponent() && Me->GetStashComponent()->HasContraband();
	case Night: return bNight && AGM_PrisonIsland::IsOnDormIsland(Me->GetActorLocation()) && (Island->ActiveNightBoatIds.Num() > 0 || Island->bBlackMarketShipDocked);
	case Market: return bNight && Island->bBlackMarketShipDocked;
	case Quota: return bDay && !Island->IsQuotaComplete() && (HoldsGoods(Me) || (Mine && (Mine->Stats.Wood + Mine->Stats.Stone + Mine->Stats.Corn + Mine->Stats.Fish) > 0));
	case Work: return bDay && !Island->IsQuotaComplete();
	case Rocket: return Island->RocketPartsOwned.Num() > 0;
	case Chair: return !!TActorIterator<ARocketChair>(GetWorld());
	default: return false;
	}
}

bool UWBP_Guide::IsDone(int32 Step, const ACH_Prisoner* Me, const APC_PrisonerController_K2* PC)
{
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	const APS_Prisoner* Mine = Me->GetPlayerState<APS_Prisoner>();
	if (Step == Walk)
	{
		return Walked >= WalkEnough;
	}
	if (!Island || !Mine)
	{
		return false;
	}
	const FRYMatchStats& Did = Mine->Stats;
	const bool bAtDorm = AGM_PrisonIsland::IsOnDormIsland(Me->GetActorLocation());
	switch (Step)
	{
	case Letter: return Mine->bKnowsLocks;
	case Lock: return Mine->bKnowsLocks && Me->GetStashComponent() && !Me->GetStashComponent()->bIsInSolitaryCell;
	case Evening: return bAtDorm && Island->CurrentPhase == EDayPhase::EveningBridgeCheck;
	case Hide: return Did.Goods + Did.Gems > 0 || (bAtDorm && Island->CurrentPhase == EDayPhase::Night && Fits(Hide, Me));
	case Night: return Island->CurrentPhase == EDayPhase::Night && AGM_PrisonIsland::IsOnDormPier(Me->GetActorLocation());
	case Market:
	{
		const UWBP_TradeWindow* Window = Cast<UWBP_TradeWindow>(PC->GetTopWindow());
		return Window && Window->Ship.IsValid() && Window->Ship->IsA<ABlackMarketShipBase>();
	}
	case Work: return HoldsGoods(Me) || Did.Wood + Did.Stone + Did.Corn + Did.Fish > 0;
	case Quota: return Did.Delivered > 0;
	case Rocket: return Did.RocketParts > 0;
	case Chair: return ARocketChair::SatOn(Me) != nullptr;
	default: return false;
	}
}

void UWBP_Guide::Refresh(float DeltaSeconds)
{
	if (!bLoaded)
	{
		Load();
	}
	const APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetOwningPlayer());
	const ACH_Prisoner* Me = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	Praise = FMath::Max(0.f, Praise - DeltaSeconds);
	UntilLook -= DeltaSeconds;
	if (!Me || (Done == AllDone && Praise <= 0.f))
	{
		SetVisibility(ESlateVisibility::Collapsed);
		return;
	}
	if (UntilLook <= 0.f)
	{
		UntilLook = LookSeconds;
		const FVector Place = Me->GetActorLocation();
		const double Step = FVector::Dist2D(Place, LastPlace);
		LastPlace = Place;
		if (!Me->GetAttachParentActor() && Step < 400.0) // more is no walk: somebody has put him elsewhere
		{
			Walked += Step;
		}
		// Also what is not on the card and also with the card away: he needs no lesson about what he has done
		uint32 Now = Done;
		for (int32 i = 0; i < NumGuideSteps; ++i)
		{
			Now |= !(Now & (1u << i)) && IsDone(i, Me, PC) ? 1u << i : 0u;
		}
		if (Now != Done)
		{
			Praise = Shown != INDEX_NONE && (Now & ~Done & (1u << Shown)) ? PraiseSeconds : Praise;
			Done = Now;
			Save();
		}
		if (Praise <= 0.f)
		{
			const int32 Before = Shown;
			Shown = INDEX_NONE;
			for (int32 i = 0; i < NumGuideSteps && Shown == INDEX_NONE; ++i)
			{
				Shown = !(Done & (1u << i)) && Fits(i, Me) ? i : INDEX_NONE;
			}
			Seen = Shown != Before ? 0.f : Seen;
		}
	}

	const URYTactileComponent* Hands = Me->GetTactileComponent();
	const bool bShow = !bClosed && Shown != INDEX_NONE && !PC->IsWindowOpen() && !(Hands && Hands->GetActiveStation());
	const ESlateVisibility Want = bShow ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed;
	if (GetVisibility() != Want)
	{
		SetVisibility(Want);
	}
	if (!bShow || !Title || !Words)
	{
		return;
	}
	Texts.Set(Title, GuideSteps[Shown].Title);
	Texts.Set(Words, RYKeys::InText(WordsOf(Shown)));
	Title->SetColorAndOpacity(FSlateColor(Praise > 0.f ? RYStyle::Good : RYStyle::Warn));
	Words->SetColorAndOpacity(FSlateColor(Praise > 0.f ? RYStyle::Good : RYStyle::TextMain));
	// Comes in from the side, goes when it is done
	Seen += DeltaSeconds;
	const float In = FMath::InterpEaseOut(0.f, 1.f, FMath::Clamp(Seen / 0.35f, 0.f, 1.f), 2.f);
	const float Out = Praise > 0.f ? FMath::Clamp(Praise / 0.35f, 0.f, 1.f) : 1.f;
	Card->SetRenderOpacity(In * Out);
	Card->SetRenderTranslation(FVector2D(40.f * (1.f - In), 0.f));
}

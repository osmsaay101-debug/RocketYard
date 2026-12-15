#include "UI/WBP_NightBoatTradeBase.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/DataTable.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

namespace
{
	constexpr float MaxMarkup = 25.f; // The captain never pays more than this

	FString GetGoodsLabel(FName ItemId)
	{
		static const TMap<FName, FString> Labels = {
			{ FName(TEXT("Diamond")),         TEXT("Elmas/yakut") },
			{ FName(TEXT("GoldPouch")),       TEXT("Altin") },
			{ FName(TEXT("ContrabandRum")),   TEXT("Kacak rom") },
			{ FName(TEXT("ContrabandHerb")),  TEXT("Kacak ot") },
			{ FName(TEXT("RarePearl")),       TEXT("Nadir inci") },
		};
		const FString* Label = Labels.Find(ItemId);
		return Label ? *Label : ItemId.ToString();
	}
}

TSharedRef<SWidget> UWBP_NightBoatTradeBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_NightBoatTradeBase::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(620.f, 540.f));
	if (!Box)
	{
		return;
	}

	Txt_BoatName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_BoatName"), TEXT("Gece Teknesi"), 22, FLinearColor(1.f, 0.84f, 0.25f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_BoatName, 4.f);

	Bar_Patience = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Patience"), FLinearColor(0.25f, 0.90f, 0.35f, 1.f), 1.f);
	FRocketYardUIBuilder::AddToVBox(Box, Bar_Patience, 4.f);

	Txt_PriceComparison = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PriceComparison"), TEXT("Fiyatlar yukleniyor..."), 13);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_PriceComparison, 4.f);

	Txt_MarkupInfo = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_MarkupInfo"), TEXT("Pazarlik Zammi: +%0"), 15, FLinearColor(0.8f, 0.9f, 1.f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_MarkupInfo, 4.f);

	UHorizontalBox* MarkupRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Row_Markup"));
	Btn_Markup0 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Markup0"), TEXT("+%0"), FLinearColor(0.25f, 0.45f, 0.65f, 1.f));
	Btn_Markup15 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Markup15"), TEXT("+%15"), FLinearColor(0.65f, 0.50f, 0.15f, 1.f));
	Btn_Markup30 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Markup30"), TEXT("+%25 (Riskli)"), FLinearColor(0.75f, 0.25f, 0.20f, 1.f));
	for (UButton* B : { Btn_Markup0.Get(), Btn_Markup15.Get(), Btn_Markup30.Get() })
	{
		if (UHorizontalBoxSlot* HSlot = MarkupRow->AddChildToHorizontalBox(B))
		{
			HSlot->SetPadding(FMargin(4.f, 0.f));
			HSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		}
	}
	FRocketYardUIBuilder::AddToVBox(Box, MarkupRow, 4.f);

	UHorizontalBox* SellRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Row_Sell"));
	Btn_SellToPersonal = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SellToPersonal"), TEXT("Cebe Sat"), FLinearColor(0.70f, 0.45f, 0.15f, 1.f));
	Btn_SellToVault = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SellToVault"), TEXT("Ortak Kasaya Sat"), FLinearColor(0.16f, 0.58f, 0.30f, 1.f));
	for (UButton* B : { Btn_SellToPersonal.Get(), Btn_SellToVault.Get() })
	{
		if (UHorizontalBoxSlot* HSlot = SellRow->AddChildToHorizontalBox(B))
		{
			HSlot->SetPadding(FMargin(4.f, 0.f));
			HSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		}
	}
	FRocketYardUIBuilder::AddToVBox(Box, SellRow, 4.f);

	Txt_PersonalCash = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PersonalCash"), TEXT("Cep: $0"), 15, FLinearColor(1.f, 0.9f, 0.4f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_PersonalCash, 2.f);

	Txt_SharedVault = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SharedVault"), TEXT("Ortak Kasa: $0"), 15, FLinearColor(0.4f, 1.f, 0.6f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_SharedVault, 4.f);

	Btn_DepositHalfToVault = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_DepositHalfToVault"), TEXT("Ceptekinin Yarisini Kasaya At"), FLinearColor(0.18f, 0.45f, 0.78f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_DepositHalfToVault, 3.f);

	Btn_DepositAllToVault = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_DepositAllToVault"), TEXT("Ceptekinin Hepsini Kasaya At"), FLinearColor(0.16f, 0.58f, 0.30f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_DepositAllToVault, 3.f);

	Btn_Close = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Close"), TEXT("Kapat"), FLinearColor(0.55f, 0.22f, 0.22f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Close, 4.f);
}

void UWBP_NightBoatTradeBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (Btn_Markup0) Btn_Markup0->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup0Clicked);
	if (Btn_Markup15) Btn_Markup15->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup15Clicked);
	if (Btn_Markup30) Btn_Markup30->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup30Clicked);
	if (Btn_SellToPersonal) Btn_SellToPersonal->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleSellToPersonalClicked);
	if (Btn_SellToVault) Btn_SellToVault->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleSellToVaultClicked);
	if (Btn_DepositHalfToVault) Btn_DepositHalfToVault->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositHalfClicked);
	if (Btn_DepositAllToVault) Btn_DepositAllToVault->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositAllClicked);
	if (Btn_Close) Btn_Close->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleCloseClicked);

	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	// The sale happens on the server; show its effect as soon as it replicates
	RefreshTradeDisplay();

	const APirateBoatBase* Boat = Cast<APirateBoatBase>(ActiveBoatActor.Get());
	if (Boat && !Boat->bIsPresent)
	{
		CloseTradeUI();
	}
}

FReply UWBP_NightBoatTradeBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		CloseTradeUI();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_NightBoatTradeBase::NativeDestruct()
{
	if (Btn_Markup0) Btn_Markup0->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup0Clicked);
	if (Btn_Markup15) Btn_Markup15->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup15Clicked);
	if (Btn_Markup30) Btn_Markup30->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup30Clicked);
	if (Btn_SellToPersonal) Btn_SellToPersonal->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleSellToPersonalClicked);
	if (Btn_SellToVault) Btn_SellToVault->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleSellToVaultClicked);
	if (Btn_DepositHalfToVault) Btn_DepositHalfToVault->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositHalfClicked);
	if (Btn_DepositAllToVault) Btn_DepositAllToVault->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositAllClicked);
	if (Btn_Close) Btn_Close->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleCloseClicked);

	Super::NativeDestruct();
}

void UWBP_NightBoatTradeBase::InitWithBoat(AActor* PirateBoatActor, int32 InBaseOffer)
{
	ActiveBoatActor = PirateBoatActor;
	BaseOfferAmount = InBaseOffer;
	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::SellStash(bool bSendToSharedVault)
{
	if (APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>())
	{
		if (APirateBoatBase* Boat = Cast<APirateBoatBase>(ActiveBoatActor.Get()))
		{
			PC->Server_SellToNightBoat(Boat, bSendToSharedVault, SelectedMarkupPercent);
		}
	}
	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::DepositToSharedVault(int32 Amount)
{
	if (Amount <= 0)
	{
		return;
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				Stash->Server_DepositToSharedVault(Amount);
			}
		}
	}

	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::RefreshTradeDisplay()
{
	UWorld* World = GetWorld();
	AGS_IslandState* IslandState = World ? World->GetGameState<AGS_IslandState>() : nullptr;

	if (const APirateBoatBase* OpenBoat = Cast<APirateBoatBase>(ActiveBoatActor.Get()))
	{
		const APlayerController* Seller = GetOwningPlayer();
		BaseOfferAmount = OpenBoat->CalculateTotalStashOffer(Seller ? Cast<ACH_Prisoner>(Seller->GetPawn()) : nullptr);
	}

	if (Txt_BoatName)
	{
		if (IslandState && !IslandState->ActiveNightBoatId.IsNone())
		{
			Txt_BoatName->SetText(FText::FromString(FString::Printf(TEXT("Aktif Tekne: %s (Teklif: $%d)"), *IslandState->ActiveNightBoatName.ToString(), BaseOfferAmount)));
		}
		else
		{
			Txt_BoatName->SetText(FText::FromString(FString::Printf(TEXT("Gece Teknesi (Temel Teklif: $%d)"), BaseOfferAmount)));
		}
	}

	if (Bar_Patience)
	{
		float PatiencePct = 1.f;
		if (APirateBoatBase* Boat = Cast<APirateBoatBase>(ActiveBoatActor.Get()))
		{
			PatiencePct = Boat->MaxPatience > 0.f ? (Boat->CurrentPatience / Boat->MaxPatience) : 0.f;
		}
		Bar_Patience->SetPercent(FMath::Clamp(PatiencePct, 0.f, 1.f));
	}

	if (Txt_MarkupInfo)
	{
		Txt_MarkupInfo->SetText(FText::FromString(FString::Printf(TEXT("Pazarlik Zammi: +%%%d"), FMath::RoundToInt(SelectedMarkupPercent))));
	}

	if (Txt_SharedVault)
	{
		const int32 VaultCoins = IslandState ? IslandState->SharedVaultCoins : 0;
		Txt_SharedVault->SetText(FText::FromString(FString::Printf(TEXT("Ortak Kasa: $%d"), VaultCoins)));
	}

	if (Txt_PersonalCash)
	{
		int32 PersonalCoins = 0;
		if (APlayerController* PC = GetOwningPlayer())
		{
			if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
			{
				if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
				{
					PersonalCoins = Stash->PersonalBlackMarketCoins;
				}
			}
		}
		Txt_PersonalCash->SetText(FText::FromString(FString::Printf(TEXT("Cep: $%d"), PersonalCoins)));
	}

	if (Txt_PriceComparison)
	{
		if (NightBoatsDataTable)
		{
			TArray<FNightBoatRow*> Rows;
			NightBoatsDataTable->GetAllRows<FNightBoatRow>(TEXT("UWBP_NightBoatTradeBase"), Rows);
			TArray<FString> BoatLines;
			for (const FNightBoatRow* Row : Rows)
			{
				if (!Row)
				{
					continue;
				}
				TArray<FString> PricePairs;
				for (const TPair<FName, int32>& Pair : Row->ItemBuyPrices)
				{
					PricePairs.Add(FString::Printf(TEXT("%s: $%d"), *GetGoodsLabel(Pair.Key), Pair.Value));
				}
				const FString BoatLabel = Row->BoatDisplayName.IsEmpty() ? Row->BoatId.ToString() : Row->BoatDisplayName.ToString();
				BoatLines.Add(FString::Printf(TEXT("%s -> %s"), *BoatLabel, *FString::Join(PricePairs, TEXT(", "))));
			}
			Txt_PriceComparison->SetText(FText::FromString(BoatLines.Num() > 0 ? FString::Join(BoatLines, TEXT("\n")) : TEXT("Fiyat tablosu bos.")));
		}
		else
		{
			Txt_PriceComparison->SetText(FText::FromString(TEXT("DT_NightBoats bagli degil.")));
		}
	}
}

void UWBP_NightBoatTradeBase::CloseTradeUI()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}

	RemoveFromParent();
}

void UWBP_NightBoatTradeBase::SetMarkup(float NewMarkup)
{
	SelectedMarkupPercent = NewMarkup;
	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::HandleMarkup0Clicked() { SetMarkup(0.f); }
void UWBP_NightBoatTradeBase::HandleMarkup15Clicked() { SetMarkup(15.f); }
void UWBP_NightBoatTradeBase::HandleMarkup30Clicked() { SetMarkup(MaxMarkup); }
void UWBP_NightBoatTradeBase::HandleSellToPersonalClicked() { SellStash(false); }
void UWBP_NightBoatTradeBase::HandleSellToVaultClicked() { SellStash(true); }

void UWBP_NightBoatTradeBase::HandleDepositHalfClicked()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				DepositToSharedVault(Stash->PersonalBlackMarketCoins / 2);
			}
		}
	}
}

void UWBP_NightBoatTradeBase::HandleDepositAllClicked()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				DepositToSharedVault(Stash->PersonalBlackMarketCoins);
			}
		}
	}
}

void UWBP_NightBoatTradeBase::HandleCloseClicked()
{
	CloseTradeUI();
}

void UWBP_NightBoatTradeBase::CloseWindow(ERYWindowCloseReason Reason)
{
	CloseTradeUI();
}

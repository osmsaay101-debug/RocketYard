#include "UI/WBP_CaveWeakSpotMiniGame.h"
#include "Cave/CaveWorkNode.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

TSharedRef<SWidget> UWBP_CaveWeakSpotMiniGame::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_CaveWeakSpotMiniGame::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(560.f, 430.f));
	if (!Box)
	{
		return;
	}

	Txt_Title = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Title"), TEXT("CATLAK VURUSU - ZAYIF NOKTAYI KIR!"), 20, FLinearColor(1.f, 0.84f, 0.25f, 1.f));
	Txt_Title->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Title, 4.f);

	Txt_Status = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Status"), TEXT("Catlak: 0 / 4 | Hata: 0 / 3"), 15);
	Txt_Status->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Status, 4.f);

	Bar_Timer = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Timer"), FLinearColor(0.95f, 0.65f, 0.15f, 1.f), 1.f);
	FRocketYardUIBuilder::AddToVBox(Box, Bar_Timer, 6.f);

	Canvas_RockArea = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Canvas_RockArea"));
	FRocketYardUIBuilder::AddToVBox(Box, Canvas_RockArea, 6.f);

	Btn_RockMiss = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_RockMiss"), TEXT("KAYA YUZEYI (TIKLAMA!)"), FLinearColor(0.24f, 0.25f, 0.28f, 1.f));
	if (UCanvasPanelSlot* RockSlot = Canvas_RockArea->AddChildToCanvas(Btn_RockMiss))
	{
		RockSlot->SetPosition(FVector2D(0.f, 0.f));
		RockSlot->SetSize(FVector2D(520.f, 250.f));
	}

	Btn_WeakSpot = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_WeakSpot"), TEXT("CATLAK!"), FLinearColor(0.95f, 0.55f, 0.10f, 1.f));
	if (UCanvasPanelSlot* SpotSlot = Canvas_RockArea->AddChildToCanvas(Btn_WeakSpot))
	{
		SpotSlot->SetPosition(FVector2D(200.f, 100.f));
		SpotSlot->SetSize(FVector2D(110.f, 52.f));
	}
}

void UWBP_CaveWeakSpotMiniGame::NativeConstruct()
{
	Super::NativeConstruct();

	SetIsFocusable(true);
	if (Btn_WeakSpot)
	{
		Btn_WeakSpot->OnClicked.AddDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleWeakSpotClicked);
	}
	if (Btn_RockMiss)
	{
		Btn_RockMiss->OnClicked.AddDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleRockMissClicked);
	}

	if (!bActive)
	{
		InitForCaveNode(ActiveCaveNode.Get());
	}
}

void UWBP_CaveWeakSpotMiniGame::NativeDestruct()
{
	if (Btn_WeakSpot)
	{
		Btn_WeakSpot->OnClicked.RemoveDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleWeakSpotClicked);
	}
	if (Btn_RockMiss)
	{
		Btn_RockMiss->OnClicked.RemoveDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleRockMissClicked);
	}

	Super::NativeDestruct();
}

void UWBP_CaveWeakSpotMiniGame::InitForCaveNode(ACaveWorkNode* InNode)
{
	ActiveCaveNode = InNode;
	Hits = 0;
	Misses = 0;
	bActive = true;
	SpawnNextWeakSpot();
	UpdateStatusText();
}

void UWBP_CaveWeakSpotMiniGame::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (!bActive)
	{
		return;
	}

	SpotTimeRemaining -= InDeltaTime;
	if (Bar_Timer)
	{
		Bar_Timer->SetPercent(FMath::Clamp(SpotTimeRemaining / FMath::Max(0.1f, TimePerSpot), 0.f, 1.f));
	}

	if (SpotTimeRemaining <= 0.f)
	{
		RegisterMiss();
		if (bActive)
		{
			SpawnNextWeakSpot();
		}
	}
}

FReply UWBP_CaveWeakSpotMiniGame::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::SpaceBar)
	{
		HandleWeakSpotClicked();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_CaveWeakSpotMiniGame::HandleWeakSpotClicked()
{
	if (!bActive)
	{
		return;
	}

	Hits++;
	UpdateStatusText();
	if (Hits >= RequiredHits)
	{
		FinishGame(true);
		return;
	}
	SpawnNextWeakSpot();
}

void UWBP_CaveWeakSpotMiniGame::HandleRockMissClicked()
{
	if (!bActive)
	{
		return;
	}

	RegisterMiss();
}

void UWBP_CaveWeakSpotMiniGame::SpawnNextWeakSpot()
{
	SpotTimeRemaining = TimePerSpot;
	if (Btn_WeakSpot)
	{
		if (UCanvasPanelSlot* SpotSlot = Cast<UCanvasPanelSlot>(Btn_WeakSpot->Slot))
		{
			const float RandX = FMath::FRandRange(20.f, 385.f);
			const float RandY = FMath::FRandRange(16.f, 180.f);
			SpotSlot->SetPosition(FVector2D(RandX, RandY));
		}
	}
}

void UWBP_CaveWeakSpotMiniGame::RegisterMiss()
{
	Misses++;
	UpdateStatusText();
	if (Misses >= MaxMisses)
	{
		FinishGame(false);
	}
}

void UWBP_CaveWeakSpotMiniGame::FinishGame(bool bSuccess)
{
	bActive = false;

	if (APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>())
	{
		if (ActiveCaveNode.IsValid())
		{
			PC->Server_ReportCaveMiniGameResult(ActiveCaveNode.Get(), bSuccess, false, Misses);
		}
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}

	RemoveFromParent();
}

void UWBP_CaveWeakSpotMiniGame::UpdateStatusText()
{
	if (Txt_Status)
	{
		Txt_Status->SetText(FText::FromString(FString::Printf(TEXT("Catlak: %d / %d | Gurultu Hata: %d / %d (Turuncu Catlaga Tikla!)"), Hits, RequiredHits, Misses, MaxMisses)));
	}
}

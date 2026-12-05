#include "UI/WBP_CaveDiamondExtractMiniGame.h"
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

TSharedRef<SWidget> UWBP_CaveDiamondExtractMiniGame::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_CaveDiamondExtractMiniGame::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(580.f, 470.f));
	if (!Box)
	{
		return;
	}

	Txt_Title = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Title"), TEXT("HASSAS ELMAS SOKME"), 20, FLinearColor(0.35f, 0.92f, 1.f, 1.f));
	Txt_Title->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Title, 4.f);

	Txt_Status = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Status"), TEXT("Ibre %25-%75 arasindayken 4 dis kilidi kir! Ortaya dokunma!"), 14);
	Txt_Status->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Status, 4.f);

	Bar_Precision = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Precision"), FLinearColor(0.25f, 0.90f, 0.55f, 1.f), 0.f);
	FRocketYardUIBuilder::AddToVBox(Box, Bar_Precision, 6.f);

	Canvas_DiamondArea = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Canvas_DiamondArea"));
	FRocketYardUIBuilder::AddToVBox(Box, Canvas_DiamondArea, 6.f);

	auto PlaceBtn = [this](UButton* Btn, float X, float Y, float W, float H)
	{
		if (UCanvasPanelSlot* S = Canvas_DiamondArea->AddChildToCanvas(Btn))
		{
			S->SetPosition(FVector2D(X, Y));
			S->SetSize(FVector2D(W, H));
		}
	};

	Btn_Lock_0 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Lock_0"), TEXT("UST KILIT"), FLinearColor(0.50f, 0.40f, 0.25f, 1.f));
	Btn_Lock_1 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Lock_1"), TEXT("ALT KILIT"), FLinearColor(0.50f, 0.40f, 0.25f, 1.f));
	Btn_Lock_2 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Lock_2"), TEXT("SOL KILIT"), FLinearColor(0.50f, 0.40f, 0.25f, 1.f));
	Btn_Lock_3 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Lock_3"), TEXT("SAG KILIT"), FLinearColor(0.50f, 0.40f, 0.25f, 1.f));
	Btn_DiamondCore = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_DiamondCore"), TEXT("ELMAS (VURMA!)"), FLinearColor(0.15f, 0.72f, 0.95f, 1.f));

	PlaceBtn(Btn_Lock_0, 200.f, 10.f, 140.f, 44.f);
	PlaceBtn(Btn_Lock_1, 200.f, 200.f, 140.f, 44.f);
	PlaceBtn(Btn_Lock_2, 20.f, 105.f, 130.f, 44.f);
	PlaceBtn(Btn_Lock_3, 390.f, 105.f, 130.f, 44.f);
	PlaceBtn(Btn_DiamondCore, 185.f, 92.f, 170.f, 70.f);
}

void UWBP_CaveDiamondExtractMiniGame::NativeConstruct()
{
	Super::NativeConstruct();

	if (Btn_Lock_0) Btn_Lock_0->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock0);
	if (Btn_Lock_1) Btn_Lock_1->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock1);
	if (Btn_Lock_2) Btn_Lock_2->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock2);
	if (Btn_Lock_3) Btn_Lock_3->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock3);
	if (Btn_DiamondCore) Btn_DiamondCore->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleDiamondCoreClicked);

	if (!bActive)
	{
		InitForCaveNode(ActiveCaveNode.Get());
	}
}

void UWBP_CaveDiamondExtractMiniGame::NativeDestruct()
{
	if (Btn_Lock_0) Btn_Lock_0->OnClicked.RemoveDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock0);
	if (Btn_Lock_1) Btn_Lock_1->OnClicked.RemoveDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock1);
	if (Btn_Lock_2) Btn_Lock_2->OnClicked.RemoveDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock2);
	if (Btn_Lock_3) Btn_Lock_3->OnClicked.RemoveDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock3);
	if (Btn_DiamondCore) Btn_DiamondCore->OnClicked.RemoveDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleDiamondCoreClicked);

	Super::NativeDestruct();
}

void UWBP_CaveDiamondExtractMiniGame::InitForCaveNode(ACaveWorkNode* InNode)
{
	ActiveCaveNode = InNode;
	for (int32 i = 0; i < 4; ++i)
	{
		bLockCleared[i] = false;
	}
	ClearedCount = 0;
	MissCount = 0;
	NeedlePosition = 0.f;
	NeedleDir = 1;
	bActive = true;
	UpdateStatusText();
}

void UWBP_CaveDiamondExtractMiniGame::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (!bActive)
	{
		return;
	}

	NeedlePosition += NeedleDir * NeedleSpeed * InDeltaTime;
	if (NeedlePosition >= 1.f)
	{
		NeedlePosition = 1.f;
		NeedleDir = -1;
	}
	else if (NeedlePosition <= 0.f)
	{
		NeedlePosition = 0.f;
		NeedleDir = 1;
	}

	if (Bar_Precision)
	{
		Bar_Precision->SetPercent(NeedlePosition);
	}
}

void UWBP_CaveDiamondExtractMiniGame::HandleLock0() { TryUnlock(0, Btn_Lock_0); }
void UWBP_CaveDiamondExtractMiniGame::HandleLock1() { TryUnlock(1, Btn_Lock_1); }
void UWBP_CaveDiamondExtractMiniGame::HandleLock2() { TryUnlock(2, Btn_Lock_2); }
void UWBP_CaveDiamondExtractMiniGame::HandleLock3() { TryUnlock(3, Btn_Lock_3); }

void UWBP_CaveDiamondExtractMiniGame::HandleDiamondCoreClicked()
{
	if (!bActive)
	{
		return;
	}
	MissCount++;
	FinishExtract(false);
}

void UWBP_CaveDiamondExtractMiniGame::TryUnlock(int32 Index, UButton* Btn)
{
	if (!bActive || Index < 0 || Index >= 4 || bLockCleared[Index])
	{
		return;
	}

	if (NeedlePosition >= 0.25f && NeedlePosition <= 0.75f)
	{
		bLockCleared[Index] = true;
		ClearedCount++;
		if (Btn)
		{
			Btn->SetBackgroundColor(FLinearColor(0.16f, 0.68f, 0.30f, 1.f));
			Btn->SetIsEnabled(false);
		}
		UpdateStatusText();

		if (ClearedCount >= 4)
		{
			FinishExtract(true);
		}
	}
	else
	{
		MissCount++;
		UpdateStatusText();
		if (MissCount >= 3)
		{
			FinishExtract(false);
		}
	}
}

void UWBP_CaveDiamondExtractMiniGame::FinishExtract(bool bPerfectExtract)
{
	bActive = false;

	if (APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>())
	{
		if (ActiveCaveNode.IsValid())
		{
			PC->Server_ReportCaveMiniGameResult(ActiveCaveNode.Get(), true, bPerfectExtract, MissCount);
		}
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}

	RemoveFromParent();
}

void UWBP_CaveDiamondExtractMiniGame::UpdateStatusText()
{
	if (Txt_Status)
	{
		Txt_Status->SetText(FText::FromString(FString::Printf(TEXT("Kilit: %d / 4 | Hata: %d / 3 | Guvenli: %%25-%%75 (Ortaya Dokunma!)"), ClearedCount, MissCount)));
	}
}

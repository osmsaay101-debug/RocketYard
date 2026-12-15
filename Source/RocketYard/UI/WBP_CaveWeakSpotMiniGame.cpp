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
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(560.f, 470.f));
	if (!Box)
	{
		return;
	}

	Txt_Title = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Title"), TEXT("CATLAK VURUSU - ZAYIF NOKTAYI KIR!"), 20, FLinearColor(1.f, 0.84f, 0.25f, 1.f));
	Txt_Title->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Title, 4.f);

	Txt_Status = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Status"), TEXT("Catlak: 0 / 4 | Gurultu Hata: 0 / 3"), 14);
	Txt_Status->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Status, 4.f);

	Bar_Timer = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Timer"), FLinearColor(0.95f, 0.65f, 0.15f, 1.f), 1.f);
	FRocketYardUIBuilder::AddToVBox(Box, Bar_Timer, 6.f);

	Canvas_RockArea = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Canvas_RockArea"));
	FRocketYardUIBuilder::AddToVBox(Box, Canvas_RockArea, 6.f);

	Btn_RockMiss = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_RockMiss"), TEXT("KAYA YUZEYI (ISKA = +15 GURULTU)"), FLinearColor(0.20f, 0.21f, 0.24f, 1.f));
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

	Btn_Cancel = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Cancel"), TEXT("[ESC] Kaziyi Iptal Et"), FLinearColor(0.45f, 0.18f, 0.18f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Cancel, 4.f);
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
	if (Btn_Cancel)
	{
		Btn_Cancel->OnClicked.AddDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleCancelClicked);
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
	if (Btn_Cancel)
	{
		Btn_Cancel->OnClicked.RemoveDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleCancelClicked);
	}

	Super::NativeDestruct();
}

void UWBP_CaveWeakSpotMiniGame::InitForCaveNode(ACaveWorkNode* InNode, int32 InSessionId)
{
	ActiveCaveNode = InNode;
	if (InSessionId > 0)
	{
		ActiveSessionId = InSessionId;
	}
	RecordedInputs.Reset();
	Hits = 0;
	Misses = 0;
	bActive = true;
	SpawnNextWeakSpot();
	UpdateStatusText(TEXT("Hatasiz bitirirsen +1 bonus cevher!"));
}

void UWBP_CaveWeakSpotMiniGame::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (!bActive)
	{
		return;
	}

	SpotTimeRemaining -= InDeltaTime;
	const float Pct = FMath::Clamp(SpotTimeRemaining / FMath::Max(0.1f, CurrentSpotLimit), 0.f, 1.f);
	if (Bar_Timer)
	{
		Bar_Timer->SetPercent(Pct);
		const FLinearColor BarColor = (SpotTimeRemaining < 0.7f)
			? FLinearColor(0.95f, 0.22f, 0.16f, 1.f)
			: FLinearColor(0.95f, 0.65f, 0.15f, 1.f);
		Bar_Timer->SetFillColorAndOpacity(BarColor);
	}

	// Game-feel: decaying trauma shake (summed sines) + subtle hit pop settle
	if (ShakeTrauma > 0.f)
	{
		ShakeTrauma = FMath::Max(0.f, ShakeTrauma - 2.4f * InDeltaTime);
		ShakeClock += InDeltaTime * 34.f;
		const float Shake = ShakeTrauma * ShakeTrauma;
		SetRenderTranslation(FVector2D(10.f * Shake * FMath::Sin(ShakeClock * 1.7f), 6.f * Shake * FMath::Sin(ShakeClock * 2.3f)));
		if (ShakeTrauma <= 0.f)
		{
			SetRenderTranslation(FVector2D::ZeroVector);
		}
	}
	if (PopTimer > 0.f)
	{
		PopTimer = FMath::Max(0.f, PopTimer - InDeltaTime);
		const float Alpha = PopTimer / 0.14f;
		const float Scale = 1.f + 0.045f * Alpha;
		SetRenderScale(FVector2D(Scale, Scale));
		if (PopTimer <= 0.f)
		{
			SetRenderScale(FVector2D::UnitVector);
		}
	}

	if (SpotTimeRemaining <= 0.f)
	{
		RegisterMiss(TEXT("SURE DOLDU! +15 Gurultu"));
		if (bActive)
		{
			SpawnNextWeakSpot();
		}
	}
}

FReply UWBP_CaveWeakSpotMiniGame::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		CancelGame();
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
	RecordedInputs.Add(1);
	PopTimer = 0.14f;
	if (Hits >= RequiredHits)
	{
		UpdateStatusText(TEXT("KAYA KIRILDI!"));
		FinishGame(true);
		return;
	}
	SpawnNextWeakSpot();
	UpdateStatusText(TEXT("ISABET!"));
}

void UWBP_CaveWeakSpotMiniGame::HandleRockMissClicked()
{
	if (!bActive)
	{
		return;
	}

	RegisterMiss(TEXT("ISKA! +15 Gurultu"));
}

void UWBP_CaveWeakSpotMiniGame::HandleCancelClicked()
{
	CancelGame();
}

void UWBP_CaveWeakSpotMiniGame::SpawnNextWeakSpot()
{
	// Progressive difficulty: slightly tighter time and smaller crack target per hit
	CurrentSpotLimit = FMath::Max(1.45f, TimePerSpot - Hits * 0.22f);
	SpotTimeRemaining = CurrentSpotLimit;

	if (Btn_WeakSpot)
	{
		const float SpotW = FMath::Max(74.f, 110.f - Hits * 11.f);
		const float SpotH = FMath::Max(38.f, 52.f - Hits * 4.f);
		if (UCanvasPanelSlot* SpotSlot = Cast<UCanvasPanelSlot>(Btn_WeakSpot->Slot))
		{
			const float MaxX = FMath::Max(40.f, 500.f - SpotW);
			const float MaxY = FMath::Max(40.f, 234.f - SpotH);
			SpotSlot->SetSize(FVector2D(SpotW, SpotH));
			SpotSlot->SetPosition(FVector2D(FMath::FRandRange(18.f, MaxX), FMath::FRandRange(14.f, MaxY)));
		}

		const FLinearColor SpotColor = FMath::Lerp(
			FLinearColor(0.95f, 0.55f, 0.10f, 1.f),
			FLinearColor(1.0f, 0.28f, 0.08f, 1.f),
			FMath::Clamp(static_cast<float>(Hits) / FMath::Max(1.f, static_cast<float>(RequiredHits)), 0.f, 1.f));
		Btn_WeakSpot->SetBackgroundColor(SpotColor);
	}
}

void UWBP_CaveWeakSpotMiniGame::RegisterMiss(const FString& Reason)
{
	Misses++;
	RecordedInputs.Add(0);
	ShakeTrauma = FMath::Clamp(ShakeTrauma + 0.65f, 0.f, 1.f);
	UpdateStatusText(Reason);
	if (Misses >= MaxMisses)
	{
		FinishGame(false);
	}
}

void UWBP_CaveWeakSpotMiniGame::FinishGame(bool bSuccess)
{
	bActive = false;
	SetRenderTranslation(FVector2D::ZeroVector);
	SetRenderScale(FVector2D::UnitVector);

	APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>();
	ACaveWorkNode* NodeToReport = ActiveCaveNode.Get();
	RemoveFromParent();

	// Reset input BEFORE calling Server RPC so a newly opened ChoicePrompt keeps mouse + keyboard focus!
	if (PC)
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
		if (NodeToReport)
		{
			PC->Server_ReportCaveMiniGameResult(NodeToReport, ActiveSessionId, RecordedInputs);
		}
	}
}

void UWBP_CaveWeakSpotMiniGame::CancelGame()
{
	if (!bActive)
	{
		return;
	}
	bActive = false;

	if (APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>())
	{
		if (ActiveCaveNode.IsValid())
		{
			PC->Server_CancelCaveMiniGame(ActiveCaveNode.Get());
		}
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}

	RemoveFromParent();
}

void UWBP_CaveWeakSpotMiniGame::UpdateStatusText(const FString& ExtraNote)
{
	if (Txt_Status)
	{
		const FString Suffix = ExtraNote.IsEmpty() ? TEXT("") : FString::Printf(TEXT(" | %s"), *ExtraNote);
		Txt_Status->SetText(FText::FromString(FString::Printf(TEXT("Catlak: %d / %d | Hata: %d / %d%s"), Hits, RequiredHits, Misses, MaxMisses, *Suffix)));
	}
}

void UWBP_CaveWeakSpotMiniGame::CloseWindow(ERYWindowCloseReason Reason)
{
	if (bActive)
	{
		CancelGame(); // tells the server the dig was cancelled
		return;
	}
	RemoveFromParent();
	APC_PrisonerController_K2::ReleaseWindow(GetOwningPlayer(), this);
}

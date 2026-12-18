#include "UI/WBP_CaveDiamondExtractMiniGame.h"
#include "Cave/CaveWorkNode.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/ProgressBar.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

namespace
{
	/** G-18: a flat rounded lock plate; every state (also disabled) gets the same brush so a cleared lock stays green */
	void StyleLockButton(UButton* Btn, const FLinearColor& Fill, const FLinearColor& Rim, const FLinearColor& LabelColor)
	{
		if (!Btn)
		{
			return;
		}
		FButtonStyle Style = Btn->GetStyle();
		const FSlateBrush Normal = FRocketYardUIBuilder::MakeRoundedBrush(Fill, Rim, 7.f, 1.f);
		Style.SetNormal(Normal);
		Style.SetHovered(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::WithAlpha(Fill, FMath::Min(1.f, Fill.A + 0.15f)), RYStyle::WithAlpha(Rim, 1.f), 7.f, 2.f));
		Style.SetPressed(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::WithAlpha(Fill, FMath::Min(1.f, Fill.A + 0.25f)), RYStyle::WithAlpha(Rim, 1.f), 7.f, 1.5f));
		Style.SetDisabled(Normal);
		Btn->SetStyle(Style);
		Btn->SetBackgroundColor(FLinearColor::White);
		if (UTextBlock* Label = Cast<UTextBlock>(Btn->GetContent()))
		{
			Label->SetColorAndOpacity(FSlateColor(LabelColor));
		}
	}
}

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
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredGlassModal(WidgetTree, FVector2D(620.f, 540.f), RYStyle::Accent);
	if (!Box)
	{
		return;
	}

	Txt_Title = FRocketYardUIBuilder::MakeHeading(WidgetTree, TEXT("Txt_Title"), TEXT("HASSAS ELMAS SOKME"), 20, RYStyle::TextMain);
	Txt_Title->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Title, 3.f);

	Txt_Status = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Status"), TEXT("Ibre YESIL BOLGEDEYKEN parlayan kilide tikla veya [SPACE] bas!"), 13, RYStyle::TextDim);
	Txt_Status->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Status, 3.f);

	Txt_ZoneBadge = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ZoneBadge"), TEXT("BEKLE..."), 15, RYStyle::Warn);
	Txt_ZoneBadge->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ZoneBadge, 2.f);

	// Explicit visual timing track with clearly drawn green safe zone + moving needle (game-ui-ux: never color-only)
	USizeBox* TrackBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TrackSizeBox"));
	TrackBox->SetWidthOverride(TrackWidth);
	TrackBox->SetHeightOverride(34.f);
	FRocketYardUIBuilder::AddToVBox(Box, TrackBox, 6.f, HAlign_Center);

	Canvas_PrecisionTrack = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Canvas_PrecisionTrack"));
	TrackBox->SetContent(Canvas_PrecisionTrack);

	UBorder* TrackBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TrackBg"));
	TrackBg->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::TrackFill, RYStyle::WithAlpha(RYStyle::TextMain, 0.16f), 7.f, 1.f));
	TrackBg->SetBrushColor(FLinearColor::White);
	if (UCanvasPanelSlot* BgSlot = Canvas_PrecisionTrack->AddChildToCanvas(TrackBg))
	{
		BgSlot->SetPosition(FVector2D(0.f, 2.f));
		BgSlot->SetSize(FVector2D(TrackWidth, 30.f));
	}

	Border_SafeZone = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("Border_SafeZone"));
	Border_SafeZone->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::WithAlpha(RYStyle::Good, 0.55f), RYStyle::WithAlpha(RYStyle::Good, 0.90f), 6.f, 1.f));
	Border_SafeZone->SetBrushColor(FLinearColor::White);
	if (UCanvasPanelSlot* SafeSlot = Canvas_PrecisionTrack->AddChildToCanvas(Border_SafeZone))
	{
		SafeSlot->SetPosition(FVector2D(TrackWidth * SafeMin, 3.f));
		SafeSlot->SetSize(FVector2D(TrackWidth * (SafeMax - SafeMin), 28.f));
	}

	Border_Needle = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("Border_Needle"));
	Border_Needle->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor(0.97f, 0.95f, 0.90f, 1.f), FLinearColor(0.f, 0.f, 0.f, 0.80f), 3.f, 1.5f));
	Border_Needle->SetBrushColor(FLinearColor::White);
	if (UCanvasPanelSlot* NeedleSlot = Canvas_PrecisionTrack->AddChildToCanvas(Border_Needle))
	{
		NeedleSlot->SetPosition(FVector2D(0.f, 0.f));
		NeedleSlot->SetSize(FVector2D(12.f, 34.f));
	}

	USizeBox* AreaBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("DiamondAreaSizeBox"));
	AreaBox->SetWidthOverride(560.f);
	AreaBox->SetHeightOverride(255.f);
	FRocketYardUIBuilder::AddToVBox(Box, AreaBox, 6.f, HAlign_Center);

	Canvas_DiamondArea = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Canvas_DiamondArea"));
	AreaBox->SetContent(Canvas_DiamondArea);

	auto PlaceBtn = [this](UButton* Btn, float X, float Y, float W, float H)
	{
		if (UCanvasPanelSlot* S = Canvas_DiamondArea->AddChildToCanvas(Btn))
		{
			S->SetPosition(FVector2D(X, Y));
			S->SetSize(FVector2D(W, H));
		}
	};

	Btn_Lock_0 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Lock_0"), TEXT("1. UST KILIT"), FLinearColor(0.24f, 0.27f, 0.32f, 1.f));
	Btn_Lock_1 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Lock_1"), TEXT("2. SAG KILIT"), FLinearColor(0.24f, 0.27f, 0.32f, 1.f));
	Btn_Lock_2 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Lock_2"), TEXT("3. ALT KILIT"), FLinearColor(0.24f, 0.27f, 0.32f, 1.f));
	Btn_Lock_3 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Lock_3"), TEXT("4. SOL KILIT"), FLinearColor(0.24f, 0.27f, 0.32f, 1.f));
	Btn_DiamondCore = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_DiamondCore"), TEXT("ELMAS CEKIRDEGI\n(DOKUNMA!)"), FLinearColor(0.10f, 0.56f, 0.78f, 1.f));
	// The diamond: a cool teal glass gem with a red warning rim on hover
	StyleLockButton(Btn_DiamondCore, RYStyle::WithAlpha(RYStyle::Accent, 0.28f), RYStyle::WithAlpha(RYStyle::Accent, 0.85f), RYStyle::TextMain);
	{
		FButtonStyle CoreStyle = Btn_DiamondCore->GetStyle();
		CoreStyle.SetHovered(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::WithAlpha(RYStyle::Accent, 0.34f), RYStyle::Bad, 7.f, 2.f));
		Btn_DiamondCore->SetStyle(CoreStyle);
	}

	PlaceBtn(Btn_Lock_0, 195.f, 8.f, 170.f, 46.f);
	PlaceBtn(Btn_Lock_1, 390.f, 104.f, 160.f, 46.f);
	PlaceBtn(Btn_Lock_2, 195.f, 200.f, 170.f, 46.f);
	PlaceBtn(Btn_Lock_3, 10.f, 104.f, 160.f, 46.f);
	PlaceBtn(Btn_DiamondCore, 185.f, 88.f, 190.f, 78.f);

	Btn_Cancel = FRocketYardUIBuilder::MakeGlassButton(WidgetTree, TEXT("Btn_Cancel"), TEXT("[ESC] SOKMEYI IPTAL ET"), RYStyle::Bad);
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Cancel, 4.f);
}

void UWBP_CaveDiamondExtractMiniGame::NativeConstruct()
{
	Super::NativeConstruct();

	SetIsFocusable(true);
	if (Btn_Lock_0) Btn_Lock_0->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock0);
	if (Btn_Lock_1) Btn_Lock_1->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock1);
	if (Btn_Lock_2) Btn_Lock_2->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock2);
	if (Btn_Lock_3) Btn_Lock_3->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleLock3);
	if (Btn_DiamondCore) Btn_DiamondCore->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleDiamondCoreClicked);
	if (Btn_Cancel) Btn_Cancel->OnClicked.AddDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleCancelClicked);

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
	if (Btn_Cancel) Btn_Cancel->OnClicked.RemoveDynamic(this, &UWBP_CaveDiamondExtractMiniGame::HandleCancelClicked);

	Super::NativeDestruct();
}

UButton* UWBP_CaveDiamondExtractMiniGame::GetLockButton(int32 Index) const
{
	switch (Index)
	{
	case 0: return Btn_Lock_0;
	case 1: return Btn_Lock_1;
	case 2: return Btn_Lock_2;
	case 3: return Btn_Lock_3;
	default: return nullptr;
	}
}

void UWBP_CaveDiamondExtractMiniGame::RefreshLockVisuals()
{
	for (int32 i = 0; i < 4; ++i)
	{
		UButton* Btn = GetLockButton(i);
		if (!Btn)
		{
			continue;
		}

		if (bLockCleared[i])
		{
			StyleLockButton(Btn, RYStyle::WithAlpha(RYStyle::Good, 0.30f), RYStyle::WithAlpha(RYStyle::Good, 0.90f), RYStyle::Good);
			Btn->SetIsEnabled(false);
		}
		else if (i == ClearedCount)
		{
			// The single active target lock: lit amber
			StyleLockButton(Btn, RYStyle::WithAlpha(RYStyle::Warn, 0.40f), RYStyle::Warn, RYStyle::TextMain);
			Btn->SetIsEnabled(true);
		}
		else
		{
			StyleLockButton(Btn, RYStyle::WithAlpha(RYStyle::GlassFillHi, 0.70f), RYStyle::GlassRim, RYStyle::TextDim);
			Btn->SetIsEnabled(false);
		}
	}
}

void UWBP_CaveDiamondExtractMiniGame::InitForCaveNode(ACaveWorkNode* InNode, int32 InSessionId)
{
	ActiveCaveNode = InNode;
	if (InSessionId > 0)
	{
		ActiveSessionId = InSessionId;
	}
	RecordedInputs.Reset();
	for (int32 i = 0; i < 4; ++i)
	{
		bLockCleared[i] = false;
	}
	ClearedCount = 0;
	MissCount = 0;
	NeedlePosition = 0.05f;
	NeedleDir = 1;
	ShakeTrauma = 0.f;
	PopTimer = 0.f;
	bActive = true;
	RefreshLockVisuals();
	UpdateStatusText(TEXT("Ibre YESIL alandayken parlayan kilide tikla veya SPACE bas!"));
}

void UWBP_CaveDiamondExtractMiniGame::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (!bActive)
	{
		return;
	}

	const float CurrentSpeed = NeedleSpeed * (1.f + 0.14f * static_cast<float>(ClearedCount));
	NeedlePosition += NeedleDir * CurrentSpeed * InDeltaTime;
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

	const bool bInSafeZone = (NeedlePosition >= SafeMin && NeedlePosition <= SafeMax);
	if (Border_Needle)
	{
		if (UCanvasPanelSlot* NeedleSlot = Cast<UCanvasPanelSlot>(Border_Needle->Slot))
		{
			NeedleSlot->SetPosition(FVector2D(NeedlePosition * (TrackWidth - 12.f), 0.f));
		}
	}
	if (Txt_ZoneBadge)
	{
		Txt_ZoneBadge->SetText(FText::FromString(bInSafeZone ? TEXT(">>> YESIL BOLGEDE! SIMDI VUR! [TIKLA / SPACE] <<<") : TEXT("BEKLE... (Ibre yesil alana girsin)")));
		Txt_ZoneBadge->SetColorAndOpacity(FSlateColor(bInSafeZone ? RYStyle::Good : RYStyle::Warn));
	}

	// Game-feel: smooth trauma shake on miss + subtle pop on lock break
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
		const float Scale = 1.f + 0.045f * (PopTimer / 0.14f);
		SetRenderScale(FVector2D(Scale, Scale));
		if (PopTimer <= 0.f)
		{
			SetRenderScale(FVector2D::UnitVector);
		}
	}
}

FReply UWBP_CaveDiamondExtractMiniGame::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		CancelExtract();
		return FReply::Handled();
	}
	if (InKeyEvent.GetKey() == EKeys::SpaceBar && bActive && ClearedCount < 4)
	{
		TryUnlock(ClearedCount, GetLockButton(ClearedCount));
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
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
	ShakeTrauma = 1.f;
	UpdateStatusText(TEXT("ELMASA VURDUN! KIRILDI!"));
	FinishExtract(false);
}

void UWBP_CaveDiamondExtractMiniGame::HandleCancelClicked()
{
	CancelExtract();
}

void UWBP_CaveDiamondExtractMiniGame::TryUnlock(int32 Index, UButton* Btn)
{
	if (!bActive || Index != ClearedCount || Index < 0 || Index >= 4 || bLockCleared[Index])
	{
		return;
	}

	if (NeedlePosition >= SafeMin && NeedlePosition <= SafeMax)
	{
		bLockCleared[Index] = true;
		ClearedCount++;
		RecordedInputs.Add(1);
		PopTimer = 0.14f;
		RefreshLockVisuals();
		UpdateStatusText(TEXT("KILIT KIRILDI!"));

		if (ClearedCount >= 4)
		{
			FinishExtract(true);
		}
	}
	else
	{
		MissCount++;
		RecordedInputs.Add(0);
		ShakeTrauma = FMath::Clamp(ShakeTrauma + 0.70f, 0.f, 1.f);
		UpdateStatusText(TEXT("ISKA! +15 Gurultu"));
		if (MissCount >= 3)
		{
			FinishExtract(false);
		}
	}
}

void UWBP_CaveDiamondExtractMiniGame::FinishExtract(bool bPerfectExtract)
{
	bActive = false;
	SetRenderTranslation(FVector2D::ZeroVector);
	SetRenderScale(FVector2D::UnitVector);

	APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>();
	ACaveWorkNode* NodeToReport = ActiveCaveNode.Get();
	RemoveFromParent();

	// Reset input BEFORE calling Server RPC so WBP_ChoicePrompt keeps focus & mouse cursor!
	if (PC)
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
		if (NodeToReport)
		{
			PC->Server_ReportCaveMiniGameResult(NodeToReport, ActiveSessionId, RecordedInputs);
		}
	}
}

void UWBP_CaveDiamondExtractMiniGame::CancelExtract()
{
	if (!bActive)
	{
		return;
	}
	bActive = false;
	SetRenderTranslation(FVector2D::ZeroVector);
	SetRenderScale(FVector2D::UnitVector);

	APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>();
	ACaveWorkNode* NodeToReport = ActiveCaveNode.Get();
	RemoveFromParent();

	if (PC)
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
		if (NodeToReport)
		{
			PC->Server_CancelCaveMiniGame(NodeToReport);
		}
	}
}

void UWBP_CaveDiamondExtractMiniGame::UpdateStatusText(const FString& ExtraNote)
{
	if (Txt_Status)
	{
		const FString Suffix = ExtraNote.IsEmpty() ? TEXT("") : FString::Printf(TEXT(" | %s"), *ExtraNote);
		Txt_Status->SetText(FText::FromString(FString::Printf(TEXT("Kilit: %d / 4 | Hata: %d / 3%s"), ClearedCount, MissCount, *Suffix)));
	}
}

void UWBP_CaveDiamondExtractMiniGame::CloseWindow(ERYWindowCloseReason Reason)
{
	if (bActive)
	{
		CancelExtract(); // tells the server the dig was cancelled
		return;
	}
	RemoveFromParent();
	APC_PrisonerController_K2::ReleaseWindow(GetOwningPlayer(), this);
}

#include "UI/WBP_TactileHud.h"
#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"
#include "Components/WrapBoxSlot.h"
#include "GameFramework/PlayerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Tactile/RYTactileComponent.h"
#include "UI/RocketYardUIBuilder.h"

namespace
{
	constexpr float PanelWidth = 480.f;
	constexpr float ThinWidth = 640.f; // G-120: one line of controls
	constexpr float PointerSize = 15.f; // G-128
	constexpr float PanelBottomOffset = 150.f; // above the hotbar (bottom centre, 36 px up, ~95 px tall)
	constexpr float FadeSeconds = 0.18f;
	constexpr float SlidePixels = 22.f;
	constexpr float PopSeconds = 0.28f;
	constexpr float BarInterpSpeed = 14.f;

	FLinearColor ToneColor(ERYTactileHudTone Tone, bool bNeutralIsAccent)
	{
		switch (Tone)
		{
		case ERYTactileHudTone::Good: return RYStyle::Good;
		case ERYTactileHudTone::Warn: return RYStyle::Warn;
		case ERYTactileHudTone::Bad:  return RYStyle::Bad;
		default:                      return bNeutralIsAccent ? RYStyle::Accent : RYStyle::TextMain;
		}
	}

	float EaseOut(float T)
	{
		T = FMath::Clamp(T, 0.f, 1.f);
		return 1.f - (1.f - T) * (1.f - T) * (1.f - T);
	}

	/** Sets the text only when it differs (FText::ToString gives a reference: no allocation to compare) */
	void SetTextIfChanged(UTextBlock* Txt, const FText& New)
	{
		if (Txt && !Txt->GetText().ToString().Equals(New.ToString(), ESearchCase::CaseSensitive))
		{
			Txt->SetText(New);
		}
	}

	void SetShown(UWidget* W, bool bShow, ESlateVisibility Visible = ESlateVisibility::HitTestInvisible)
	{
		if (!W)
		{
			return;
		}
		const ESlateVisibility Want = bShow ? Visible : ESlateVisibility::Collapsed;
		if (W->GetVisibility() != Want)
		{
			W->SetVisibility(Want);
		}
	}

	void SetFillWeight(UHorizontalBoxSlot* S, float Weight)
	{
		if (S)
		{
			FSlateChildSize Size(ESlateSizeRule::Fill);
			Size.Value = FMath::Max(Weight, 0.f);
			S->SetSize(Size);
		}
	}

	UHorizontalBoxSlot* AddFill(UHorizontalBox* Box, UWidget* Child, float Weight)
	{
		UHorizontalBoxSlot* S = Box ? Box->AddChildToHorizontalBox(Child) : nullptr;
		if (S)
		{
			SetFillWeight(S, Weight);
			S->SetVerticalAlignment(VAlign_Fill);
			S->SetHorizontalAlignment(HAlign_Fill);
		}
		return S;
	}

	void FillOverlay(UOverlay* Ov, UWidget* Child, const FMargin& Pad)
	{
		if (UOverlaySlot* S = Ov->AddChildToOverlay(Child))
		{
			S->SetHorizontalAlignment(HAlign_Fill);
			S->SetVerticalAlignment(VAlign_Fill);
			S->SetPadding(Pad);
		}
	}

	void ResetState(FRYTactileHudState& S)
	{
		S.Title = FText::GetEmpty();
		S.Subtitle = FText::GetEmpty();
		S.Status = FText::GetEmpty();
		S.StatusTone = ERYTactileHudTone::Neutral;
		S.Progress = -1.f;
		S.ProgressText = FText::GetEmpty();
		S.Meters.Reset();
		S.Controls.Reset();
		S.bPanelAside = false;
		S.AsideHeight = 0.6f;
		S.bThin = false;
	}
}

// ------------------------------------------------------------------ layout

TSharedRef<SWidget> UWBP_TactileHud::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_TactileHud::BuildLayout()
{
	UWidgetTree* Tree = WidgetTree;
	SetVisibility(ESlateVisibility::HitTestInvisible);

	RootCanvas = Tree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("TactileHud_Root"));
	Tree->RootWidget = RootCanvas;

	USizeBox* SizeBox = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TactileHud_Size"));
	SizeBox->SetWidthOverride(PanelWidth);
	PanelRoot = SizeBox;
	if (UCanvasPanelSlot* S = RootCanvas->AddChildToCanvas(SizeBox))
	{
		S->SetAnchors(FAnchors(0.5f, 1.f, 0.5f, 1.f));
		S->SetAlignment(FVector2D(0.5f, 1.f));
		S->SetPosition(FVector2D(0.f, -PanelBottomOffset));
		S->SetAutoSize(true);
	}
	SizeBox->SetVisibility(ESlateVisibility::Collapsed);
	SizeBox->SetRenderOpacity(0.f);

	PointerDot = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_Pointer"));
	PointerDot->SetBrush(FSlateRoundedBoxBrush(FLinearColor(1.f, 1.f, 1.f, 0.95f), PointerSize * 0.5f, FLinearColor(0.02f, 0.02f, 0.02f, 0.9f), 2.5f));
	if (UCanvasPanelSlot* S = RootCanvas->AddChildToCanvas(PointerDot))
	{
		S->SetAlignment(FVector2D(0.5f, 0.5f));
		S->SetSize(FVector2D(PointerSize, PointerSize));
		S->SetZOrder(5);
	}
	PointerDot->SetVisibility(ESlateVisibility::Collapsed);

	Panel = FRocketYardUIBuilder::MakeGlassPanel(Tree, TEXT("TactileHud_Panel"), RYStyle::GlassRim, 12.f);
	SizeBox->SetContent(Panel);

	UVerticalBox* Outer = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("TactileHud_Outer"));
	Panel->SetContent(Outer);

	// the accent strip on top, in the station's tone
	Strip = FRocketYardUIBuilder::MakeAccentStrip(Tree, TEXT("TactileHud_Strip"), RYStyle::Accent, 3.f);
	StripShown = StripTarget = RYStyle::Accent;
	if (UVerticalBoxSlot* S = Outer->AddChildToVerticalBox(Strip))
	{
		S->SetPadding(FMargin(22.f, 0.f, 22.f, 0.f));
	}

	UVerticalBox* Body = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("TactileHud_Body"));
	if (UVerticalBoxSlot* S = Outer->AddChildToVerticalBox(Body))
	{
		S->SetPadding(FMargin(20.f, 10.f, 20.f, 14.f));
	}

	// title (caps) and the short progress text on the right
	UHorizontalBox* Header = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("TactileHud_Header"));
	Body->AddChildToVerticalBox(Header);
	TitleText = FRocketYardUIBuilder::MakeHeading(Tree, TEXT("TactileHud_Title"), TEXT(""), 18, RYStyle::TextMain);
	if (UHorizontalBoxSlot* S = Header->AddChildToHorizontalBox(TitleText))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}
	ProgressText = FRocketYardUIBuilder::MakeText(Tree, TEXT("TactileHud_ProgressText"), TEXT(""), 13, RYStyle::TextDim);
	ProgressText->SetAutoWrapText(false);
	ProgressText->SetJustification(ETextJustify::Right);
	if (UHorizontalBoxSlot* S = Header->AddChildToHorizontalBox(ProgressText))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(12.f, 0.f, 0.f, 0.f));
	}

	SubtitleText = FRocketYardUIBuilder::MakeText(Tree, TEXT("TactileHud_Subtitle"), TEXT(""), 13, RYStyle::TextDim);
	SubtitleText->SetShadowOffset(FVector2D::ZeroVector);
	if (UVerticalBoxSlot* S = Body->AddChildToVerticalBox(SubtitleText))
	{
		S->SetPadding(FMargin(0.f, 1.f, 0.f, 0.f));
	}

	// overall progress: a thin rounded line
	USizeBox* ProgSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TactileHud_ProgressSize"));
	ProgSize->SetHeightOverride(4.f);
	ProgressRow = ProgSize;
	if (UVerticalBoxSlot* S = Body->AddChildToVerticalBox(ProgSize))
	{
		S->SetPadding(FMargin(0.f, 8.f, 0.f, 2.f));
	}
	UBorder* ProgTrack = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_ProgressTrack"));
	ProgTrack->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::TrackFill, FLinearColor::Transparent, 2.f, 0.f));
	ProgTrack->SetPadding(FMargin(0.f));
	ProgSize->SetContent(ProgTrack);
	UHorizontalBox* ProgBox = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("TactileHud_ProgressBox"));
	ProgTrack->SetContent(ProgBox);
	ProgressFill = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_ProgressFill"));
	ProgressFill->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor::White, FLinearColor::Transparent, 2.f, 0.f));
	ProgressFill->SetBrushColor(RYStyle::Accent);
	// the fill spans the track and is scaled from its left edge (a render transform: no layout pass while it glides)
	ProgressFill->SetRenderTransformPivot(FVector2D(0.f, 0.5f));
	ProgressFill->SetRenderScale(FVector2D(0.f, 1.f));
	ProgressFillSlot = AddFill(ProgBox, ProgressFill, 1.f);
	ProgressRestSlot = AddFill(ProgBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("TactileHud_ProgressRest")), 0.f);

	// meters
	MeterBox = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("TactileHud_Meters"));
	if (UVerticalBoxSlot* S = Body->AddChildToVerticalBox(MeterBox))
	{
		S->SetPadding(FMargin(0.f, 2.f, 0.f, 0.f));
	}
	MeterRows.SetNum(MaxMeters);
	for (int32 i = 0; i < MaxMeters; ++i)
	{
		BuildMeterRow(i);
	}

	// status: a tone dot and the line
	StatusRow = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("TactileHud_StatusRow"));
	if (UVerticalBoxSlot* S = Body->AddChildToVerticalBox(StatusRow))
	{
		S->SetPadding(FMargin(0.f, 10.f, 0.f, 0.f));
	}
	USizeBox* DotSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TactileHud_StatusDotSize"));
	DotSize->SetWidthOverride(8.f);
	DotSize->SetHeightOverride(8.f);
	StatusDot = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_StatusDot"));
	StatusDot->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor::White, FLinearColor::Transparent, 4.f, 0.f));
	StatusDot->SetBrushColor(RYStyle::Accent);
	DotSize->SetContent(StatusDot);
	if (UHorizontalBoxSlot* S = StatusRow->AddChildToHorizontalBox(DotSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(1.f, 0.f, 9.f, 0.f));
	}
	StatusText = FRocketYardUIBuilder::MakeText(Tree, TEXT("TactileHud_Status"), TEXT(""), 15, RYStyle::TextMain);
	StatusText->SetRenderTransformPivot(FVector2D(0.f, 0.5f));
	if (UHorizontalBoxSlot* S = StatusRow->AddChildToHorizontalBox(StatusText))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	// a hairline, then the controls as key caps
	USizeBox* DivSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TactileHud_DividerSize"));
	DivSize->SetHeightOverride(1.f);
	UBorder* DivLine = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_Divider"));
	DivLine->SetBrushColor(RYStyle::GlassRim);
	DivSize->SetContent(DivLine);
	Divider = DivSize;
	if (UVerticalBoxSlot* S = Body->AddChildToVerticalBox(DivSize))
	{
		S->SetPadding(FMargin(0.f, 10.f, 0.f, 8.f));
	}

	ControlBox = Tree->ConstructWidget<UWrapBox>(UWrapBox::StaticClass(), TEXT("TactileHud_Controls"));
	ControlBox->SetInnerSlotPadding(FVector2D(16.f, 6.f));
	Body->AddChildToVerticalBox(ControlBox);
	ControlRows.SetNum(MaxControls);
	for (int32 i = 0; i < MaxControls; ++i)
	{
		BuildControlRow(i);
	}
}

void UWBP_TactileHud::BuildMeterRow(int32 Index)
{
	UWidgetTree* Tree = WidgetTree;
	FRYTactileHudMeterRow& Row = MeterRows[Index];
	const FString P = FString::Printf(TEXT("TactileHud_Meter%d"), Index);

	Row.Root = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), *P);
	if (UVerticalBoxSlot* S = MeterBox->AddChildToVerticalBox(Row.Root))
	{
		S->SetPadding(FMargin(0.f, 7.f, 0.f, 0.f));
	}
	Row.Root->SetVisibility(ESlateVisibility::Collapsed);

	UHorizontalBox* Head = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *(P + TEXT("_Head")));
	Row.Root->AddChildToVerticalBox(Head);
	Row.Label = FRocketYardUIBuilder::MakeHeading(Tree, *(P + TEXT("_Label")), TEXT(""), 12, RYStyle::TextDim);
	Row.Label->SetShadowOffset(FVector2D::ZeroVector);
	if (UHorizontalBoxSlot* S = Head->AddChildToHorizontalBox(Row.Label))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Bottom);
	}
	Row.Value = FRocketYardUIBuilder::MakeText(Tree, *(P + TEXT("_Value")), TEXT(""), 13, RYStyle::TextMain);
	Row.Value->SetAutoWrapText(false);
	Row.Value->SetJustification(ETextJustify::Right);
	Row.Value->SetShadowOffset(FVector2D::ZeroVector);
	if (UHorizontalBoxSlot* S = Head->AddChildToHorizontalBox(Row.Value))
	{
		S->SetVerticalAlignment(VAlign_Bottom);
		S->SetPadding(FMargin(10.f, 0.f, 0.f, 0.f));
	}

	USizeBox* BarSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *(P + TEXT("_BarSize")));
	BarSize->SetHeightOverride(14.f);
	if (UVerticalBoxSlot* S = Row.Root->AddChildToVerticalBox(BarSize))
	{
		S->SetPadding(FMargin(0.f, 3.f, 0.f, 0.f));
	}
	UOverlay* Bar = Tree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *(P + TEXT("_Bar")));
	BarSize->SetContent(Bar);

	// 0: the track
	UBorder* Track = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), *(P + TEXT("_Track")));
	Track->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::TrackFill, RYStyle::GlassRim, 4.f, 1.f));
	FillOverlay(Bar, Track, FMargin(0.f, 2.f));

	// 1: the sweet zone band
	Row.ZoneBox = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *(P + TEXT("_Zone")));
	FillOverlay(Bar, Row.ZoneBox, FMargin(0.f, 2.f));
	Row.ZoneLead = AddFill(Row.ZoneBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *(P + TEXT("_ZoneLead"))), 0.f);
	Row.ZoneBandBorder = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), *(P + TEXT("_ZoneBand")));
	Row.ZoneBandBorder->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::WithAlpha(RYStyle::Good, 0.24f), RYStyle::WithAlpha(RYStyle::Good, 0.70f), 3.f, 1.f));
	Row.ZoneBand = AddFill(Row.ZoneBox, Row.ZoneBandBorder, 0.f);
	Row.ZoneTail = AddFill(Row.ZoneBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *(P + TEXT("_ZoneTail"))), 1.f);
	Row.ZoneBox->SetVisibility(ESlateVisibility::Collapsed);

	// 2: the fill
	UHorizontalBox* FillBox = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *(P + TEXT("_FillBox")));
	FillOverlay(Bar, FillBox, FMargin(2.f, 4.f));
	Row.Fill = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), *(P + TEXT("_Fill")));
	Row.Fill->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor::White, FLinearColor::Transparent, 2.f, 0.f));
	Row.Fill->SetBrushColor(RYStyle::WithAlpha(RYStyle::Accent, 0.9f));
	Row.Fill->SetRenderTransformPivot(FVector2D(0.f, 0.5f));
	Row.Fill->SetRenderScale(FVector2D(0.f, 1.f));
	Row.FillSlot = AddFill(FillBox, Row.Fill, 1.f);
	Row.FillRest = AddFill(FillBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *(P + TEXT("_FillRest"))), 0.f);

	// 3: the marker at the current value, taller than the track
	UHorizontalBox* MarkBox = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *(P + TEXT("_MarkBox")));
	FillOverlay(Bar, MarkBox, FMargin(0.f));
	Row.MarkerLead = AddFill(MarkBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *(P + TEXT("_MarkLead"))), 0.f);
	USizeBox* MarkSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *(P + TEXT("_MarkSize")));
	MarkSize->SetWidthOverride(3.f);
	Row.Marker = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), *(P + TEXT("_Marker")));
	Row.Marker->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor::White, FLinearColor(0.f, 0.f, 0.f, 0.6f), 1.5f, 1.f));
	Row.Marker->SetBrushColor(RYStyle::TextMain);
	MarkSize->SetContent(Row.Marker);
	if (UHorizontalBoxSlot* S = MarkBox->AddChildToHorizontalBox(MarkSize))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Automatic));
		S->SetVerticalAlignment(VAlign_Fill);
	}
	Row.MarkerTail = AddFill(MarkBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *(P + TEXT("_MarkTail"))), 1.f);
}

void UWBP_TactileHud::BuildControlRow(int32 Index)
{
	UWidgetTree* Tree = WidgetTree;
	FRYTactileHudControlRow& Row = ControlRows[Index];
	const FString P = FString::Printf(TEXT("TactileHud_Ctrl%d"), Index);

	Row.Root = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *P);
	ControlBox->AddChildToWrapBox(Row.Root);
	Row.Root->SetVisibility(ESlateVisibility::Collapsed);

	USizeBox* CapSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *(P + TEXT("_CapSize")));
	CapSize->SetMinDesiredWidth(26.f);
	CapSize->SetHeightOverride(22.f);
	Row.CapBox = CapSize;
	Row.Cap = FRocketYardUIBuilder::MakeKeyCap(Tree, *(P + TEXT("_Cap")), TEXT(""), false);
	Row.Cap->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
	Row.CapText = Cast<UTextBlock>(Row.Cap->GetContent());
	CapSize->SetContent(Row.Cap);
	if (UHorizontalBoxSlot* S = Row.Root->AddChildToHorizontalBox(CapSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 7.f, 0.f));
	}

	Row.Action = FRocketYardUIBuilder::MakeText(Tree, *(P + TEXT("_Action")), TEXT(""), 14, RYStyle::TextMain);
	Row.Action->SetAutoWrapText(false);
	Row.Action->SetShadowOffset(FVector2D(0.f, 1.f));
	if (UHorizontalBoxSlot* S = Row.Root->AddChildToHorizontalBox(Row.Action))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
}

// ------------------------------------------------------------------ state

FText UWBP_TactileHud::FallbackTitle(const AActor* Station)
{
	if (!Station)
	{
		return FText::GetEmpty();
	}
	// "BP_ArmWrestleTable_C" -> "ARM WRESTLE TABLE"
	FString Name = Station->GetClass()->GetName();
	Name.RemoveFromStart(TEXT("BP_"));
	Name.RemoveFromEnd(TEXT("_C"));
	Name.RemoveFromEnd(TEXT("Base"));
	FString Out;
	for (int32 i = 0; i < Name.Len(); ++i)
	{
		const TCHAR C = Name[i];
		if (C == TCHAR('_'))
		{
			Out.AppendChar(TCHAR(' '));
			continue;
		}
		if (i > 0 && FChar::IsUpper(C) && !FChar::IsUpper(Name[i - 1]) && Name[i - 1] != TCHAR('_'))
		{
			Out.AppendChar(TCHAR(' '));
		}
		Out.AppendChar(C);
	}
	return FText::FromString(Out.ToUpper());
}

void UWBP_TactileHud::ParseHint(const FText& Hint)
{
	const FString& H = Hint.ToString();
	// a parse always leaves at least one control, so an empty list means "not parsed yet"
	if (HintControls.Num() > 0 && H.Equals(LastHint, ESearchCase::CaseSensitive))
	{
		return;
	}
	LastHint = H;
	HintControls.Reset();
	HintLead = FText::GetEmpty();

	// "[LMB] Sik  [E] Birak" -> key caps; text before the first bracket becomes the subtitle
	int32 ParsePos = 0;
	bool bAny = false;
	while (ParsePos < H.Len())
	{
		const int32 Open = H.Find(TEXT("["), ESearchCase::CaseSensitive, ESearchDir::FromStart, ParsePos);
		if (Open == INDEX_NONE)
		{
			break;
		}
		const int32 Close = H.Find(TEXT("]"), ESearchCase::CaseSensitive, ESearchDir::FromStart, Open + 1);
		if (Close == INDEX_NONE)
		{
			break;
		}
		if (!bAny && Open > 0)
		{
			FString Lead = H.Left(Open).TrimStartAndEnd();
			while (Lead.RemoveFromEnd(TEXT("|")) || Lead.RemoveFromEnd(TEXT(":")))
			{
				Lead.TrimStartAndEndInline();
			}
			HintLead = FText::FromString(Lead);
		}
		const int32 Next = H.Find(TEXT("["), ESearchCase::CaseSensitive, ESearchDir::FromStart, Close + 1);
		const int32 End = Next == INDEX_NONE ? H.Len() : Next;
		const FString Key = H.Mid(Open + 1, Close - Open - 1).TrimStartAndEnd();
		// "[A] foo | [B] bar": the separators between controls are not part of the action
		FString Action = H.Mid(Close + 1, End - Close - 1).TrimStartAndEnd();
		while (Action.RemoveFromEnd(TEXT("|")) || Action.RemoveFromStart(TEXT("|")) || Action.RemoveFromEnd(TEXT(",")))
		{
			Action.TrimStartAndEndInline();
		}
		HintControls.Emplace(FText::FromString(Key), FText::FromString(Action));
		bAny = true;
		ParsePos = End;
	}
	if (!bAny)
	{
		if (!H.IsEmpty())
		{
			HintControls.Emplace(FText::GetEmpty(), Hint);
		}
		HintControls.Emplace(FText::FromString(TEXT("E")), FText::FromString(TEXT("Birak")));
	}
}

bool UWBP_TactileHud::PollState()
{
	ResetState(PolledState);
	++PollCount;

	APlayerController* PC = GetOwningPlayer();
	ACH_Prisoner* P = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!P || !P->IsLocallyControlled())
	{
		LastStation.Reset();
		return false;
	}

	URYTactileComponent* Tactile = P->GetTactileComponent();
	AActor* Station = Tactile ? Tactile->GetActiveStation() : nullptr;
	IRYTactileStation* TS = IsValid(Station) ? Cast<IRYTactileStation>(Station) : nullptr;
	if (TS)
	{
		if (LastStation.Get() != Station)
		{
			LastStation = Station;
			CachedFallbackTitle = FallbackTitle(Station);
		}
		if (ShownSource != TEXT("station"))
		{
			ShownSource = TEXT("station");
		}
		if (TS->TactileHudState(P, PolledState))
		{
			bShownFallback = false;
			if (PolledState.Title.IsEmpty())
			{
				PolledState.Title = CachedFallbackTitle;
			}
			if (PolledState.Controls.Num() == 0)
			{
				ParseHint(TS->TactileHint());
				PolledState.Controls.Append(HintControls);
			}
			return true;
		}
		// No HUD state: the station's name and its one-line hint as key caps
		bShownFallback = true;
		ParseHint(TS->TactileHint());
		PolledState.Title = CachedFallbackTitle;
		PolledState.Subtitle = HintLead;
		PolledState.Controls.Append(HintControls);
		return true;
	}
	LastStation.Reset();

	if (const UCOMP_PrisonerTools* Tools = P->GetToolsComponent())
	{
		if (Tools->GetToolHudState(PolledState))
		{
			bShownFallback = false;
			if (ShownSource != TEXT("tool"))
			{
				ShownSource = TEXT("tool");
			}
			return true;
		}
	}
	if (!ShownSource.IsEmpty())
	{
		ShownSource.Reset();
	}
	return false;
}

void UWBP_TactileHud::ApplyState()
{
	const FRYTactileHudState& S = PolledState;

	// placement: bottom centre (default) or at the right edge, a little below the middle (only set when it changes)
	if ((S.bPanelAside != bPanelAsideApplied || (S.bPanelAside && S.AsideHeight != AsideHeightApplied)) && PanelRoot)
	{
		if (UCanvasPanelSlot* CS = Cast<UCanvasPanelSlot>(PanelRoot->Slot))
		{
			bPanelAsideApplied = S.bPanelAside;
			AsideHeightApplied = S.AsideHeight;
			CS->SetAnchors(bPanelAsideApplied ? FAnchors(1.f, S.AsideHeight, 1.f, S.AsideHeight) : FAnchors(0.5f, 1.f, 0.5f, 1.f));
			CS->SetAlignment(bPanelAsideApplied ? FVector2D(1.f, 0.5f) : FVector2D(0.5f, 1.f));
			CS->SetPosition(bPanelAsideApplied ? FVector2D(-24.f, 0.f) : FVector2D(0.f, -PanelBottomOffset));
		}
	}

	// G-120: a thin line has no title, only the status and the controls
	if (S.bThin != bThinApplied)
	{
		bThinApplied = S.bThin;
		if (USizeBox* Size = Cast<USizeBox>(PanelRoot))
		{
			Size->SetWidthOverride(bThinApplied ? ThinWidth : PanelWidth);
		}
		SetShown(Strip, !bThinApplied);
		SetShown(TitleText, !bThinApplied);
	}

	// title in caps (only re-cased when it changes)
	const FString& RawTitle = S.Title.ToString();
	if (!RawTitle.Equals(LastTitleRaw, ESearchCase::CaseSensitive))
	{
		LastTitleRaw = RawTitle;
		TitleText->SetText(FText::FromString(RawTitle.ToUpper()));
	}

	SetTextIfChanged(SubtitleText, S.Subtitle);
	SetShown(SubtitleText, !S.Subtitle.IsEmpty());
	SetTextIfChanged(ProgressText, S.ProgressText);
	SetShown(ProgressText, !S.ProgressText.IsEmpty());

	ProgressTarget = S.Progress < 0.f ? -1.f : FMath::Clamp(S.Progress, 0.f, 1.f);
	SetShown(ProgressRow, ProgressTarget >= 0.f);

	ShownMeters = FMath::Min(S.Meters.Num(), MaxMeters);
	for (int32 i = 0; i < MaxMeters; ++i)
	{
		FRYTactileHudMeterRow& Row = MeterRows[i];
		SetShown(Row.Root, i < ShownMeters);
		if (i < ShownMeters)
		{
			ApplyMeter(Row, S.Meters[i]);
		}
	}

	// status: pops when the text changes, coloured by tone
	if (!StatusText->GetText().ToString().Equals(S.Status.ToString(), ESearchCase::CaseSensitive))
	{
		StatusText->SetText(S.Status);
		if (!S.Status.IsEmpty())
		{
			StatusPop = 0.f;
			bPopDone = false;
		}
	}
	SetShown(StatusRow, !S.Status.IsEmpty());
	if (!bStatusToneSet || StatusTone != S.StatusTone)
	{
		bStatusToneSet = true;
		StatusTone = S.StatusTone;
		StatusText->SetColorAndOpacity(FSlateColor(ToneColor(StatusTone, false)));
		StatusDot->SetBrushColor(ToneColor(StatusTone, true));
	}
	StripTarget = ToneColor(S.StatusTone, true);

	ShownControls = FMath::Min(S.Controls.Num(), MaxControls);
	for (int32 i = 0; i < MaxControls; ++i)
	{
		FRYTactileHudControlRow& Row = ControlRows[i];
		SetShown(Row.Root, i < ShownControls);
		if (i < ShownControls)
		{
			ApplyControl(Row, S.Controls[i]);
		}
	}
	SetShown(Divider, ShownControls > 0 && !S.bThin);
	SetShown(ControlBox, ShownControls > 0);
}

void UWBP_TactileHud::ApplyMeter(FRYTactileHudMeterRow& Row, const FRYTactileHudMeter& M)
{
	SetTextIfChanged(Row.Label, M.Label);
	Row.Target = FMath::Clamp(M.Value, 0.f, 1.f);
	if (Row.Shown < 0.f)
	{
		Row.Shown = Row.Target;
	}
	if (M.ValueText.IsEmpty())
	{
		const int32 Pct = FMath::RoundToInt(Row.Target * 100.f);
		if (Pct != Row.Pct)
		{
			Row.Pct = Pct;
			Row.Value->SetText(FText::FromString(FString::Printf(TEXT("%d%%"), Pct)));
		}
	}
	else
	{
		Row.Pct = -1;
		SetTextIfChanged(Row.Value, M.ValueText);
	}

	const bool bZone = !(M.ZoneMin < 0.f && M.ZoneMax < 0.f);
	SetShown(Row.ZoneBox, bZone);
	if (bZone && (!FMath::IsNearlyEqual(Row.ZoneMin, M.ZoneMin, 0.001f) || !FMath::IsNearlyEqual(Row.ZoneMax, M.ZoneMax, 0.001f)))
	{
		Row.ZoneMin = M.ZoneMin;
		Row.ZoneMax = M.ZoneMax;
		const float Lo = FMath::Clamp(FMath::Min(M.ZoneMin, M.ZoneMax), 0.f, 1.f);
		const float Hi = FMath::Clamp(FMath::Max(M.ZoneMin, M.ZoneMax), 0.f, 1.f);
		SetFillWeight(Row.ZoneLead, Lo);
		SetFillWeight(Row.ZoneBand, Hi - Lo);
		SetFillWeight(Row.ZoneTail, 1.f - Hi);
	}

	if (!Row.bToneSet || Row.Tone != M.Tone)
	{
		Row.bToneSet = true;
		Row.Tone = M.Tone;
		Row.Fill->SetBrushColor(RYStyle::WithAlpha(ToneColor(M.Tone, true), 0.92f));
		Row.Value->SetColorAndOpacity(FSlateColor(M.Tone == ERYTactileHudTone::Neutral ? RYStyle::TextMain : ToneColor(M.Tone, true)));
	}

	// the band lights up while the value sits in it
	const bool bInZone = bZone && Row.Target >= FMath::Min(M.ZoneMin, M.ZoneMax) && Row.Target <= FMath::Max(M.ZoneMin, M.ZoneMax);
	if (bInZone != Row.bInZone)
	{
		Row.bInZone = bInZone;
		Row.ZoneBandBorder->SetBrushColor(bInZone ? FLinearColor(1.6f, 1.6f, 1.6f, 1.f) : FLinearColor::White);
		Row.Marker->SetBrushColor(bInZone ? RYStyle::Good : RYStyle::TextMain);
	}
}

void UWBP_TactileHud::ApplyControl(FRYTactileHudControlRow& Row, const FRYTactileHudControl& C)
{
	SetShown(Row.CapBox, !C.Key.IsEmpty());
	SetTextIfChanged(Row.CapText, C.Key);
	SetTextIfChanged(Row.Action, C.Action);
	if (!Row.bLitSet || Row.bLit != C.bHighlight)
	{
		Row.bLitSet = true;
		Row.bLit = C.bHighlight;
		FRocketYardUIBuilder::SetKeyCapLit(Row.Cap, Row.bLit);
		Row.Cap->SetRenderScale(FVector2D(1.f, 1.f));
		Row.Action->SetColorAndOpacity(FSlateColor(Row.bLit ? RYStyle::Warn : RYStyle::TextMain));
	}
}

// ------------------------------------------------------------------ tick

void UWBP_TactileHud::SetMeterShown(FRYTactileHudMeterRow& Row, float V)
{
	// render transforms only (scale / translation): a gliding bar costs no layout pass
	Row.Applied = V;
	Row.Fill->SetRenderScale(FVector2D(V, 1.f));
	float BarWidth = Row.Root ? Row.Root->GetCachedGeometry().GetLocalSize().X : 0.f;
	if (BarWidth < 10.f)
	{
		BarWidth = PanelWidth - 40.f; // the body's padding; before the first layout
	}
	Row.Marker->SetRenderTranslation(FVector2D(V * (BarWidth - 3.f), 0.f));
}

void UWBP_TactileHud::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (!PanelRoot)
	{
		return;
	}
	Time += InDeltaTime;

	// read the state a few times a second, and at once when the station changes
	PollTimer -= InDeltaTime;
	const APlayerController* PC = GetOwningPlayer();
	const ACH_Prisoner* P = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	const URYTactileComponent* Tactile = P ? P->GetTactileComponent() : nullptr;
	const AActor* Station = Tactile ? Tactile->GetActiveStation() : nullptr;
	if (PollTimer <= 0.f || Station != LastStation.Get())
	{
		// idle: a slower read (a station change still wakes it at once)
		PollTimer = bWantVisible ? PollInterval : PollInterval * 3.f;
		const bool bWasVisible = bWantVisible;
		bWantVisible = PollState();
		if (bWantVisible)
		{
			const bool bNewSession = !bWasVisible || ShowAlpha <= 0.f;
			if (bNewSession)
			{
				// a new session: no bars sliding in from the last one
				for (FRYTactileHudMeterRow& Row : MeterRows)
				{
					Row.Shown = -1.f;
				}
				ProgressShown = -1.f;
			}
			ApplyState();
			if (bNewSession)
			{
				// and the strip, progress line and rim start in this session's tone (no glide from the last one)
				PaintTone(StripTarget);
			}
		}
	}

	MovePointer(Station);
	Animate(InDeltaTime);
}

void UWBP_TactileHud::MovePointer(const AActor* Station)
{
	const IRYTactileStation* TS = IsValid(Station) ? Cast<IRYTactileStation>(Station) : nullptr;
	const APlayerController* PC = GetOwningPlayer();
	FVector At;
	FVector2D Pixel = FVector2D::ZeroVector;
	int32 X = 0, Y = 0;
	bool bShow = TS && PC && TS->TactilePointer(At) && PC->ProjectWorldLocationToScreen(At, Pixel, true);
	if (bShow)
	{
		PC->GetViewportSize(X, Y);
		bShow = X > 0 && Y > 0;
	}
	SetShown(PointerDot, bShow);
	if (UCanvasPanelSlot* S = bShow ? Cast<UCanvasPanelSlot>(PointerDot->Slot) : nullptr)
	{
		const FVector2D Part(Pixel.X / X, Pixel.Y / Y);
		S->SetAnchors(FAnchors(Part.X, Part.Y, Part.X, Part.Y));
	}
}

void UWBP_TactileHud::ShowForShot(const FRYTactileHudState& State)
{
	PolledState = State;
	bWantVisible = true;
	PollTimer = 60.f;
	ApplyState();
	PaintTone(StripTarget);
	Animate(1.f);
}

void UWBP_TactileHud::PaintTone(const FLinearColor& Color)
{
	StripShown = Color;
	Strip->SetBrushColor(Color);
	ProgressFill->SetBrushColor(Color);
}

void UWBP_TactileHud::Animate(float Dt)
{
	// fade and slide in / out
	const float OldAlpha = ShowAlpha;
	ShowAlpha = FMath::Clamp(ShowAlpha + (bWantVisible ? Dt : -Dt) / FadeSeconds, 0.f, 1.f);
	SetShown(PanelRoot, ShowAlpha > 0.f);
	if (ShowAlpha != OldAlpha)
	{
		const float E = EaseOut(ShowAlpha);
		PanelRoot->SetRenderOpacity(E);
		PanelRoot->SetRenderTranslation(FVector2D(0.f, (1.f - E) * SlidePixels));
	}
	if (ShowAlpha <= 0.f)
	{
		return;
	}

	// bars glide to their values
	for (int32 i = 0; i < ShownMeters; ++i)
	{
		FRYTactileHudMeterRow& Row = MeterRows[i];
		Row.Shown = Row.Shown < 0.f ? Row.Target : FMath::FInterpTo(Row.Shown, Row.Target, Dt, BarInterpSpeed);
		if (FMath::Abs(Row.Shown - Row.Applied) > 0.0008f)
		{
			SetMeterShown(Row, Row.Shown);
		}
	}
	if (ProgressTarget >= 0.f)
	{
		ProgressShown = ProgressShown < 0.f ? ProgressTarget : FMath::FInterpTo(ProgressShown, ProgressTarget, Dt, BarInterpSpeed * 0.6f);
		if (FMath::Abs(ProgressShown - ProgressApplied) > 0.0008f)
		{
			ProgressApplied = ProgressShown;
			ProgressFill->SetRenderScale(FVector2D(ProgressShown, 1.f));
		}
	}

	// the strip and progress line take the station's tone
	if (!StripShown.Equals(StripTarget, 0.002f))
	{
		PaintTone(FMath::Lerp(StripShown, StripTarget, FMath::Clamp(Dt * 10.f, 0.f, 1.f)));
	}

	// the status line pops when it changes
	if (!bPopDone)
	{
		StatusPop = FMath::Min(StatusPop + Dt / PopSeconds, 1.f);
		const float E = EaseOut(StatusPop);
		const float Scale = 1.f + 0.16f * (1.f - E);
		StatusText->SetRenderScale(FVector2D(Scale, Scale));
		StatusText->SetRenderOpacity(0.35f + 0.65f * E);
		StatusDot->SetRenderScale(FVector2D(1.f + 0.6f * (1.f - E), 1.f + 0.6f * (1.f - E)));
		bPopDone = StatusPop >= 1.f;
	}

	// the control to use now glows
	const float Glow = 0.5f + 0.5f * FMath::Sin(Time * 6.5f);
	for (int32 i = 0; i < ShownControls; ++i)
	{
		FRYTactileHudControlRow& Row = ControlRows[i];
		if (Row.bLit)
		{
			const float B = 0.72f + 0.28f * Glow;
			Row.Cap->SetBrushColor(FLinearColor(B, B, B, 1.f));
			Row.Cap->SetRenderScale(FVector2D(1.f + 0.06f * Glow, 1.f + 0.06f * Glow));
		}
	}
}

// ------------------------------------------------------------------ test getters

FString UWBP_TactileHud::GetShownTitle() const
{
	return TitleText ? TitleText->GetText().ToString() : FString();
}

FString UWBP_TactileHud::GetShownSubtitle() const
{
	return SubtitleText ? SubtitleText->GetText().ToString() : FString();
}

FString UWBP_TactileHud::GetShownStatus() const
{
	return StatusText ? StatusText->GetText().ToString() : FString();
}

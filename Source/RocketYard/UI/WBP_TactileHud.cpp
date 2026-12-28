#include "UI/WBP_TactileHud.h"
#include "Core/RYKeys.h"
#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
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
#include "UI/RYKit.h"
#include "UI/RYScrapStyle.h"

namespace
{
	constexpr float PanelWidth = 470.f;
	constexpr float ThinWidth = 440.f; // G-120: one line of controls; it grows with them
	constexpr float ThinLine = 900.f;  // G-168: that long before its controls break into a second line
	constexpr float PanelSide = 30.f;  // from the torn edge to what is written
	constexpr float MarkerWidth = 6.f;
	constexpr float PointerSize = 15.f; // G-128
	constexpr float PanelBottomOffset = 150.f; // above the hotbar (bottom centre, 36 px up, ~95 px tall)
	constexpr float EdgeLineWidth = 1000.f;    // G-174: a line at the lower edge never breaks before that
	constexpr float StripHeight = 38.f;        // G-231: the strip on the edge, for work that needs the whole picture
	// G-220: the signs of the rod and the net: where on the screen (left of the reel), how large
	const FVector2D SignPlace(0.545, 0.56);
	const FVector2D SignMouseSize(50.0, 65.0);
	const FVector2D SignArrowSize(92.0, 48.0);
	constexpr float SignRingSize = 104.f;
	const FVector2D SignArrowAway(72.0, 66.0); // from the middle of the mouse
	constexpr double SignBeside = 66.0;        // G-223: from the middle of a ring round a thing to the word and the mouse left of it
	constexpr float FadeSeconds = 0.18f;
	constexpr float SlidePixels = 22.f;
	constexpr float PopSeconds = 0.28f;
	constexpr float BarInterpSpeed = 14.f;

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
		S.TallyDone = 0;
		S.TallyOf = 0;
		S.bPanelAside = false;
		S.AsideHeight = 0.6f;
		S.bThin = false;
		S.bEdgeStrip = false;
		S.BottomOffset = -1.f;
		S.StatusTail = FText::GetEmpty();
		S.Info = FRYTactileHudControl();
		S.Tag = FText::GetEmpty();
		S.TagTone = ERYTactileHudTone::Neutral;
		S.bSigns = false;
		S.MouseSign = ERYMouseSign::None;
		S.HintArrow = FVector2D::ZeroVector;
		S.SignRing = -1.f;
		S.bSignNow = false;
		S.SignWord = FText::GetEmpty();
		S.SignTone = ERYTactileHudTone::Neutral;
		S.bSignAt = false;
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

	// the card, and over its upper edge what is stuck on it: the name on tape, or the news of a thin line
	UOverlay* Pile = Tree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("TactileHud_Pile"));
	SizeBox->SetContent(Pile);
	Panel = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_Panel"));
	Panel->SetBrush(RYScrap::Card());
	Panel->SetPadding(FMargin(PanelSide, 34.f, PanelSide, 22.f));
	FillOverlay(Pile, Panel, FMargin(0.f));

	TitleTape = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_TitleTape"));
	TitleTape->SetBrush(RYScrap::Tape());
	TitleTape->SetPadding(FMargin(24.f, 5.f, 26.f, 8.f));
	TitleTape->SetRenderTransformPivot(FVector2D(0.f, 0.5f));
	TitleTape->SetRenderTransformAngle(-1.6f);
	TitleTape->SetRenderTranslation(FVector2D(16.f, -13.f));
	if (UOverlaySlot* S = Pile->AddChildToOverlay(TitleTape))
	{
		S->SetHorizontalAlignment(HAlign_Left);
		S->SetVerticalAlignment(VAlign_Top);
	}
	TitleText = RYScrap::Text(Tree, TEXT("TactileHud_Title"), 17, RYScrap::Ink, true);
	TitleTape->SetContent(TitleText);

	UTextBlock* NewsText = nullptr;
	ThinNews = RYScrap::PaintedLine(Tree, TEXT("TactileHud_ThinNews"), 20, &NewsText);
	ThinNewsText = NewsText;
	ThinNews->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
	ThinNews->SetRenderTranslation(FVector2D(0.f, -20.f));
	ThinNews->SetVisibility(ESlateVisibility::Collapsed);
	if (UOverlaySlot* S = Pile->AddChildToOverlay(ThinNews))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Top);
	}

	UVerticalBox* Body = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("TactileHud_Body"));
	Panel->SetContent(Body);

	// what to do, and the short progress text on the right
	UHorizontalBox* Header = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("TactileHud_Header"));
	Body->AddChildToVerticalBox(Header);
	SubtitleText = RYScrap::Text(Tree, TEXT("TactileHud_Subtitle"), 17, RYScrap::PenDim);
	SubtitleText->SetAutoWrapText(true);
	if (UHorizontalBoxSlot* S = Header->AddChildToHorizontalBox(SubtitleText))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}
	ProgressText = RYScrap::Text(Tree, TEXT("TactileHud_ProgressText"), 15, RYScrap::Pen, true);
	ProgressText->SetJustification(ETextJustify::Right);
	if (UHorizontalBoxSlot* S = Header->AddChildToHorizontalBox(ProgressText))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(12.f, 0.f, 0.f, 0.f));
	}

	// how much is done: marks where it can be counted, else a stroke of paint in a pencilled box
	Tally.Build(Tree, TEXT("TactileHud_Tally"), 34.f, RYScrap::Pen);
	if (UVerticalBoxSlot* S = Body->AddChildToVerticalBox(Tally.Root))
	{
		S->SetPadding(FMargin(0.f, 4.f, 0.f, 0.f));
		S->SetHorizontalAlignment(HAlign_Left);
	}
	USizeBox* ProgSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TactileHud_ProgressSize"));
	ProgSize->SetHeightOverride(16.f);
	ProgressRow = ProgSize;
	if (UVerticalBoxSlot* S = Body->AddChildToVerticalBox(ProgSize))
	{
		S->SetPadding(FMargin(0.f, 7.f, 0.f, 2.f));
	}
	UOverlay* ProgBar = Tree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("TactileHud_ProgressBar"));
	ProgSize->SetContent(ProgBar);
	UBorder* ProgTrack = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_ProgressTrack"));
	ProgTrack->SetBrush(RYScrap::Groove());
	FillOverlay(ProgBar, ProgTrack, FMargin(0.f));
	UHorizontalBox* ProgBox = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("TactileHud_ProgressBox"));
	FillOverlay(ProgBar, ProgBox, FMargin(0.f, 1.f));
	ProgressFill = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_ProgressFill"));
	ProgressFill->SetBrush(RYScrap::Paint());
	ProgressFill->SetBrushColor(RYScrap::TonePaint(ERYTactileHudTone::Neutral));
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

	// the news, on a dab of paint in its tone
	UTextBlock* Line = nullptr;
	StatusPaint = RYScrap::PaintedLine(Tree, TEXT("TactileHud_Status"), 20, &Line);
	StatusText = Line;
	StatusText->SetAutoWrapText(true);
	StatusPaint->SetRenderTransformPivot(FVector2D(0.f, 0.5f));
	if (UVerticalBoxSlot* S = Body->AddChildToVerticalBox(StatusPaint))
	{
		S->SetPadding(FMargin(-10.f, 8.f, 0.f, 0.f));
		S->SetHorizontalAlignment(HAlign_Left);
	}

	ControlBox = Tree->ConstructWidget<UWrapBox>(UWrapBox::StaticClass(), TEXT("TactileHud_Controls"));
	ControlBox->SetInnerSlotPadding(FVector2D(18.f, 5.f));
	ControlSlot = Body->AddChildToVerticalBox(ControlBox);
	ControlRows.SetNum(MaxControls);
	for (int32 i = 0; i < MaxControls; ++i)
	{
		BuildControlRow(i);
	}
	BuildInfoRow();
	BuildTag();
	BuildSigns();
	BuildStrip();
}

void UWBP_TactileHud::BuildMeterRow(int32 Index)
{
	UWidgetTree* Tree = WidgetTree;
	FRYTactileHudMeterRow& Row = MeterRows[Index];
	const FString P = FString::Printf(TEXT("TactileHud_Meter%d"), Index);

	Row.Root = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), *P);
	if (UVerticalBoxSlot* S = MeterBox->AddChildToVerticalBox(Row.Root))
	{
		S->SetPadding(FMargin(0.f, 6.f, 0.f, 0.f));
	}
	Row.Root->SetVisibility(ESlateVisibility::Collapsed);

	UHorizontalBox* Head = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *(P + TEXT("_Head")));
	Row.Root->AddChildToVerticalBox(Head);
	Row.Label = RYScrap::Text(Tree, *(P + TEXT("_Label")), 16, RYScrap::PenDim);
	if (UHorizontalBoxSlot* S = Head->AddChildToHorizontalBox(Row.Label))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Bottom);
	}
	Row.Value = RYScrap::Text(Tree, *(P + TEXT("_Value")), 16, RYScrap::Pen);
	Row.Value->SetJustification(ETextJustify::Right);
	if (UHorizontalBoxSlot* S = Head->AddChildToHorizontalBox(Row.Value))
	{
		S->SetVerticalAlignment(VAlign_Bottom);
		S->SetPadding(FMargin(10.f, 0.f, 0.f, 0.f));
	}

	USizeBox* BarSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *(P + TEXT("_BarSize")));
	BarSize->SetHeightOverride(20.f);
	if (UVerticalBoxSlot* S = Row.Root->AddChildToVerticalBox(BarSize))
	{
		S->SetPadding(FMargin(0.f, 2.f, 0.f, 0.f));
	}
	UOverlay* Bar = Tree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *(P + TEXT("_Bar")));
	BarSize->SetContent(Bar);

	// 0: the pencilled box
	UBorder* Track = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), *(P + TEXT("_Track")));
	Track->SetBrush(RYScrap::Groove());
	FillOverlay(Bar, Track, FMargin(0.f, 1.f));

	// 1: the good part, dabbed green
	Row.ZoneBox = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *(P + TEXT("_Zone")));
	FillOverlay(Bar, Row.ZoneBox, FMargin(0.f, 2.f));
	Row.ZoneLead = AddFill(Row.ZoneBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *(P + TEXT("_ZoneLead"))), 0.f);
	Row.ZoneBandBorder = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), *(P + TEXT("_ZoneBand")));
	Row.ZoneBandBorder->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor::White, RYScrap::Ink, 1.f, 1.5f));
	Row.ZoneBandBorder->SetBrushColor(RYScrap::Green.CopyWithNewOpacity(0.55f));
	Row.ZoneBand = AddFill(Row.ZoneBox, Row.ZoneBandBorder, 0.f);
	Row.ZoneTail = AddFill(Row.ZoneBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *(P + TEXT("_ZoneTail"))), 1.f);
	Row.ZoneBox->SetVisibility(ESlateVisibility::Collapsed);

	// 2: the fill
	UHorizontalBox* FillBox = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *(P + TEXT("_FillBox")));
	FillOverlay(Bar, FillBox, FMargin(0.f, 4.f));
	Row.Fill = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), *(P + TEXT("_Fill")));
	Row.Fill->SetBrush(RYScrap::Paint());
	Row.Fill->SetBrushColor(RYScrap::TonePaint(ERYTactileHudTone::Neutral));
	Row.Fill->SetRenderTransformPivot(FVector2D(0.f, 0.5f));
	Row.Fill->SetRenderScale(FVector2D(0.f, 1.f));
	Row.FillSlot = AddFill(FillBox, Row.Fill, 1.f);
	Row.FillRest = AddFill(FillBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *(P + TEXT("_FillRest"))), 0.f);

	// 3: the marker at the current value, taller than the box
	UHorizontalBox* MarkBox = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *(P + TEXT("_MarkBox")));
	FillOverlay(Bar, MarkBox, FMargin(0.f));
	Row.MarkerLead = AddFill(MarkBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *(P + TEXT("_MarkLead"))), 0.f);
	USizeBox* MarkSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *(P + TEXT("_MarkSize")));
	MarkSize->SetWidthOverride(MarkerWidth);
	Row.Marker = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), *(P + TEXT("_Marker")));
	Row.Marker->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor::White, RYScrap::Ink, 1.5f, 1.5f));
	Row.Marker->SetBrushColor(RYScrap::Yellow);
	MarkSize->SetContent(Row.Marker);
	if (UHorizontalBoxSlot* S = MarkBox->AddChildToHorizontalBox(MarkSize))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Automatic));
		S->SetVerticalAlignment(VAlign_Fill);
	}
	Row.MarkerTail = AddFill(MarkBox, Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *(P + TEXT("_MarkTail"))), 1.f);
}

void UWBP_TactileHud::MakeKeyRow(FRYTactileHudControlRow& Row, const FString& Name, const FVector2D& Cap, int32 KeySize, int32 TextSize)
{
	UWidgetTree* Tree = WidgetTree;
	Row.Root = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *Name);
	Row.Root->SetVisibility(ESlateVisibility::Collapsed);

	USizeBox* CapSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *(Name + TEXT("_CapSize")));
	CapSize->SetMinDesiredWidth(Cap.X);
	CapSize->SetHeightOverride(Cap.Y);
	Row.CapBox = CapSize;
	Row.Cap = RYScrap::KeyTag(Tree, *(Name + TEXT("_Cap")), FString(), KeySize);
	Row.CapText = Cast<UTextBlock>(Row.Cap->GetContent());
	Row.Cap->SetPadding(FMargin(KeySize * 0.95f, 0.f, KeySize * 0.95f, KeySize * 0.12f)); // the row says how high it is
	Row.Cap->SetVerticalAlignment(VAlign_Center);
	CapSize->SetContent(Row.Cap);
	if (UHorizontalBoxSlot* S = Row.Root->AddChildToHorizontalBox(CapSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 7.f, 0.f));
	}

	Row.Action = RYScrap::Text(Tree, *(Name + TEXT("_Action")), TextSize, RYScrap::Pen);
	if (UHorizontalBoxSlot* S = Row.Root->AddChildToHorizontalBox(Row.Action))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
}

void UWBP_TactileHud::BuildControlRow(int32 Index)
{
	FRYTactileHudControlRow& Row = ControlRows[Index];
	MakeKeyRow(Row, FString::Printf(TEXT("TactileHud_Ctrl%d"), Index), FVector2D(34.0, 30.0), 13, 18);
	ControlBox->AddChildToWrapBox(Row.Root);
}

void UWBP_TactileHud::BuildStrip()
{
	UWidgetTree* Tree = WidgetTree;
	USizeBox* Size = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TactileHud_Strip"));
	Size->SetHeightOverride(StripHeight);
	Size->SetVisibility(ESlateVisibility::Collapsed);
	StripRoot = Size;
	if (UCanvasPanelSlot* S = RootCanvas->AddChildToCanvas(Size))
	{
		S->SetAnchors(FAnchors(0.5f, 1.f, 0.5f, 1.f));
		S->SetAlignment(FVector2D(0.5f, 1.f));
		S->SetPosition(FVector2D::ZeroVector);
		S->SetAutoSize(true);
	}
	UBorder* Card = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_StripCard"));
	Card->SetBrush(RYScrap::CardStrip());
	Card->SetPadding(FMargin(26.f, 0.f));
	Card->SetVerticalAlignment(VAlign_Center);
	Size->SetContent(Card);
	UHorizontalBox* Line = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("TactileHud_StripLine"));
	Card->SetContent(Line);
	auto Add = [Line](UWidget* W, float Right)
	{
		if (UHorizontalBoxSlot* S = Line->AddChildToHorizontalBox(W))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, Right, 0.f));
		}
	};
	StripTally.Build(Tree, TEXT("TactileHud_StripTally"), 24.f, RYScrap::Pen);
	Add(StripTally.Root, 14.f);
	UTextBlock* News = nullptr;
	StripNews = RYScrap::PaintedLine(Tree, TEXT("TactileHud_StripNews"), 15, &News);
	StripNews->SetPadding(FMargin(16.f, 1.f, 18.f, 3.f));
	StripNews->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
	StripNewsText = News;
	Add(StripNews, 18.f);
	StripRows.SetNum(MaxControls);
	for (int32 i = 0; i < MaxControls; ++i)
	{
		MakeKeyRow(StripRows[i], FString::Printf(TEXT("TactileHud_StripKey%d"), i), FVector2D(28.0, 24.0), 11, 16);
		Add(StripRows[i].Root, i + 1 < MaxControls ? 16.f : 0.f);
	}
}

void UWBP_TactileHud::BuildInfoRow()
{
	UWidgetTree* Tree = WidgetTree;
	InfoRow.Root = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("TactileHud_Info"));
	if (UWrapBoxSlot* S = ControlBox->AddChildToWrapBox(InfoRow.Root))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	InfoRow.Root->SetVisibility(ESlateVisibility::Collapsed);
	InfoRow.Root->SetRenderOpacity(0.9f);

	USizeBox* CapSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TactileHud_Info_CapSize"));
	CapSize->SetMinDesiredWidth(26.f);
	CapSize->SetHeightOverride(22.f);
	InfoRow.CapBox = CapSize;
	InfoRow.Cap = RYScrap::KeyTag(Tree, TEXT("TactileHud_Info_Cap"), FString(), 10);
	InfoRow.CapText = Cast<UTextBlock>(InfoRow.Cap->GetContent());
	CapSize->SetContent(InfoRow.Cap);
	if (UHorizontalBoxSlot* S = InfoRow.Root->AddChildToHorizontalBox(CapSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 5.f, 0.f));
	}
	InfoRow.Action = RYScrap::Text(Tree, TEXT("TactileHud_Info_Action"), 14, RYScrap::PenDim);
	if (UHorizontalBoxSlot* S = InfoRow.Root->AddChildToHorizontalBox(InfoRow.Action))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
}

void UWBP_TactileHud::BuildTag()
{
	UWidgetTree* Tree = WidgetTree;
	TagTape = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TactileHud_Tag"));
	TagTape->SetBrush(RYScrap::Tape());
	TagTape->SetPadding(FMargin(20.f, 3.f, 22.f, 5.f));
	TagTape->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
	TagTape->SetRenderTransformAngle(-0.6f);
	TagText = RYScrap::Text(Tree, TEXT("TactileHud_TagText"), 15, RYScrap::Ink, true);
	TagTape->SetContent(TagText);
	if (UCanvasPanelSlot* S = RootCanvas->AddChildToCanvas(TagTape))
	{
		S->SetAlignment(FVector2D(0.5f, 1.f));
		S->SetAutoSize(true);
		S->SetZOrder(2); // under the pointer
	}
	TagTape->SetVisibility(ESlateVisibility::Collapsed);
}

void UWBP_TactileHud::BuildSigns()
{
	UWidgetTree* Tree = WidgetTree;
	SignRoot = Tree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("TactileHud_Signs"));
	if (UCanvasPanelSlot* S = RootCanvas->AddChildToCanvas(SignRoot))
	{
		S->SetAnchors(FAnchors(SignPlace.X, SignPlace.Y, SignPlace.X, SignPlace.Y));
		S->SetAlignment(FVector2D(0.5f, 0.5f));
		S->SetSize(FVector2D(900.f, 260.f));
	}
	SignRoot->SetVisibility(ESlateVisibility::Collapsed);
	auto Put = [this](UWidget* W, const FVector2D& Size, const FVector2D& At)
	{
		UCanvasPanelSlot* S = SignRoot->AddChildToCanvas(W);
		S->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		S->SetAlignment(FVector2D(0.5f, 0.5f));
		S->SetPosition(At);
		if (Size.IsZero())
		{
			S->SetAutoSize(true);
		}
		else
		{
			S->SetSize(Size);
		}
	};
	SignRing = Tree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("TactileHud_SignRing"));
	Put(SignRing, FVector2D(SignRingSize), FVector2D::ZeroVector);
	SignMouse = Tree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("TactileHud_SignMouse"));
	Put(SignMouse, SignMouseSize, FVector2D::ZeroVector);
	SignArrow = Tree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("TactileHud_SignArrow"));
	SignArrow->SetBrush(RYKit::Picture(TEXT("Arrow"), SignArrowSize));
	Put(SignArrow, SignArrowSize, FVector2D::ZeroVector);
	SignTape = RYKit::TapeLine(Tree, TEXT("TactileHud_SignWord"), FString(), 18, -1.f);
	SignText = Cast<UTextBlock>(SignTape->GetContent());
	Put(SignTape, FVector2D::ZeroVector, FVector2D(0.0, 74.0));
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
		HintControls.Emplace(FText::FromString(TEXT("E")), FText::FromString(TEXT("Bırak")));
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
	if (!Station && Tactile && bSignsApplied)
	{
		Station = Tactile->GetEndingStation(); // the sign says how it ended
	}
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
	bSignsApplied = S.bSigns;
	if (bSignsApplied)
	{
		ApplySigns(); // G-220: they are all there is
		return;
	}
	bStripApplied = S.bEdgeStrip;
	if (bStripApplied)
	{
		ApplyStrip();
		return;
	}

	// placement: bottom centre (default) or at the right edge, a little below the middle (only set when it changes)
	if ((S.bPanelAside != bPanelAsideApplied || (S.bPanelAside && S.AsideHeight != AsideHeightApplied) || S.BottomOffset != BottomOffsetApplied) && PanelRoot)
	{
		if (UCanvasPanelSlot* CS = Cast<UCanvasPanelSlot>(PanelRoot->Slot))
		{
			bPanelAsideApplied = S.bPanelAside;
			AsideHeightApplied = S.AsideHeight;
			BottomOffsetApplied = S.BottomOffset;
			CS->SetAnchors(bPanelAsideApplied ? FAnchors(1.f, S.AsideHeight, 1.f, S.AsideHeight) : FAnchors(0.5f, 1.f, 0.5f, 1.f));
			CS->SetAlignment(bPanelAsideApplied ? FVector2D(1.f, 0.5f) : FVector2D(0.5f, 1.f));
			CS->SetPosition(bPanelAsideApplied ? FVector2D(-24.f, 0.f) : FVector2D(0.f, -(S.BottomOffset >= 0.f ? S.BottomOffset : PanelBottomOffset)));
			// G-174: at the edge everything stands in one line, however wide the line was before
			const bool bOneLine = !bPanelAsideApplied && S.BottomOffset >= 0.f;
			ControlBox->SetWrapSize(bOneLine ? EdgeLineWidth : GetDefault<UWrapBox>()->GetWrapSize());
			ControlBox->SetExplicitWrapSize(bOneLine);
		}
	}

	// G-120: a thin line has no title, only the status and the controls
	if (S.bThin != bThinApplied)
	{
		bThinApplied = S.bThin;
		if (USizeBox* Size = Cast<USizeBox>(PanelRoot))
		{
			Size->ClearWidthOverride();
			Size->ClearMinDesiredWidth();
			if (bThinApplied)
			{
				Size->SetMinDesiredWidth(ThinWidth);
			}
			else
			{
				Size->SetWidthOverride(PanelWidth);
			}
		}
		Panel->SetBrush(bThinApplied ? RYScrap::CardStrip() : RYScrap::Card());
		Panel->SetPadding(bThinApplied ? FMargin(PanelSide, 24.f, PanelSide, 15.f) : FMargin(PanelSide, 34.f, PanelSide, 22.f));
		ControlSlot->SetHorizontalAlignment(bThinApplied ? HAlign_Center : HAlign_Fill);
		SetShown(TitleTape, !bThinApplied);
		if (!bThinApplied)
		{
			ControlBox->SetExplicitWrapSize(false);
		}
	}
	if (bThinApplied && !ControlBox->UseExplicitWrapSize())
	{
		// Left to itself a centred box stays as narrow as what it held last: after a single control the next six stood below each other
		ControlBox->SetWrapSize(ThinLine);
		ControlBox->SetExplicitWrapSize(true);
	}

	// title in caps (only re-cased when it changes)
	const FString& RawTitle = S.Title.ToString();
	if (!RawTitle.Equals(LastTitleRaw, ESearchCase::CaseSensitive))
	{
		LastTitleRaw = RawTitle;
		TitleText->SetText(FText::FromString(RYScrap::Upper(RawTitle)));
	}

	SetTextIfChanged(SubtitleText, S.Subtitle);
	SetShown(SubtitleText, !S.Subtitle.IsEmpty());
	SetTextIfChanged(ProgressText, S.ProgressText);
	SetShown(ProgressText, !S.ProgressText.IsEmpty());

	ProgressTarget = S.Progress < 0.f ? -1.f : FMath::Clamp(S.Progress, 0.f, 1.f);
	const bool bMarks = S.TallyOf > 0 && S.TallyOf <= FRYScrapTally::MaxMarks;
	SetShown(ProgressRow, ProgressTarget >= 0.f && !bMarks);
	SetShown(Tally.Root, bMarks, ESlateVisibility::SelfHitTestInvisible);
	if (bMarks && Tally.Set(S.TallyDone, S.TallyOf))
	{
		TallyPop = 0.f;
	}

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

	// status: pops when the text changes (not with the clock behind it), on paint of its tone; a thin line has it stuck over its edge
	const bool bNews = !LastStatus.Equals(S.Status.ToString(), ESearchCase::CaseSensitive);
	if (bNews || !LastTail.Equals(S.StatusTail.ToString(), ESearchCase::CaseSensitive))
	{
		LastStatus = S.Status.ToString();
		LastTail = S.StatusTail.ToString();
		const FText Line = LastTail.IsEmpty() ? S.Status : FText::FromString(LastStatus + TEXT("   ") + LastTail);
		StatusText->SetText(Line);
		ThinNewsText->SetText(Line);
		if (bNews && !S.Status.IsEmpty())
		{
			StatusPop = 0.f;
			bPopDone = false;
		}
	}
	SetShown(StatusPaint, !S.bThin && !S.Status.IsEmpty());
	SetShown(ThinNews, S.bThin && !S.Status.IsEmpty());
	if (!bStatusToneSet || StatusTone != S.StatusTone)
	{
		bStatusToneSet = true;
		StatusTone = S.StatusTone;
		RYScrap::PaintLine(StatusPaint, StatusTone);
		RYScrap::PaintLine(ThinNews, StatusTone);
	}
	StripTarget = RYScrap::TonePaint(S.StatusTone);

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
	SetShown(InfoRow.Root, !S.Info.Key.IsEmpty());
	if (!S.Info.Key.IsEmpty())
	{
		ApplyControl(InfoRow, S.Info);
	}
	SetTextIfChanged(TagText, S.Tag);
	if (TagTone != S.TagTone)
	{
		TagTone = S.TagTone;
		TagText->SetColorAndOpacity(FSlateColor(TagTone == ERYTactileHudTone::Good ? RYKit::InkGood : TagTone == ERYTactileHudTone::Bad ? RYKit::InkBad : RYScrap::Ink));
	}
	SetShown(ControlBox, ShownControls > 0 || !S.Info.Key.IsEmpty());
	const FMargin ControlPad(0.f, S.bThin && S.Subtitle.IsEmpty() && !bMarks ? 0.f : S.bThin ? 6.f : 12.f, 0.f, 0.f);
	if (ControlSlot->GetPadding() != ControlPad)
	{
		ControlSlot->SetPadding(ControlPad);
	}
}

void UWBP_TactileHud::ApplyStrip()
{
	const FRYTactileHudState& S = PolledState;
	const bool bMarks = S.TallyOf > 0 && S.TallyOf <= FRYScrapTally::MaxMarks;
	SetShown(StripTally.Root, bMarks, ESlateVisibility::SelfHitTestInvisible);
	if (bMarks)
	{
		StripTally.Set(S.TallyDone, S.TallyOf);
	}
	if (!StripNewsText->GetText().ToString().Equals(S.Status.ToString(), ESearchCase::CaseSensitive))
	{
		StripNewsText->SetText(S.Status);
		StripPop = 0.f;
	}
	SetShown(StripNews, !S.Status.IsEmpty());
	RYScrap::PaintLine(StripNews, S.StatusTone);
	ShownControls = FMath::Min(S.Controls.Num(), MaxControls);
	for (int32 i = 0; i < MaxControls; ++i)
	{
		SetShown(StripRows[i].Root, i < ShownControls);
		if (i < ShownControls)
		{
			ApplyControl(StripRows[i], S.Controls[i]);
		}
	}
}

void UWBP_TactileHud::AnimateStrip(float Dt)
{
	StripRoot->SetRenderOpacity(EaseOut(ShowAlpha));
	StripPop = FMath::Min(StripPop + Dt / PopSeconds, 1.f);
	const float Size = 1.f + 0.1f * (1.f - EaseOut(StripPop));
	StripNews->SetRenderScale(FVector2D(Size, Size));
	const float Glow = 0.5f + 0.5f * FMath::Sin(Time * 6.5f);
	for (int32 i = 0; i < ShownControls; ++i)
	{
		if (StripRows[i].bLit)
		{
			RYScrap::LightKeyTag(StripRows[i].Cap, true, Glow);
		}
		StripRows[i].Root->SetRenderOpacity(StripRows[i].bLit ? 1.f : 0.6f);
	}
}

void UWBP_TactileHud::ApplySigns()
{
	const FRYTactileHudState& S = PolledState;
	if (S.MouseSign != MouseShown)
	{
		MouseShown = S.MouseSign;
		SignPop = 0.f;
		if (MouseShown != ERYMouseSign::None)
		{
			SignMouse->SetBrush(RYKit::Picture(MouseShown == ERYMouseSign::Left ? TEXT("MouseLeft") : MouseShown == ERYMouseSign::Right ? TEXT("MouseRight") : TEXT("Mouse"), SignMouseSize));
		}
	}
	SetShown(SignMouse, MouseShown != ERYMouseSign::None);

	const bool bArrow = !S.HintArrow.IsNearlyZero();
	SetShown(SignArrow, bArrow);
	if (bArrow)
	{
		SignArrow->SetRenderTransformAngle(static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(-S.HintArrow.Y, S.HintArrow.X))) + 180.f); // the picture points left
	}
	SetShown(SignRing, S.SignRing >= 0.f);

	SetTextIfChanged(SignText, S.SignWord);
	SignText->SetColorAndOpacity(FSlateColor(S.SignTone == ERYTactileHudTone::Bad ? RYKit::InkBad : S.SignTone == ERYTactileHudTone::Good ? RYKit::InkGood : RYKit::Ink));
	SetShown(SignTape, !S.SignWord.IsEmpty());
}

void UWBP_TactileHud::AnimateSigns(float Dt)
{
	const FRYTactileHudState& S = PolledState;
	SignRoot->SetRenderOpacity(EaseOut(ShowAlpha));
	SignPop = FMath::Min(SignPop + Dt / PopSeconds, 1.f);
	const float Beat = S.bSignNow ? 0.5f + 0.5f * FMath::Sin(Time * 9.f) : 0.f;
	const float Size = 1.f + 0.14f * (1.f - EaseOut(SignPop)) + 0.1f * Beat;
	SignMouse->SetRenderScale(FVector2D(Size, Size));
	if (!S.HintArrow.IsNearlyZero())
	{
		// it goes a little the way the hand is to go; quiet while he does it right
		const FVector2D Way(S.HintArrow.X, -S.HintArrow.Y);
		const float Go = S.bSignNow ? 9.f * Beat : 0.f;
		SignArrow->SetRenderTranslation(Way * SignArrowAway + Way * Go);
		SignArrow->SetRenderOpacity(S.bSignNow ? 1.f : 0.7f);
		SignMouse->SetRenderTranslation(Way * Go);
	}
	else
	{
		SignMouse->SetRenderTranslation(bSignBeside ? FVector2D(-SignBeside - 0.5 * SignTape->GetDesiredSize().X, -20.0) : FVector2D::ZeroVector);
	}
	SignTape->SetRenderTranslation(bSignBeside ? FVector2D(-SignBeside - 0.5 * SignTape->GetDesiredSize().X, MouseShown == ERYMouseSign::None ? -74.0 : -36.0) : FVector2D::ZeroVector);
	if (S.SignRing >= 0.f)
	{
		RYKit::SetRing(SignRing, S.SignRing, SignRingSize); // G-243: every frame, without steps
	}
	SignRing->SetRenderScale(FVector2D(1.f, 1.f) * (bSignBeside ? 1.f + 0.12f * Beat : 1.f));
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
			Row.Value->SetText(FText::FromString(FString::Printf(TEXT("%%%d"), Pct)));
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
		Row.Fill->SetBrushColor(RYScrap::TonePaint(M.Tone));
		Row.Value->SetColorAndOpacity(FSlateColor(M.Tone == ERYTactileHudTone::Bad ? RYStyle::Bad : RYScrap::Pen));
	}

	// the band lights up while the value sits in it
	const bool bInZone = bZone && Row.Target >= FMath::Min(M.ZoneMin, M.ZoneMax) && Row.Target <= FMath::Max(M.ZoneMin, M.ZoneMax);
	if (bInZone != Row.bInZone)
	{
		Row.bInZone = bInZone;
		Row.ZoneBandBorder->SetBrushColor(RYScrap::Green.CopyWithNewOpacity(bInZone ? 0.95f : 0.55f));
		Row.Marker->SetBrushColor(bInZone ? RYScrap::Cream : RYScrap::Yellow);
	}
}

void UWBP_TactileHud::ApplyControl(FRYTactileHudControlRow& Row, const FRYTactileHudControl& C)
{
	SetShown(Row.CapBox, !C.Key.IsEmpty());
	SetTextIfChanged(Row.CapText, FText::FromString(RYKeys::Shown(C.Key.ToString())));
	SetTextIfChanged(Row.Action, C.Action);
	if (!Row.bLitSet || Row.bLit != C.bHighlight)
	{
		Row.bLitSet = true;
		Row.bLit = C.bHighlight;
		RYScrap::LightKeyTag(Row.Cap, Row.bLit);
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
		BarWidth = PanelWidth - 2.f * PanelSide; // before the first layout
	}
	Row.Marker->SetRenderTranslation(FVector2D(V * (BarWidth - MarkerWidth), 0.f));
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
	if (!Station && Tactile && bSignsApplied)
	{
		Station = Tactile->GetEndingStation();
	}
	if (PollTimer <= 0.f || Station != LastStation.Get())
	{
		// idle: a slower read (a station change still wakes it at once)
		const bool bWasVisible = bWantVisible;
		bWantVisible = PollState();
		// G-243: a ring that fills (the cast) is read every frame, twenty times a second it went up in jumps
		PollTimer = !bWantVisible ? PollInterval * 3.f : PolledState.SignRing >= 0.f ? 0.f : PollInterval;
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
				// and the progress line starts in this session's tone (no glide from the last one)
				PaintTone(StripTarget);
			}
		}
	}

	MovePointer(Station);
	MoveSigns();
	Animate(InDeltaTime);
	MoveTag();
}

bool UWBP_TactileHud::ScreenPart(const FVector& World, FVector2D& OutPart) const
{
	const APlayerController* PC = GetOwningPlayer();
	FVector2D Pixel = FVector2D::ZeroVector;
	if (!PC || !PC->ProjectWorldLocationToScreen(World, Pixel, true))
	{
		return false;
	}
	int32 X = 0, Y = 0;
	PC->GetViewportSize(X, Y);
	OutPart = X > 0 && Y > 0 ? FVector2D(Pixel.X / X, Pixel.Y / Y) : FVector2D::ZeroVector;
	return X > 0 && Y > 0;
}

void UWBP_TactileHud::MovePointer(const AActor* Station)
{
	const IRYTactileStation* TS = IsValid(Station) ? Cast<IRYTactileStation>(Station) : nullptr;
	FVector At;
	FVector2D Part = FVector2D::ZeroVector;
	const bool bShow = TS && TS->TactilePointer(At) && ScreenPart(At, Part);
	SetShown(PointerDot, bShow);
	if (UCanvasPanelSlot* S = bShow ? Cast<UCanvasPanelSlot>(PointerDot->Slot) : nullptr)
	{
		S->SetAnchors(FAnchors(Part.X, Part.Y, Part.X, Part.Y));
	}
}

void UWBP_TactileHud::MoveTag()
{
	FVector2D Part = FVector2D::ZeroVector;
	const bool bShow = bWantVisible && !PolledState.Tag.IsEmpty() && ScreenPart(PolledState.TagAt, Part);
	SetShown(TagTape, bShow);
	if (UCanvasPanelSlot* S = bShow ? Cast<UCanvasPanelSlot>(TagTape->Slot) : nullptr)
	{
		S->SetAnchors(FAnchors(Part.X, Part.Y, Part.X, Part.Y));
		TagTape->SetRenderOpacity(EaseOut(ShowAlpha));
	}
}

void UWBP_TactileHud::MoveSigns()
{
	if (!bWantVisible)
	{
		return; // they fade where they are
	}
	bSignBeside = PolledState.bSignAt;
	FVector2D Part = SignPlace;
	if (bSignsApplied && PolledState.bSignAt)
	{
		ScreenPart(PolledState.SignAt, Part);
	}
	if (UCanvasPanelSlot* S = Cast<UCanvasPanelSlot>(SignRoot->Slot))
	{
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
	ProgressFill->SetBrushColor(Color);
}

void UWBP_TactileHud::Animate(float Dt)
{
	// fade and slide in / out
	const float OldAlpha = ShowAlpha;
	ShowAlpha = FMath::Clamp(ShowAlpha + (bWantVisible ? Dt : -Dt) / FadeSeconds, 0.f, 1.f);
	SetShown(PanelRoot, ShowAlpha > 0.f && !bSignsApplied && !bStripApplied);
	SetShown(StripRoot, ShowAlpha > 0.f && !bSignsApplied && bStripApplied);
	SetShown(SignRoot, ShowAlpha > 0.f && bSignsApplied);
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
	if (bSignsApplied)
	{
		AnimateSigns(Dt);
		return;
	}
	if (bStripApplied)
	{
		AnimateStrip(Dt);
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

	// the progress line takes the station's tone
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
		UBorder* News = bThinApplied ? ThinNews.Get() : StatusPaint.Get();
		News->SetRenderScale(FVector2D(Scale, Scale));
		News->SetRenderOpacity(0.35f + 0.65f * E);
		bPopDone = StatusPop >= 1.f;
	}

	// a fresh mark is still wet
	if (TallyPop < 1.f)
	{
		TallyPop = FMath::Min(TallyPop + Dt / PopSeconds, 1.f);
		const float Scale = 1.f + 0.14f * (1.f - EaseOut(TallyPop));
		Tally.Root->SetRenderScale(FVector2D(Scale, Scale));
	}

	// the control to use now beats
	const float Glow = 0.5f + 0.5f * FMath::Sin(Time * 6.5f);
	for (int32 i = 0; i < ShownControls; ++i)
	{
		FRYTactileHudControlRow& Row = ControlRows[i];
		if (Row.bLit)
		{
			RYScrap::LightKeyTag(Row.Cap, true, Glow);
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
	const UTextBlock* Shown = bStripApplied ? StripNewsText.Get() : StatusText.Get();
	return Shown ? Shown->GetText().ToString() : FString();
}

FString UWBP_TactileHud::GetShownTag() const
{
	return TagTape && TagTape->GetVisibility() != ESlateVisibility::Collapsed ? TagText->GetText().ToString() : FString();
}

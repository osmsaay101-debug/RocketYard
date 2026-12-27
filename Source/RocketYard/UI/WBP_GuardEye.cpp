#include "UI/WBP_GuardEye.h"
#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/SizeBox.h"
#include "Player/CH_Prisoner.h"
#include "UI/RYScrapStyle.h"

namespace
{
	// make_guard_stencil_g194.py: everything here in its numbers, drawn at StencilScale
	constexpr float StencilScale = 0.9f;
	constexpr float GuardWide = 216.f, GuardHigh = 124.f;
	constexpr float SleepAt = 0.f, NearAt = 0.5f, SeenAt = 1.f;     // how open the eye is
	constexpr float FadeSpeed = 6.f;
	constexpr float HeardFrom = 0.04f, LoudFrom = 0.66f;            // of the noise at his place, 0..1
	constexpr float RingBreath = 0.05f, RingHz = 2.5f;
	constexpr int32 EyeFrames = 13, EyeCols = 5, EyeRows = 3, EarFrames = 3, WordRows = 4;

	const FLinearColor StencilCream = RYScrap::FromHex(0xF6ECD0);
	const FLinearColor StencilGreen = RYScrap::FromHex(0xCBDDB0);   // hidden: the cream with leaves on it
	const FLinearColor StencilAmber = RYScrap::FromHex(0xF0AE32);
	const FLinearColor StencilRed   = RYScrap::FromHex(0xE23A2A);

	UImage* AddStencil(UWidgetTree* Tree, UCanvasPanel* Canvas, const TCHAR* Name, const TCHAR* Texture, float X, float Y, float Wide, float High)
	{
		UImage* Img = Tree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
		FSlateBrush Brush = RYScrap::Picture(Texture, High * StencilScale);
		Brush.ImageSize = FVector2D(Wide, High) * StencilScale; // of one cell; the import may have stretched the sheet
		Img->SetBrush(Brush);
		if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Img))
		{
			S->SetSize(FVector2D(Wide, High) * StencilScale);
			S->SetPosition(FVector2D(X, Y) * StencilScale);
		}
		return Img;
	}

	void ShowStencilCell(UImage* Img, int32 Index, int32 Cols, int32 Rows)
	{
		FSlateBrush Brush = Img->GetBrush();
		const FVector2f Cell(1.f / Cols, 1.f / Rows);
		const FVector2f From(Cell.X * (Index % Cols), Cell.Y * (Index / Cols));
		Brush.SetUVRegion(FBox2f(From, From + Cell));
		Img->SetBrush(Brush);
	}
}

TSharedRef<SWidget> UWBP_GuardEye::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_GuardEye::BuildLayout()
{
	UWidgetTree* Tree = WidgetTree;
	SetVisibility(ESlateVisibility::HitTestInvisible);
	USizeBox* Size = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("GuardEye_Size"));
	Size->SetWidthOverride(GuardWide * StencilScale);
	Size->SetHeightOverride(GuardHigh * StencilScale);
	Tree->RootWidget = Size;
	UCanvasPanel* Canvas = Tree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("GuardEye_Canvas"));
	Canvas->SetPixelSnapping(EWidgetPixelSnapping::Disabled); // the ring breathes in less than whole pixels
	Size->SetContent(Canvas);

	Ring = AddStencil(Tree, Canvas, TEXT("GuardEye_Ring"), TEXT("GuardRing"), 12.f, 0.f, 128.f, 92.f);
	Ring->SetColorAndOpacity(StencilRed);
	EyeUnder = AddStencil(Tree, Canvas, TEXT("GuardEye_EyeUnder"), TEXT("GuardEye"), 24.f, 15.f, 104.f, 60.f);
	EyeOver = AddStencil(Tree, Canvas, TEXT("GuardEye_EyeOver"), TEXT("GuardEye"), 24.f, 15.f, 104.f, 60.f);
	Ear = AddStencil(Tree, Canvas, TEXT("GuardEye_Ear"), TEXT("GuardEar"), 140.f, 14.f, 76.f, 64.f);
	Word = AddStencil(Tree, Canvas, TEXT("GuardEye_Word"), TEXT("GuardWords"), 2.f, 90.f, 148.f, 34.f);
	ShowStencilCell(Ear, 0, EarFrames, 1);
	EyeColor = StencilCream;
	EarColor = StencilAmber;
	Animate(0.f);
}

UWBP_GuardEye::EWord UWBP_GuardEye::WordFor(ERYWatched InWatched, float InNoise, bool bInSteps)
{
	if (bInSteps && InNoise >= HeardFrom && InWatched != ERYWatched::Seen)
	{
		return EWord::Heard; // G-233
	}
	switch (InWatched)
	{
	case ERYWatched::Seen: return EWord::Seen;
	case ERYWatched::Near: return InNoise >= LoudFrom ? EWord::Heard : EWord::Near;
	case ERYWatched::Hidden: return InNoise >= HeardFrom ? EWord::Heard : EWord::Hidden;
	default: return InNoise >= HeardFrom ? EWord::Heard : EWord::None;
	}
}

int32 UWBP_GuardEye::WavesFor(ERYWatched InWatched, float InNoise)
{
	return InNoise < HeardFrom ? 0 : InWatched == ERYWatched::Seen || InNoise >= LoudFrom ? 3 : InNoise >= 0.5f * LoudFrom ? 2 : 1;
}

void UWBP_GuardEye::ShowForShot(ERYWatched InWatched, float InNoise, bool bInSteps)
{
	bSteps = bInSteps;
	bShot = true;
	Watched = State = InWatched;
	Noise = Heard = InNoise;
	for (int32 i = 0; i < 80; ++i)
	{
		Animate(0.05f);
	}
}

void UWBP_GuardEye::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (!Word || bShot)
	{
		return;
	}
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwningPlayerPawn());
	if (const UCOMP_PrisonerWatch* Watch = Prisoner ? Prisoner->GetWatchComponent() : nullptr) // without a body for a moment: it stays as it was
	{
		Watched = Watch->GetWatched();
		Noise = Watch->GetNoise();
		bSteps = Watch->AreStepsHeard() || (bSteps && Waves > 0); // as long as the ear shows them
	}
	Animate(FMath::Min(InDeltaTime, 0.1f));
}

void UWBP_GuardEye::Animate(float Dt)
{
	Clock += Dt;
	// being seen shows at once, everything milder only once it has lasted
	StateHold = Watched == State ? 0.6f : StateHold - Dt;
	if (Watched != State && (Watched == ERYWatched::Seen || StateHold <= 0.f))
	{
		State = Watched;
		StateHold = 0.6f;
	}
	const bool bSeen = State == ERYWatched::Seen;
	const bool bNear = State == ERYWatched::Near;

	// the eye
	Open = FMath::FInterpTo(Open, bSeen ? SeenAt : bNear ? NearAt : SleepAt, Dt, FadeSpeed);
	const float At = FMath::Clamp(Open, 0.f, 1.f) * (EyeFrames - 1);
	const int32 Frame = FMath::Min(FMath::FloorToInt(At), EyeFrames - 2);
	if (Frame != EyeFrame)
	{
		EyeFrame = Frame;
		ShowStencilCell(EyeOver, Frame, EyeCols, EyeRows);
		ShowStencilCell(EyeUnder, Frame + 1, EyeCols, EyeRows);
	}
	EyeColor = FMath::CInterpTo(EyeColor, bSeen ? StencilRed : bNear ? StencilAmber : State == ERYWatched::Hidden ? StencilGreen : StencilCream, Dt, FadeSpeed);
	EyeOver->SetColorAndOpacity(EyeColor.CopyWithNewOpacity(1.f - (At - Frame)));
	EyeUnder->SetColorAndOpacity(EyeColor.CopyWithNewOpacity(At - Frame));

	RingAlpha = FMath::FInterpTo(RingAlpha, bSeen ? 1.f : 0.f, Dt, FadeSpeed);
	Ring->SetRenderOpacity(RingAlpha);
	Ring->SetRenderScale(FVector2D(1.f + (bShot ? 0.f : RingBreath * FMath::Sin(Clock * RingHz * UE_TWO_PI))));

	// the ear: more waves at once, fewer only once it has stayed quieter
	Heard = FMath::FInterpTo(Heard, Noise, Dt, FadeSpeed);
	const int32 WantWaves = WavesFor(State, Heard);
	WavesHold = WantWaves >= Waves ? 0.5f : WavesHold - Dt;
	if (WantWaves > Waves || (WantWaves < Waves && WavesHold <= 0.f))
	{
		Waves = WantWaves;
		WavesHold = 0.5f;
		if (Waves > 0) // at none it fades out as it is
		{
			ShowStencilCell(Ear, Waves - 1, EarFrames, 1);
		}
	}
	EarAlpha = FMath::FInterpTo(EarAlpha, Waves > 0 ? 1.f : 0.f, Dt, FadeSpeed);
	if (Waves > 0)
	{
		EarColor = FMath::CInterpTo(EarColor, bSeen || Waves == 3 ? StencilRed : StencilAmber, Dt, FadeSpeed);
	}
	Ear->SetColorAndOpacity(EarColor.CopyWithNewOpacity(EarAlpha));

	// the word goes by the same waves, so that it never says another thing than the ear beside it
	const EWord Want = WordFor(State, Waves == 0 ? 0.f : Waves == 3 ? 1.f : HeardFrom, bSteps);
	if (Want != Shown && (Want == EWord::Seen || WordAlpha < 0.05f))
	{
		Shown = Want;
		if (Shown != EWord::None)
		{
			ShowStencilCell(Word, static_cast<int32>(Shown), 1, WordRows);
			const FLinearColor& Paint = Shown == EWord::Seen ? StencilRed : Shown == EWord::Hidden ? StencilGreen : StencilAmber;
			Word->SetColorAndOpacity(Paint);
		}
	}
	WordAlpha = FMath::FInterpTo(WordAlpha, Shown == Want && Shown != EWord::None ? 1.f : 0.f, Dt, Shown == Want ? FadeSpeed : 2.f * FadeSpeed);
	Word->SetRenderOpacity(WordAlpha);
}

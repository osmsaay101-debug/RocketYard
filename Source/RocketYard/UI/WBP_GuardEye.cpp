#include "UI/WBP_GuardEye.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UI/RYScrapStyle.h"

namespace
{
	// make_guard_eye_g191.py: everything here in the photo's pixels, drawn at EyeScale
	constexpr float EyeScale = 0.80f;
	constexpr float PhotoWide = 176.f, PhotoHigh = 112.f, EyeMidX = 92.f, EyeMidY = 63.f, IrisSize = 48.f;
	constexpr float LidX = 32.f, LidY = 32.f, LidWide = 120.f, LidHigh = 64.f;
	constexpr float BrowX = 36.f, BrowY = 20.f, BrowWide = 116.f, BrowHigh = 30.f;
	constexpr int32 LidFrames = 24, LidCols = 6, LidRows = 4;
	constexpr float BlinkShut = 0.07f, BlinkHeld = 0.10f, BlinkLong = 0.27f; // seconds: shut at, opens from, done at

	FSlateBrush EyePicture(const TCHAR* Texture, float Wide, float High)
	{
		FSlateBrush Brush = RYScrap::Picture(Texture, High * EyeScale);
		Brush.ImageSize = FVector2D(Wide, High) * EyeScale; // the import may have stretched it
		return Brush;
	}

	UImage* AddPicture(UWidgetTree* Tree, UCanvasPanel* Canvas, const TCHAR* Name, const TCHAR* Texture, float X, float Y, float Wide, float High, int32 Z)
	{
		UImage* Img = Tree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
		Img->SetBrush(EyePicture(Texture, Wide, High));
		if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Img))
		{
			S->SetSize(FVector2D(Wide, High) * EyeScale);
			S->SetPosition(FVector2D(X, Y) * EyeScale);
			S->SetZOrder(Z);
		}
		return Img;
	}

	/** 0 .. 1 .. 0 over one blink */
	float BlinkCurve(float At)
	{
		return At < 0.f ? 0.f : At < BlinkShut ? FMath::SmoothStep(0.f, BlinkShut, At) : 1.f - FMath::SmoothStep(BlinkHeld, BlinkLong, At);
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
	Size->SetWidthOverride(300.f);
	Size->SetHeightOverride(PhotoHigh * EyeScale);
	Tree->RootWidget = Size;
	UCanvasPanel* Canvas = Tree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("GuardEye_Canvas"));
	Size->SetContent(Canvas);

	Eye = Tree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("GuardEye_Eye"));
	Eye->SetPixelSnapping(EWidgetPixelSnapping::Disabled); // slow moves would go in whole pixels, each picture at its own moment
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Eye))
	{
		S->SetSize(FVector2D(PhotoWide, PhotoHigh) * EyeScale);
	}
	// from the back: the ball and what rolls on it, the photo with its hole, the lids over the hole's rim, the brow
	const float IrisX = EyeMidX - IrisSize * 0.5f, IrisY = EyeMidY - IrisSize * 0.5f;
	AddPicture(Tree, Eye, TEXT("GuardEye_Ball"), TEXT("EyeBall"), 0.f, 0.f, PhotoWide, PhotoHigh, 0);
	Veins = AddPicture(Tree, Eye, TEXT("GuardEye_Veins"), TEXT("EyeVeins"), 0.f, 0.f, PhotoWide, PhotoHigh, 1);
	Iris = AddPicture(Tree, Eye, TEXT("GuardEye_Iris"), TEXT("Iris"), IrisX, IrisY, IrisSize, IrisSize, 2);
	Pupil = AddPicture(Tree, Eye, TEXT("GuardEye_Pupil"), TEXT("EyePupil"), IrisX, IrisY, IrisSize, IrisSize, 3);
	Glint = AddPicture(Tree, Eye, TEXT("GuardEye_Glint"), TEXT("EyeGlint"), IrisX, IrisY, IrisSize, IrisSize, 4);
	Photo = AddPicture(Tree, Eye, TEXT("GuardEye_Photo"), TEXT("EyePhoto"), 0.f, 0.f, PhotoWide, PhotoHigh, 5);
	LidUnder = AddPicture(Tree, Eye, TEXT("GuardEye_LidUnder"), TEXT("EyeLids"), LidX, LidY, LidWide, LidHigh, 6);
	LidOver = AddPicture(Tree, Eye, TEXT("GuardEye_LidOver"), TEXT("EyeLids"), LidX, LidY, LidWide, LidHigh, 7);
	Brow = AddPicture(Tree, Eye, TEXT("GuardEye_Brow"), TEXT("EyeBrow"), BrowX, BrowY, BrowWide, BrowHigh, 8);

	Ear = Tree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("GuardEye_Ear"));
	Ear->SetRenderTransformPivot(FVector2D(0.3f, 0.6f));
	Ear->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Ear))
	{
		S->SetAutoSize(true);
		S->SetPosition(FVector2D(PhotoWide * EyeScale + 4.f, 2.f));
	}
	UTextBlock* Text = nullptr;
	Word = RYScrap::PaintedLine(Tree, TEXT("GuardEye_Word"), 17, &Text);
	WordText = Text;
	Word->SetVisibility(ESlateVisibility::Collapsed);
	Word->SetRenderTransformAngle(-3.f);
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Word))
	{
		S->SetAutoSize(true);
		S->SetPosition(FVector2D(PhotoWide * EyeScale - 24.f, 52.f));
		S->SetZOrder(6);
	}
	Animate(0.f);
}

void UWBP_GuardEye::Say(const TCHAR* Line, ERYTactileHudTone Tone)
{
	if (Said == Line)
	{
		return;
	}
	Said = Line;
	Word->SetVisibility(Line ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	if (Line)
	{
		WordText->SetText(FText::FromString(Line));
		RYScrap::PaintLine(Word, Tone);
	}
}

void UWBP_GuardEye::ShowForShot(float InSuspicion, ERYWatched InWatched, float InNoise)
{
	bShot = true;
	Suspicion = Calm = InSuspicion;
	Watched = State = InWatched;
	Noise = InNoise;
	BlinkIn = 1000.f;
	for (int32 i = 0; i < 60; ++i)
	{
		Animate(0.05f);
	}
}

void UWBP_GuardEye::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (!Eye || bShot)
	{
		return;
	}
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwningPlayerPawn());
	const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	const UCOMP_PrisonerWatch* Watch = Prisoner ? Prisoner->GetWatchComponent() : nullptr;
	if (Stash && Watch) // without a body for a moment: the eye stays as it was
	{
		Suspicion = Stash->SuspicionLevel;
		Watched = Watch->GetWatched();
		Noise = Watch->GetNoise();
		const int32 Honest = Watch->GetHonestCount();
		if (Whose != Prisoner) // a new body: nothing jumped, nobody was praised
		{
			Whose = Prisoner;
			Calm = Suspicion;
			State = Watched;
		}
		else if (Honest != HonestSeen)
		{
			PraiseLeft = 1.6f;
			BlinkIn = 0.f;
		}
		HonestSeen = Honest;
	}
	Animate(FMath::Min(InDeltaTime, 0.1f));
}

void UWBP_GuardEye::Animate(float Dt)
{
	Clock += Dt;
	// being seen shows at once, everything milder only once it has lasted
	if (Watched == State)
	{
		StateHold = 0.6f;
	}
	else if (Watched == ERYWatched::Seen || (StateHold -= Dt) <= 0.f)
	{
		State = Watched;
		StateHold = 0.6f;
	}
	JoltRest -= Dt;
	Jolt = FMath::Max(0.f, Jolt - Dt * 2.2f);
	Calm = FMath::FInterpTo(Calm, Suspicion, Dt, 3.f);
	if (Suspicion > Calm + 6.f && JoltRest <= 0.f) // it just got worse; a steady rise jolts now and then, not all the time
	{
		Jolt = 1.f;
		JoltRest = 1.2f;
		Calm = Suspicion;
	}
	PraiseLeft = FMath::Max(0.f, PraiseLeft - Dt);

	AnimateLook(Dt);
	AnimateLids(Dt);
	AnimateFace(Dt);
	AnimateEar(Dt);

	if (PraiseLeft > 0.f)                  { Say(TEXT("AFERİN"), ERYTactileHudTone::Good); }
	else if (State == ERYWatched::Seen)    { Say(TEXT("GÖRÜYOR"), ERYTactileHudTone::Bad); }
	else if (State == ERYWatched::Hidden)  { Say(TEXT("SAKLISIN"), ERYTactileHudTone::Good); }
	else if (State == ERYWatched::Near)    { Say(TEXT("YAKINDA"), ERYTactileHudTone::Warn); }
	else                                   { Say(nullptr, ERYTactileHudTone::Neutral); }
}

void UWBP_GuardEye::AnimateLook(float Dt)
{
	// the eye jumps from place to place and rests there: at the player while he is seen, about him, or at nothing
	LookLeft -= Dt;
	const bool bSeen = State == ERYWatched::Seen;
	if (bSeen && LookAt.SizeSquared() > 4.f)
	{
		LookLeft = 0.f; // found him
	}
	if (LookLeft <= 0.f)
	{
		if (bSeen)
		{
			LookLeft = FMath::FRandRange(0.6f, 1.6f);
			LookAt = FVector2D(FMath::FRandRange(-1.2f, 1.2f), FMath::FRandRange(-0.6f, 0.8f));
		}
		else
		{
			const bool bNear = State == ERYWatched::Near;
			const float Far = bNear ? 17.f : 13.f;
			LookLeft = bNear ? FMath::FRandRange(0.5f, 1.2f) : FMath::FRandRange(1.6f, 3.8f);
			float X = FMath::FRandRange(-Far, Far);
			if (FMath::Abs(X - LookAt.X) < 8.f)
			{
				X = LookAt.X > 0.f ? LookAt.X - 14.f : LookAt.X + 14.f;
			}
			LookAt = FVector2D(X, FMath::FRandRange(0.f, 3.5f));
			if (BlinkAt < 0.f && BlinkIn < 1.f)
			{
				BlinkIn = 0.f; // people blink as they look elsewhere
			}
		}
	}
	Look = FMath::Vector2DInterpTo(Look, LookAt, Dt, 20.f);
	Iris->SetRenderTranslation(Look * EyeScale);
	Pupil->SetRenderTranslation(Look * EyeScale);
	Glint->SetRenderTranslation(Look * EyeScale * 0.8f); // the light stands still, almost

	const float Level = FMath::Clamp(Suspicion / 100.f, 0.f, 1.f);
	PupilSize = FMath::FInterpTo(PupilSize, (bSeen ? 0.38f : 0.52f) - 0.08f * Level + 0.10f * Jolt, Dt, 8.f);
	Pupil->SetRenderScale(FVector2D(PupilSize));
}

void UWBP_GuardEye::AnimateLids(float Dt)
{
	// open as far as they suspect him; asleep while nobody does and nobody is near
	const float Level = FMath::Clamp(Suspicion / 100.f, 0.f, 1.f);
	float Want = Level < 0.02f ? 0.f : 0.24f + 0.62f * Level;
	switch (State)
	{
	case ERYWatched::Seen:   Want = FMath::Max(Want, 0.34f) + 0.14f; break;
	case ERYWatched::Near:   Want = FMath::Max(Want, 0.30f) + 0.05f; break;
	case ERYWatched::Hidden: Want *= 0.6f; break;
	default: break;
	}
	Rest = FMath::FInterpTo(Rest, FMath::Clamp(Want + 0.15f * Jolt, 0.f, 1.f), Dt, 7.f);

	if (BlinkAt >= 0.f)
	{
		BlinkAt += Dt;
		if (BlinkAt >= BlinkLong)
		{
			BlinkAt = -1.f;
			BlinkIn = FMath::FRand() < 0.15f ? 0.12f : FMath::FRandRange(2.5f, 6.5f); // sometimes twice
		}
	}
	else if ((BlinkIn -= Dt) <= 0.f)
	{
		BlinkAt = 0.f;
	}
	Open = Rest * (1.f - BlinkCurve(BlinkAt));
	SetLids(Open);
	Veins->SetRenderOpacity(FMath::Clamp((Level - 0.55f) / 0.4f, 0.f, 1.f));
}

void UWBP_GuardEye::SetLids(float Openness)
{
	const float At = FMath::Clamp(Openness, 0.f, 1.f) * (LidFrames - 1);
	const int32 Frame = FMath::Min(FMath::FloorToInt(At), LidFrames - 2);
	if (Frame != LidFrame)
	{
		LidFrame = Frame;
		auto Show = [](UImage* Img, int32 Index)
		{
			FSlateBrush Brush = Img->GetBrush();
			const FVector2f Cell(1.f / LidCols, 1.f / LidRows);
			const FVector2f From(Cell.X * (Index % LidCols), Cell.Y * (Index / LidCols));
			Brush.SetUVRegion(FBox2f(From, From + Cell));
			Img->SetBrush(Brush);
		};
		Show(LidOver, Frame);
		Show(LidUnder, Frame + 1);
	}
	LidOver->SetRenderOpacity(1.f - (At - Frame));
}

void UWBP_GuardEye::AnimateFace(float Dt)
{
	const float Level = FMath::Clamp(Suspicion / 100.f, 0.f, 1.f);
	Anger = FMath::FInterpTo(Anger, PraiseLeft > 0.f ? 0.f : State == ERYWatched::Seen ? 0.4f + 0.6f * Level : 0.45f * Level, Dt, 7.f);
	Brow->SetRenderTranslation(FVector2D(0.f, 1.5f - 3.f * Rest + 3.f * Anger - (PraiseLeft > 0.f ? 1.5f : 0.f)) * EyeScale);
	Brow->SetRenderTransformAngle(-8.f * Anger); // down at the nose

	// red in the face: a moment with every jolt, slowly in and out while a guard stays at his side
	const float Full = Level >= 0.995f ? 0.30f - 0.25f * FMath::Cos(Clock * 4.5f) : 0.f;
	Heat = FMath::FInterpTo(Heat, FMath::Max(0.8f * Jolt, Full), Dt, 10.f);
	const FLinearColor Tint = FMath::Lerp(FLinearColor::White, FLinearColor(1.f, 0.50f, 0.42f), Heat);
	for (UImage* Part : { Photo.Get(), LidUnder.Get(), LidOver.Get() })
	{
		Part->SetColorAndOpacity(Tint);
	}
	Eye->SetRenderScale(FVector2D(1.f + 0.06f * FMath::InterpEaseInOut(0.f, 1.f, Jolt, 2.f)));
}

void UWBP_GuardEye::AnimateEar(float Dt)
{
	// only while there is something to hear; EarNoise trails the noise a little so the picture does not jump to and fro at a step
	EarNoise = FMath::FInterpTo(EarNoise, Noise, Dt, 5.f);
	auto FrameOf = [](float Loud) { return Loud < 0.04f ? -1 : FMath::Min(3, 1 + FMath::FloorToInt(Loud * 3.f)); };
	const int32 Frame = FrameOf(EarNoise);
	if (Frame != EarFrame && (Frame > EarFrame || FrameOf(EarNoise + 0.03f) < EarFrame))
	{
		EarFrame = Frame;
		Ear->SetVisibility(Frame < 0 ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
		if (Frame >= 0)
		{
			Ear->SetBrush(RYScrap::Picture(TEXT("Ear"), 46.f, Frame, 4));
		}
	}
	if (EarFrame >= 0)
	{
		const float Shake = FMath::Max(0.f, EarNoise - 0.35f);
		Ear->SetRenderTransformAngle(FMath::Sin(Clock * 15.f) * 8.f * Shake);
		Ear->SetRenderScale(FVector2D(1.f + 0.2f * Shake));
	}
}

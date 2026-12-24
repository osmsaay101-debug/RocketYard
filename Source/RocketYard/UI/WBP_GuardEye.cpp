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
	// make_scrap_ui_g154.py: the photo is 176 x 112, the eye's middle at (92, 66); everything here in its pixels, drawn at EyeScale
	constexpr float EyeScale = 0.80f;
	constexpr float PhotoWide = 176.f, PhotoHigh = 112.f, EyeMidX = 92.f, EyeMidY = 66.f, IrisSize = 48.f, LidHigh = 56.f;
	constexpr float LidShutY = 38.f, LidOpenY = -5.f;      // the top of the lid's picture
	constexpr float WindowX = 36.f, WindowY = 12.f, WindowWide = 112.f, WindowHigh = 82.f; // behind the photo's hole: nothing sticks out over its rim

	UImage* AddPicture(UWidgetTree* Tree, UCanvasPanel* Canvas, const TCHAR* Name, const TCHAR* Texture, float X, float Y, float High, int32 Z)
	{
		UImage* Img = Tree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
		Img->SetBrush(RYScrap::Picture(Texture, High * EyeScale));
		if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Img))
		{
			S->SetAutoSize(true);
			S->SetPosition(FVector2D(X, Y) * EyeScale);
			S->SetZOrder(Z);
		}
		return Img;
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

	UCanvasPanel* Window = Tree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("GuardEye_Window"));
	Window->SetClipping(EWidgetClipping::ClipToBounds);
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Window))
	{
		S->SetPosition(FVector2D(WindowX, WindowY) * EyeScale);
		S->SetSize(FVector2D(WindowWide, WindowHigh) * EyeScale);
	}
	AddPicture(Tree, Window, TEXT("GuardEye_Ball"), TEXT("EyeBall"), -WindowX, -WindowY, PhotoHigh, 0);
	Veins = AddPicture(Tree, Window, TEXT("GuardEye_Veins"), TEXT("EyeVeins"), -WindowX, -WindowY, PhotoHigh, 1);
	Veins->SetRenderOpacity(0.f);
	Iris = AddPicture(Tree, Window, TEXT("GuardEye_Iris"), TEXT("Iris"), EyeMidX - IrisSize * 0.5f - WindowX, EyeMidY - IrisSize * 0.5f - WindowY, IrisSize, 2);
	Lid = AddPicture(Tree, Window, TEXT("GuardEye_Lid"), TEXT("EyeLid"), -WindowX, -WindowY, LidHigh, 3);
	Photo = AddPicture(Tree, Canvas, TEXT("GuardEye_Photo"), TEXT("EyePhoto"), 0.f, 0.f, PhotoHigh, 4);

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
	Suspicion = InSuspicion;
	Watched = InWatched;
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
	if (!Photo || bShot)
	{
		return;
	}
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwningPlayerPawn());
	const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	const UCOMP_PrisonerWatch* Watch = Prisoner ? Prisoner->GetWatchComponent() : nullptr;
	const float Before = Suspicion;
	Suspicion = Stash ? Stash->SuspicionLevel : 0.f;
	Watched = Watch ? Watch->GetWatched() : ERYWatched::Unseen;
	Noise = Watch ? Watch->GetNoise() : 0.f;
	if (Suspicion > Before + 1.f)
	{
		Flash = 1.f; // it just got worse
	}
	const int32 Honest = Watch ? Watch->GetHonestCount() : 0;
	if (HonestSeen >= 0 && Honest != HonestSeen)
	{
		PraiseLeft = 1.6f;
		BlinkIn = 0.f;
	}
	HonestSeen = Honest;
	Animate(InDeltaTime);
}

void UWBP_GuardEye::Animate(float Dt)
{
	Clock += Dt;
	const bool bSeen = Watched == ERYWatched::Seen;
	const float Level = FMath::Clamp(Suspicion / 100.f, 0.f, 1.f);

	// the lid: his suspicion, a little more while he looks
	float Want = Watched == ERYWatched::Hidden ? 0.08f + 0.35f * Level : 0.10f + 0.82f * Level + (bSeen ? 0.18f : Watched == ERYWatched::Near ? 0.08f : 0.f);
	BlinkIn -= Dt;
	if (BlinkIn < 0.f)
	{
		Want = 0.f;
		if (BlinkIn < -0.14f)
		{
			BlinkIn = FMath::FRandRange(3.f, 7.f);
		}
	}
	Open = FMath::FInterpTo(Open, FMath::Clamp(Want, 0.f, 1.f), Dt, 14.f);
	Lid->SetRenderTranslation(FVector2D(0.f, FMath::Lerp(LidShutY, LidOpenY, Open) * EyeScale));

	// where he looks: at the player, about him, or at nothing
	LookLeft -= Dt;
	if (bSeen)
	{
		LookAt = FVector2D(FMath::Sin(Clock * 9.f) * 0.7f, 1.f);
	}
	else if (LookLeft <= 0.f)
	{
		const bool bNear = Watched == ERYWatched::Near || Watched == ERYWatched::Hidden;
		LookLeft = bNear ? FMath::FRandRange(0.5f, 1.1f) : FMath::FRandRange(1.8f, 4.f);
		LookAt = FVector2D((LookAt.X > 0.f ? -1.f : 1.f) * FMath::FRandRange(14.f, 25.f), FMath::FRandRange(1.f, 6.f));
	}
	Look = FMath::Vector2DInterpTo(Look, LookAt, Dt, bSeen ? 18.f : 7.f);
	Iris->SetRenderTranslation(Look * EyeScale);

	Veins->SetRenderOpacity(FMath::Clamp((Level - 0.55f) / 0.4f, 0.f, 1.f));
	Flash = FMath::Max(0.f, Flash - Dt * 2.f);
	const float Heat = FMath::Max(Flash, Level >= 0.995f ? 0.5f + 0.5f * FMath::Sin(Clock * 7.f) : 0.f);
	Photo->SetColorAndOpacity(FMath::Lerp(FLinearColor::White, FLinearColor(1.f, 0.45f, 0.38f), Heat));
	Photo->SetRenderScale(FVector2D(1.f + 0.05f * Flash));

	PraiseLeft = FMath::Max(0.f, PraiseLeft - Dt);
	if (PraiseLeft > 0.f)                          { Say(TEXT("AFERİN"), ERYTactileHudTone::Good); }
	else if (bSeen)                                { Say(TEXT("GÖRÜYOR"), ERYTactileHudTone::Bad); }
	else if (Watched == ERYWatched::Hidden)        { Say(TEXT("SAKLISIN"), ERYTactileHudTone::Good); }
	else if (Watched == ERYWatched::Near)          { Say(TEXT("YAKINDA"), ERYTactileHudTone::Warn); }
	else                                           { Say(nullptr, ERYTactileHudTone::Neutral); }

	// the ear: only while there is something to hear
	const int32 Frame = Noise < 0.04f ? -1 : FMath::Min(3, 1 + FMath::FloorToInt(Noise * 3.f));
	if (Frame != EarFrame)
	{
		EarFrame = Frame;
		Ear->SetVisibility(Frame < 0 ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
		if (Frame >= 0)
		{
			Ear->SetBrush(RYScrap::Picture(TEXT("Ear"), 46.f, Frame, 4));
		}
	}
	if (Frame >= 0)
	{
		const float Shake = FMath::Max(0.f, Noise - 0.35f);
		Ear->SetRenderTransformAngle(FMath::Sin(Clock * 26.f) * 14.f * Shake);
		Ear->SetRenderScale(FVector2D(1.f + 0.25f * Shake));
	}
}

#include "UI/WBP_TaskScreen.h"

#include "Async/ParallelFor.h"
#include "Engine/Texture2D.h"
#include "Fonts/SlateFontInfo.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "Tasks/Task.h"
#include "TextureResource.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"

namespace
{
	constexpr float TaskOpenSeconds = 0.22f;
	constexpr float TaskSendSeconds = 0.05f;
	constexpr int32 TaskPaintBands = 6;
}

/** One picture on its way: recorded on the game thread, painted on workers, uploaded on the render thread */
struct FRYTaskFrame
{
	FRYCanvas Canvas;
	FRYBitmap Bitmap;
	UE::Tasks::TTask<void> Paint;
	FUpdateTextureRegion2D Region;
	/** The render thread still reads Bitmap */
	std::atomic<bool> bUploading{false};
};

UWBP_TaskScreen::UWBP_TaskScreen(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	SetIsFocusable(true);
	// G-H1: UUserWidget defaults to SelfHitTestInvisible and this screen has no child widgets (paints directly in NativePaint).
	// Without Visible, Slate hit-testing skips it completely so mouse move / LMB / RMB / cursor queries never fire.
	SetVisibility(ESlateVisibility::Visible);
	ShadeBrush.DrawAs = ESlateBrushDrawType::Image;
	ShadeBrush.TintColor = FLinearColor::White;
}

void UWBP_TaskScreen::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
	SetVisibility(ESlateVisibility::Visible);
}

bool UWBP_TaskScreen::SetupTask(URYTactileComponent* InTactile, AActor* InStation, ERYTask InGame, int32 Seed, const TArray<float>& Params)
{
	Logic = TUniquePtr<FRYTaskLogic>(RYMakeTaskLogic(InGame).release());
	if (!Logic)
	{
		return false;
	}
	Logic->Start(static_cast<uint32>(Seed), std::vector<float>(Params.GetData(), Params.GetData() + Params.Num()));
	View = TUniquePtr<FRYTaskView>(RYMakeTaskView(InGame, *Logic).release());
	Tactile = InTactile;
	Station = InStation;
	Game = InGame;
	return View.IsValid();
}

void UWBP_TaskScreen::TaskData(const TArray<int32>& Data)
{
	if (View)
	{
		View->OnServer(std::vector<int32_t>(Data.GetData(), Data.GetData() + Data.Num()));
	}
}

void UWBP_TaskScreen::TaskResult(int32 Outcome, int32 Grade, const FString& Reward)
{
	bServerDone = true;
	CloseTimer = 0.f;
	if (View)
	{
		View->ServerResult(Outcome == 1, std::wstring(*Reward));
	}
}

void UWBP_TaskScreen::SessionEnded()
{
	bSessionOver = true;
	if (!bServerDone && CloseTimer <= 0.f)
	{
		CloseTimer = 0.15f; // cancelled, tased, walked off: no result will come
	}
}

void UWBP_TaskScreen::CloseWindow(ERYWindowCloseReason Reason)
{
	if (bClosed)
	{
		return;
	}
	bClosed = true;
	FlushInputs(true);
	if (URYTactileComponent* T = Tactile.Get())
	{
		T->LocalTaskScreenClosed(this, !bServerDone && !bSessionOver);
	}
	APlayerController* PC = GetOwningPlayer();
	RemoveFromParent();
	APC_PrisonerController_K2::ReleaseWindow(PC, this);
}

void UWBP_TaskScreen::NativeDestruct()
{
	if (Working && Working->Paint.IsValid())
	{
		Working->Paint.Wait();
	}
	if (!bClosed)
	{
		// taken off the screen by someone else: the station must still hear it
		bClosed = true;
		if (URYTactileComponent* T = Tactile.Get())
		{
			T->LocalTaskScreenClosed(this, !bServerDone && !bSessionOver);
		}
	}
	Super::NativeDestruct();
}

// ---------------------------------------------------------------------------------------------------------- frame

void UWBP_TaskScreen::FlushInputs(bool bNow)
{
	if (!View || View->Outbox.empty() || (!bNow && SendTimer > 0.f))
	{
		return;
	}
	SendTimer = TaskSendSeconds;
	if (URYTactileComponent* T = Tactile.Get())
	{
		if (!bSessionOver)
		{
			T->LocalSendTaskInputs(Station.Get(), View->Outbox);
		}
	}
	View->Outbox.clear();
}

void UWBP_TaskScreen::PlaySounds()
{
	if (!View || View->Sounds.empty())
	{
		return;
	}
	const APawn* Pawn = GetOwningPlayerPawn();
	if (Pawn)
	{
		for (const FRYTaskSound& S : View->Sounds)
		{
			URYTactileFX::Sound(Pawn, nullptr, static_cast<ERYProcSfx>(S.Sfx), Pawn->GetPawnViewLocation(), S.Volume, S.Pitch);
		}
	}
	View->Sounds.clear();
}

void UWBP_TaskScreen::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (bClosed || !View)
	{
		return;
	}
	OpenTime += InDeltaTime;
	SendTimer -= InDeltaTime;
	View->Tick(InDeltaTime);
	FlushInputs(false);
	PlaySounds();
	UpdatePicture(MyGeometry);

	// the server has the last word; if this machine's copy somehow has no ending to show, do not hang here
	if (bServerDone && !View->HasResult() && CloseTimer <= 0.f)
	{
		CloseTimer = 8.f;
	}
	if (View->HasResult() && bServerDone)
	{
		CloseTimer = 0.f;
	}
	if (CloseTimer > 0.f)
	{
		CloseTimer -= InDeltaTime;
		if (CloseTimer <= 0.f)
		{
			CloseWindow(ERYWindowCloseReason::Timeout);
			return;
		}
	}
	if (View->WantsClose())
	{
		CloseWindow(ERYWindowCloseReason::Escape);
	}
}

void UWBP_TaskScreen::PanelRect(const FGeometry& Geometry, FVector2D& OutPos, double& OutUnit) const
{
	const FVector2D Size = Geometry.GetLocalSize();
	// 82 % of the height, with room for the key line below
	OutUnit = FMath::Max(0.1, FMath::Min(Size.X * 0.9 / 800.0, Size.Y * 0.82 / 560.0));
	OutPos = FVector2D((Size.X - 800.0 * OutUnit) * 0.5, (Size.Y - 560.0 * OutUnit) * 0.46);
}

void UWBP_TaskScreen::UpdatePicture(const FGeometry& Geometry)
{
	if (Geometry.GetLocalSize().X < 8.0)
	{
		return;
	}
	// 1. a finished picture goes up
	if (Working && Working->Paint.IsCompleted())
	{
		TSharedPtr<FRYTaskFrame> Done = Working;
		Working.Reset();
		const int32 W = Done->Bitmap.W;
		const int32 H = Done->Bitmap.H;
		if (!Picture || Picture->GetSizeX() != W || Picture->GetSizeY() != H)
		{
			Picture = UTexture2D::CreateTransient(W, H, PF_B8G8R8A8);
			if (Picture)
			{
				Picture->SRGB = true;
				Picture->NeverStream = true;
				Picture->Filter = TF_Bilinear;
				Picture->AddressX = Picture->AddressY = TA_Clamp;
				Picture->UpdateResource();
				PictureBrush = FSlateBrush();
				PictureBrush.SetResourceObject(Picture);
				PictureBrush.ImageSize = FVector2D(W, H);
				PictureBrush.DrawAs = ESlateBrushDrawType::Image;
			}
		}
		if (Picture && Picture->GetResource())
		{
			Done->Region = FUpdateTextureRegion2D(0, 0, 0, 0, W, H);
			Done->bUploading = true;
			Picture->UpdateTextureRegions(0, 1, &Done->Region, W * 4, 4, reinterpret_cast<uint8*>(Done->Bitmap.Px.data()),
				[Done](uint8*, const FUpdateTextureRegion2D*) { Done->bUploading = false; });
			++FramesShown;
		}
		Idle.Add(Done);
	}
	// 2. the next one starts
	if (!Working)
	{
		for (int32 i = 0; i < Idle.Num(); ++i)
		{
			if (!Idle[i]->bUploading)
			{
				Working = Idle[i];
				Idle.RemoveAt(i);
				break;
			}
		}
		if (!Working)
		{
			if (Idle.Num() >= 4)
			{
				return; // the render thread is behind
			}
			Working = MakeShared<FRYTaskFrame>();
		}
		FVector2D Pos;
		double Unit;
		PanelRect(Geometry, Pos, Unit);
		// one canvas pixel per screen pixel, in steps so the size does not flutter
		const double Scale = FMath::Clamp(FMath::RoundToDouble(Unit * Geometry.Scale * 40.0) / 40.0, 0.5, 2.0);
		Working->Canvas.Begin(800, 560, Scale);
		View->Draw(Working->Canvas);
		TSharedPtr<FRYTaskFrame> Frame = Working;
		Working->Paint = UE::Tasks::Launch(UE_SOURCE_LOCATION, [Frame]()
		{
			Frame->Canvas.Render(Frame->Bitmap, [](int N, const std::function<void(int)>& Job)
			{
				ParallelFor(N, [&Job](int32 I) { Job(I); });
			}, TaskPaintBands, 0);
		});
	}
}

int32 UWBP_TaskScreen::NativePaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
	FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const
{
	LayerId = Super::NativePaint(Args, AllottedGeometry, MyCullingRect, OutDrawElements, LayerId, InWidgetStyle, bParentEnabled);
	const float In = FMath::Clamp(OpenTime / TaskOpenSeconds, 0.f, 1.f);
	const float Ease = 1.f - FMath::Cube(1.f - In);
	FSlateDrawElement::MakeBox(OutDrawElements, ++LayerId, AllottedGeometry.ToPaintGeometry(), &ShadeBrush, ESlateDrawEffect::None, FLinearColor(0.f, 0.f, 0.f, 0.55f * Ease));

	FVector2D Pos;
	double Unit;
	PanelRect(AllottedGeometry, Pos, Unit);
	if (Picture && FramesShown > 0)
	{
		// slides up and grows the last bit as it opens
		const double Grow = 0.94 + 0.06 * Ease;
		const FVector2D Size(800.0 * Unit * Grow, 560.0 * Unit * Grow);
		const FVector2D At(Pos.X + 400.0 * Unit - Size.X * 0.5, Pos.Y + 280.0 * Unit - Size.Y * 0.5 + (1.0 - Ease) * 40.0 * Unit);
		FSlateDrawElement::MakeBox(OutDrawElements, ++LayerId,
			AllottedGeometry.ToPaintGeometry(FVector2f(Size), FSlateLayoutTransform(FVector2f(At))),
			&PictureBrush, ESlateDrawEffect::PreMultipliedAlpha, FLinearColor(Ease, Ease, Ease, Ease));
	}
	// the key line
	const FSlateFontInfo Font = FRocketYardUIBuilder::GameFont(FMath::Max(8, FMath::RoundToInt(14.0 * Unit)));
	const FText Line = INVTEXT("[E] / [Esc]  B\u0131rak");
	FSlateDrawElement::MakeText(OutDrawElements, ++LayerId,
		AllottedGeometry.ToPaintGeometry(FVector2f(300.f * Unit, 24.f * Unit), FSlateLayoutTransform(FVector2f(Pos.X + 338.0 * Unit, Pos.Y + 564.0 * Unit))),
		Line, Font, ESlateDrawEffect::None, RYStyle::WithAlpha(RYStyle::TextMain, Ease));
	return LayerId;
}

// ---------------------------------------------------------------------------------------------------------- input

static int32 TaskButton(const FPointerEvent& Event)
{
	const FKey Key = Event.GetEffectingButton();
	return Key == EKeys::RightMouseButton ? 2 : (Key == EKeys::MiddleMouseButton ? 1 : 0);
}

void UWBP_TaskScreen::FeedMouse(const FGeometry& Geometry, const FPointerEvent& Event)
{
	if (View)
	{
		FVector2D Pos;
		double Unit;
		PanelRect(Geometry, Pos, Unit);
		const FVector2D Local = Geometry.AbsoluteToLocal(Event.GetScreenSpacePosition());
		View->MouseMove((Local.X - Pos.X) / Unit, (Local.Y - Pos.Y) / Unit);
	}
}

FReply UWBP_TaskScreen::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (View && !bClosed)
	{
		FeedMouse(InGeometry, InMouseEvent);
		View->MouseDown(TaskButton(InMouseEvent));
		FlushInputs(true);
	}
	const TSharedPtr<SWidget> Me = GetCachedWidget();
	// G-65: the second button while the first is held (the lock: tension + pin). Taking the mouse again would first count
	// as losing it, and NativeOnMouseCaptureLost lets go of every held button.
	return Me.IsValid() && !Me->HasMouseCapture()
		? FReply::Handled().CaptureMouse(Me.ToSharedRef()).SetUserFocus(Me.ToSharedRef(), EFocusCause::Mouse)
		: FReply::Handled();
}

FReply UWBP_TaskScreen::NativeOnMouseButtonDoubleClick(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	return NativeOnMouseButtonDown(InGeometry, InMouseEvent); // fast clicking: every press counts
}

FReply UWBP_TaskScreen::NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (View && !bClosed)
	{
		FeedMouse(InGeometry, InMouseEvent);
		View->MouseUp(TaskButton(InMouseEvent));
		FlushInputs(true);
	}
	const bool bOther = InMouseEvent.IsMouseButtonDown(EKeys::LeftMouseButton) || InMouseEvent.IsMouseButtonDown(EKeys::RightMouseButton);
	return bOther ? FReply::Handled() : FReply::Handled().ReleaseMouseCapture();
}

FReply UWBP_TaskScreen::NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (!bClosed)
	{
		FeedMouse(InGeometry, InMouseEvent);
	}
	return FReply::Handled();
}

void UWBP_TaskScreen::NativeOnMouseCaptureLost(const FCaptureLostEvent& CaptureLostEvent)
{
	Super::NativeOnMouseCaptureLost(CaptureLostEvent);
	if (View && !bClosed)
	{
		View->MouseLost();
	}
}

FReply UWBP_TaskScreen::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();
	if (!InKeyEvent.IsRepeat() && (Key == EKeys::Escape || (Key == EKeys::E && OpenTime > 0.25f)))
	{
		CloseWindow(ERYWindowCloseReason::Escape);
	}
	return FReply::Handled();
}

FCursorReply UWBP_TaskScreen::NativeOnCursorQuery(const FGeometry& InGeometry, const FPointerEvent& InCursorEvent)
{
	return FCursorReply::Cursor(EMouseCursor::None); // the canvas draws the tool or the pointer
}

// ---------------------------------------------------------------------------------------------------------- tests

void UWBP_TaskScreen::Debug_SetBot(bool bOn)
{
	if (View)
	{
		View->bBot = bOn;
	}
}

FString UWBP_TaskScreen::Debug_GetState() const
{
	return Logic && View ? FString::Printf(TEXT("%d %d %d %d %d %d"), static_cast<int32>(Game), Logic->StepIndex, Logic->Outcome, Logic->Grade,
		View->HasResult() ? 1 : 0, FramesShown) : FString();
}

void UWBP_TaskScreen::Debug_Mouse(int32 Kind, float X, float Y, int32 Button)
{
	if (!View || bClosed)
	{
		return;
	}
	View->MouseMove(X, Y);
	if (Kind == 1)
	{
		View->MouseDown(Button);
	}
	else if (Kind == 2)
	{
		View->MouseUp(Button);
	}
	// the tick sends it (a call from the tests' Python would run the server RPC right here instead)
}

#include "UI/RYLoadingScreen.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "Misc/App.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/PackageName.h"
#include "MoviePlayer.h"
#include "RenderingThread.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "UObject/UObjectGlobals.h"
#include "UnrealClient.h"
#include "Widgets/SLeafWidget.h"

namespace
{
	const TCHAR* TimesSection = TEXT("RocketYard.LoadingTimes");
	const TCHAR* MenuMap = TEXT("Map_MainMenu");
	constexpr float MenuSeconds = 3.f, IslandSeconds = 20.f; // until this computer has loaded the map once
	constexpr float HoldSeconds = 0.35f, FadeSeconds = 0.45f;
	constexpr double SettleAtMost = 5.0, PlayerAtMost = 12.0;
	constexpr int32 CalmFramesWanted = 4;
	constexpr int32 OverEverything = 10000;
}

// ---------------------------------------------------------------------------------------------------------------------------------- the clock

FRYLoadingClock::FRYLoadingClock(double Now, float InExpected)
	: Start(Now), Last(Now), Expected(FMath::Max(0.5f, InExpected))
{
}

float FRYLoadingClock::ShareAt(float TimeShare)
{
	constexpr float Even = 0.6f;
	return TimeShare < Even ? FMath::Max(0.f, TimeShare) : 1.f - (1.f - Even) * FMath::Exp(-(TimeShare - Even) / (1.f - Even));
}

void FRYLoadingClock::SetLoaded()
{
	FScopeLock Guard(&Lock);
	bLoaded = true;
}

float FRYLoadingClock::Advance(double Now)
{
	FScopeLock Guard(&Lock);
	const float Step = FMath::Clamp(static_cast<float>(Now - Last), 0.f, 0.05f); // a long frame must not swallow the end
	Last = FMath::Max(Last, Now);
	const float Target = bLoaded ? AllMarks : UprightMarks * FMath::Min(0.99f, ShareAt(static_cast<float>(Now - Start) / Expected));
	const float Speed = Shown < UprightMarks ? 7.f : 2.8f; // marks a second
	Shown = FMath::Max(Shown, FMath::Min(Target, Shown + Speed * Step));
	if (Shown >= AllMarks)
	{
		Rest += Step;
	}
	return Shown;
}

float FRYLoadingClock::GetOpacity() const
{
	FScopeLock Guard(&Lock);
	return 1.f - FMath::SmoothStep(0.f, 1.f, (Rest - HoldSeconds) / FadeSeconds);
}

// ----------------------------------------------------------------------------------------------------------------------------------- the wall

/** Draws only with what it holds itself: while a map loads it is painted outside the game thread */
class SRYLoadingWall : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SRYLoadingWall) {}
	SLATE_END_ARGS()

	void Construct(const FArguments&, TSharedRef<FRYLoadingClock> InClock, UTexture2D* InWall, UTexture2D* InMarks)
	{
		Clock = InClock;
		auto Fill = [](FSlateBrush& Brush, UTexture2D* Picture)
		{
			Brush.DrawAs = Picture ? ESlateBrushDrawType::Image : ESlateBrushDrawType::NoDrawType;
			Brush.SetResourceObject(Picture);
		};
		Fill(WallBrush, InWall);
		Fill(MarksBrush, InMarks);
		SetCanTick(false);
		ForceVolatile(true);
	}

	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920.0, 1080.0); }

	// what lies under it cannot be seen, so it must not be clicked
	virtual FReply OnMouseButtonDown(const FGeometry&, const FPointerEvent&) override { return FReply::Handled(); }
	virtual FReply OnMouseButtonUp(const FGeometry&, const FPointerEvent&) override { return FReply::Handled(); }

	virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const override
	{
		const float Shown = Clock->Advance(FPlatformTime::Seconds());
		const float Opacity = Clock->GetOpacity();
		const FVector2f Size(Geometry.GetLocalSize());
		FSlateDrawElement::MakeBox(Out, Layer, Geometry.ToPaintGeometry(), FCoreStyle::Get().GetBrush("WhiteBrush"), ESlateDrawEffect::None, FLinearColor(0.f, 0.f, 0.f, Opacity));

		// the lamp is not quite steady: something moves even when a load takes much longer than the last one
		const float Lamp = 0.93f + 0.07f * FMath::PerlinNoise1D(static_cast<float>(FMath::Fmod(FPlatformTime::Seconds(), 1000.0)) * 1.6f);
		const float Cover = FMath::Max(Size.X / 1920.f, Size.Y / 1080.f);
		const FVector2f WallSize(1920.f * Cover, 1080.f * Cover);
		FSlateDrawElement::MakeBox(Out, Layer + 1, Geometry.ToPaintGeometry(WallSize, FSlateLayoutTransform((Size - WallSize) * 0.5f)), &WallBrush, ESlateDrawEffect::None, FLinearColor(Lamp, Lamp, Lamp, Opacity));

		const float Unit = FMath::Min(Size.X / 1920.f, Size.Y / 1080.f);
		for (int32 Mark = 0; Mark < FRYLoadingClock::AllMarks && Shown > Mark; ++Mark)
		{
			DrawMark(Out, Layer + 2 + Mark, Geometry, Size * 0.5f, Unit, Mark, FMath::Min(1.f, Shown - Mark), Opacity);
		}
		return Layer + 2 + FRYLoadingClock::AllMarks;
	}

private:
	/** One mark up to Part of its length. It is scraped in several pulls, and where the tool is just now it is not deep yet */
	void DrawMark(FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geometry, const FVector2f& Middle, float Unit, int32 Mark, float Part, float Opacity) const
	{
		// T_Loading_Marks (make_loading_g364.py): 1024 x 512 units, the upright ones beside each other, then the one across
		const bool bAcross = Mark == FRYLoadingClock::UprightMarks;
		const FVector2f Sheet(1024.f, 512.f), Room = bAcross ? FVector2f(512.f, 256.f) : FVector2f(128.f, 400.f), Corner(Mark * 128.f, 0.f);
		const FVector2f At = Middle + (FVector2f(bAcross ? 0.f : (Mark - 1.5f) * 84.f, 0.f) - Room * 0.5f) * Unit;

		const int32 Pulls = bAcross ? 1 : 4;
		const float Pull = FMath::Min(Part * Pulls, Pulls - UE_KINDA_SMALL_NUMBER);
		const float Reach = Part >= 1.f ? 1.f : (FMath::FloorToFloat(Pull) + FMath::SmoothStep(0.f, 1.f, FMath::Frac(Pull) * 1.2f)) / Pulls;

		constexpr int32 TipSteps = 8;
		constexpr float TipLength = 0.07f;
		auto Piece = [&](float From, float To, float Depth)
		{
			From = FMath::Clamp(From, 0.f, 1.f);
			To = FMath::Clamp(To, 0.f, 1.f);
			if (To <= From)
			{
				return;
			}
			const FVector2f A = bAcross ? FVector2f(From, 0.f) : FVector2f(0.f, From), B = bAcross ? FVector2f(To, 1.f) : FVector2f(1.f, To);
			MarksBrush.SetUVRegion(FBox2f((Corner + A * Room) / Sheet, (Corner + B * Room) / Sheet));
			FSlateDrawElement::MakeBox(Out, Layer, Geometry.ToPaintGeometry((B - A) * Room * Unit, FSlateLayoutTransform(At + A * Room * Unit)), &MarksBrush,
				ESlateDrawEffect::NoPixelSnapping, FLinearColor(0.61f, 0.61f, 0.61f, Opacity * Depth));
		};
		const float Tip = Part >= 1.f ? 1.f : Reach - TipLength;
		Piece(0.f, Tip, 1.f);
		for (int32 i = 0; i < TipSteps && Part < 1.f; ++i)
		{
			Piece(Tip + TipLength * i / TipSteps, Tip + TipLength * (i + 1) / TipSteps, 1.f - (i + 0.5f) / TipSteps);
		}
	}

	TSharedPtr<FRYLoadingClock> Clock;
	FSlateBrush WallBrush;
	mutable FSlateBrush MarksBrush;
};

// --------------------------------------------------------------------------------------------------------------------------------- when it is there

bool URYLoadingScreen::ShouldCreateSubsystem(UObject* Outer) const
{
	return FApp::CanEverRender() && !IsRunningDedicatedServer() && !IsRunningCommandlet() && Super::ShouldCreateSubsystem(Outer);
}

void URYLoadingScreen::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	WallPicture = LoadObject<UTexture2D>(nullptr, TEXT("/Game/UI/Loading/T_Loading_Wall.T_Loading_Wall"));
	MarksPicture = LoadObject<UTexture2D>(nullptr, TEXT("/Game/UI/Loading/T_Loading_Marks.T_Loading_Marks"));
	if (IsMoviePlayerEnabled())
	{
		// the movie player waits for the same call and was there first; who came last is called first, so it finds the screen ready
		FCoreUObjectDelegates::PreLoadMap.AddUObject(this, &URYLoadingScreen::OnPreLoadMap);
	}
	else if (!FApp::IsUnattended())
	{
		FCoreUObjectDelegates::PreLoadMapWithContext.AddUObject(this, &URYLoadingScreen::OnPreLoadMapInEditor);
	}
	FWorldDelegates::OnSeamlessTravelStart.AddUObject(this, &URYLoadingScreen::OnSeamlessTravel);
	FWorldDelegates::OnPostWorldInitialization.AddUObject(this, &URYLoadingScreen::OnWorldMade);
	FCoreUObjectDelegates::PostLoadMapWithWorld.AddUObject(this, &URYLoadingScreen::OnPostLoadMap);
}

void URYLoadingScreen::Deinitialize()
{
	FCoreUObjectDelegates::PreLoadMap.RemoveAll(this);
	FCoreUObjectDelegates::PreLoadMapWithContext.RemoveAll(this);
	FCoreUObjectDelegates::PostLoadMapWithWorld.RemoveAll(this);
	FWorldDelegates::OnSeamlessTravelStart.RemoveAll(this);
	FWorldDelegates::OnPostWorldInitialization.RemoveAll(this);
	Uncover();
	Super::Deinitialize();
}

void URYLoadingScreen::Begin(const FString& MapName)
{
	if (Clock && !bLoaded)
	{
		return; // sent on from one map to the next: still the same wait
	}
	Uncover();
	Loading = FPackageName::GetShortName(UWorld::RemovePIEPrefix(MapName));
	float Expected = Loading == MenuMap ? MenuSeconds : IslandSeconds;
	GConfig->GetFloat(TimesSection, *Loading, Expected, GGameUserSettingsIni);
	StartedAt = FPlatformTime::Seconds();
	ArrivedAt = 0.0;
	CalmFrames = 0;
	bLoaded = false;
	bSeamless = false;
	Clock = MakeShared<FRYLoadingClock>(StartedAt, Expected);
}

TSharedRef<SRYLoadingWall> URYLoadingScreen::MakeWall() const
{
	return SNew(SRYLoadingWall, Clock.ToSharedRef(), WallPicture.Get(), MarksPicture.Get());
}

void URYLoadingScreen::OnPreLoadMap(const FString& MapName)
{
	if (!GIsRunning)
	{
		return; // the game itself is starting: nobody has pressed anything yet, and the engine is not ready to draw for long
	}
	Begin(MapName);
	SetUpMovie();
}

void URYLoadingScreen::SetUpMovie() const
{
	FLoadingScreenAttributes Screen;
	Screen.WidgetLoadingScreen = MakeWall();
	Screen.bAutoCompleteWhenLoadingCompletes = true;
	Screen.bMoviesAreSkippable = false;
	GetMoviePlayer()->SetupLoadingScreen(Screen);
}

void URYLoadingScreen::OnPreLoadMapInEditor(const FWorldContext& Context, const FString& MapName)
{
	if (Context.OwningGameInstance != GetGameInstance())
	{
		return;
	}
	// no movie player inside the editor: at least the wall is there at once, the marks come when frames do
	Begin(MapName);
	Cover();
	const UGameViewportClient* Viewport = GetGameInstance()->GetGameViewportClient();
	if (const TSharedPtr<SWindow> Window = Viewport ? Viewport->GetWindow() : nullptr)
	{
		FSlateApplication::Get().ForceRedrawWindow(Window.ToSharedRef());
	}
}

void URYLoadingScreen::OnSeamlessTravel(UWorld* World, const FString& MapName)
{
	if (World && World->GetGameInstance() == GetGameInstance())
	{
		Begin(MapName); // the game goes on drawing on this way
		bSeamless = true;
		Cover();
	}
}

void URYLoadingScreen::OnWorldMade(UWorld* World, const FWorldInitializationValues)
{
	// The movie player stops at the same call as OnPostLoadMap and asked for it after this did; asked for again now, this comes before it
	if (Clock && !bLoaded && World && World->IsGameWorld())
	{
		if (bSeamless && IsMoviePlayerEnabled() && !GetMoviePlayer()->IsMovieCurrentlyPlaying() && FPackageName::GetShortName(World->GetOutermost()->GetName()) == Loading)
		{
			// the way there went by smoothly, but bringing the island to life takes a few seconds in one go
			SetUpMovie();
			GetMoviePlayer()->PlayMovie();
		}
		FCoreUObjectDelegates::PostLoadMapWithWorld.RemoveAll(this);
		FCoreUObjectDelegates::PostLoadMapWithWorld.AddUObject(this, &URYLoadingScreen::OnPostLoadMap);
	}
}

void URYLoadingScreen::OnPostLoadMap(UWorld* World)
{
	if (!Clock || !World || World->GetGameInstance() != GetGameInstance())
	{
		return;
	}
	const double Before = FPlatformTime::Seconds();
	UGameViewportClient* Viewport = GetGameInstance()->GetGameViewportClient();
	if (IsMoviePlayerEnabled() && GetMoviePlayer()->IsMovieCurrentlyPlaying() && Viewport && Viewport->Viewport)
	{
		// the first picture of a map takes long: it is drawn now, unseen, as long as the marks still move
		for (int32 i = 0; i < 2; ++i)
		{
			Viewport->Viewport->Draw(false);
			FlushRenderingCommands();
		}
		if (bSeamless)
		{
			GetMoviePlayer()->WaitForMovieToFinish(); // started here, so nobody else ends it
		}
	}
	ArrivedAt = FPlatformTime::Seconds();
	UE_LOG(LogTemp, Log, TEXT("[Loading] first picture %.1f s"), ArrivedAt - Before);
	Cover();
}

void URYLoadingScreen::Cover()
{
	UGameViewportClient* Viewport = GetGameInstance() ? GetGameInstance()->GetGameViewportClient() : nullptr;
	if (!Viewport)
	{
		return;
	}
	if (Wall)
	{
		Viewport->RemoveViewportWidgetContent(Wall.ToSharedRef());
	}
	Wall = MakeWall();
	Viewport->AddViewportWidgetContent(Wall.ToSharedRef(), OverEverything);
	if (!Ticker.IsValid())
	{
		Ticker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &URYLoadingScreen::Tick));
	}
}

void URYLoadingScreen::Uncover()
{
	if (Wall)
	{
		if (UGameViewportClient* Viewport = GetGameInstance() ? GetGameInstance()->GetGameViewportClient() : nullptr)
		{
			Viewport->RemoveViewportWidgetContent(Wall.ToSharedRef());
		}
		Wall.Reset();
	}
	if (Ticker.IsValid())
	{
		FTSTicker::RemoveTicker(Ticker);
		Ticker.Reset();
	}
	Clock.Reset();
}

bool URYLoadingScreen::HasSettled(float DeltaSeconds)
{
	const double Here = FPlatformTime::Seconds() - ArrivedAt;
	CalmFrames = DeltaSeconds < 0.1f ? CalmFrames + 1 : 0;
	const APlayerController* Player = GetGameInstance()->GetFirstLocalPlayerController();
	const bool bPlayer = Loading == MenuMap || (Player && Player->GetPawn());
	return (bPlayer || Here > PlayerAtMost) && (CalmFrames >= CalmFramesWanted || Here > SettleAtMost);
}

bool URYLoadingScreen::Tick(float DeltaSeconds)
{
	if (!Clock)
	{
		Ticker.Reset();
		return false;
	}
	if (!bLoaded && ArrivedAt > 0.0 && HasSettled(DeltaSeconds))
	{
		bLoaded = true;
		Clock->SetLoaded();
		const float Took = static_cast<float>(FPlatformTime::Seconds() - StartedAt);
		float Before = Took;
		GConfig->GetFloat(TimesSection, *Loading, Before, GGameUserSettingsIni);
		GConfig->SetFloat(TimesSection, *Loading, FMath::Lerp(Before, Took, 0.6f), GGameUserSettingsIni);
		UE_LOG(LogTemp, Log, TEXT("[Loading] %s: %.1f s, the map itself %.1f s"), *Loading, Took, ArrivedAt - StartedAt);
	}
	if (bLoaded && Clock->IsOver())
	{
		Ticker.Reset(); // returning false takes it away
		Uncover();
		return false;
	}
	return true;
}

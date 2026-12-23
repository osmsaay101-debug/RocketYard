// G-65: the cell lock is picked with real mouse events through Slate: the right button stays down (the tension) while the
// left one lifts every pin. The screen used to lose the first button when the second was pressed.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.TaskMouse; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Blueprint/UserWidget.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "Layout/WidgetPath.h"
#include "UI/TaskScreen/RYTaskLockPick.h"
#include "UI/WBP_TaskScreen.h"
#include "Widgets/SWindow.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYTaskMouseTest, "RocketYard.TaskMouse", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYTaskMouseTest::RunTest(const FString& Parameters)
{
	UWorld* World = nullptr;
	for (const FWorldContext& Context : GEngine->GetWorldContexts())
	{
		World = World ? World : Context.World();
	}
	if (!TestTrue(TEXT("Slate and a world are there"), FSlateApplication::IsInitialized() && World != nullptr))
	{
		return false;
	}
	FSlateApplication& Slate = FSlateApplication::Get();
	UWBP_TaskScreen* Screen = CreateWidget<UWBP_TaskScreen>(World);
	if (!TestNotNull(TEXT("The screen"), Screen) || !TestTrue(TEXT("The lock starts"), Screen->SetupTask(nullptr, nullptr, ERYTask::LockPick, 7, {60.f})))
	{
		return false;
	}
	const RYLockPick::FLogic& Lock = *static_cast<const RYLockPick::FLogic*>(Screen->Debug_GetLogic());
	const TSharedRef<SWidget> Widget = Screen->TakeWidget();
	const TSharedRef<SWindow> Window = SNew(SWindow).ClientSize(FVector2D(1280.0, 720.0)).SizingRule(ESizingRule::FixedSize)
		.ActivationPolicy(EWindowActivationPolicy::Never).FocusWhenFirstShown(false)[Widget];
	Slate.AddWindow(Window, true);

	TSet<FKey> Held;
	FGeometry Geometry;
	auto Path = [&]()
	{
		FWidgetPath P;
		Slate.GeneratePathToWidgetUnchecked(Widget, P);
		// as the hit test gives it: with a place for the pointer at every level
		TArray<FWidgetAndPointer> Levels;
		for (int32 i = 0; i < P.Widgets.Num(); ++i)
		{
			Levels.Add(FWidgetAndPointer(P.Widgets[i]));
		}
		return FWidgetPath(Levels);
	};
	auto Wait = [&](int32 Steps)
	{
		for (int32 i = 0; i < Steps; ++i)
		{
			Widget->Tick(Geometry, 0.0, 1.f / 60.f);
		}
	};
	auto Button = [&](const FKey& Key, bool bDown)
	{
		bDown ? (void)Held.Add(Key) : (void)Held.Remove(Key); // like Slate: the set is the buttons down after this event
		const FVector2D At = Geometry.LocalToAbsolute(Geometry.GetLocalSize() * 0.5);
		const FPointerEvent Event(FSlateApplicationBase::CursorPointerIndex, At, At, Held, Key, 0.f, FModifierKeysState());
		bDown ? (void)Slate.RoutePointerDownEvent(Path(), Event) : (void)Slate.RoutePointerUpEvent(Path(), Event);
	};
	const FWidgetPath First = Path();
	if (TestTrue(TEXT("The screen is in a window"), First.IsValid()))
	{
		Geometry = First.Widgets.Last().Geometry;
		AddInfo(FString::Printf(TEXT("the screen is %s"), *Geometry.GetLocalSize().ToString()));
		Wait(30);
		Button(EKeys::RightMouseButton, true);
		TestTrue(TEXT("The right button holds the tension"), Lock.bTension);
		Wait(40);
		for (int32 Pin = 0; Pin < RYLockPick::NumPins && Lock.Outcome == 0; ++Pin)
		{
			// the pick is over the pin (a press also reads the pointer's own place, so it goes back right after)
			Screen->Debug_Mouse(0, RYLockPick::PinX(Pin), 460.f, 0);
			Wait(60);
			Button(EKeys::LeftMouseButton, true);
			if (!TestTrue(FString::Printf(TEXT("Pin %d: both buttons are down"), Pin + 1), Lock.bTension && Lock.bHold))
			{
				break;
			}
			TestEqual(FString::Printf(TEXT("Pin %d is the one pushed"), Pin + 1), Lock.Active, Pin);
			for (int32 i = 0; i < 300 && !(Lock.IsNear(Pin) && Lock.Pins[Pin].L >= Lock.Pins[Pin].Ok - 1.0); ++i)
			{
				Wait(1);
			}
			Button(EKeys::LeftMouseButton, false);
			TestTrue(FString::Printf(TEXT("Pin %d is set"), Pin + 1), Lock.Pins[Pin].bSet);
			TestTrue(FString::Printf(TEXT("Pin %d: the tension stays"), Pin + 1), Lock.bTension);
			Wait(20);
		}
		TestEqual(TEXT("The lock is open"), Lock.Outcome, 1);
		TestEqual(TEXT("Without a force"), Lock.Miss, 0);
		if (Held.Contains(EKeys::LeftMouseButton))
		{
			Button(EKeys::LeftMouseButton, false);
		}
		Button(EKeys::RightMouseButton, false);
		TestFalse(TEXT("The mouse is free again"), Widget->HasMouseCapture());
	}
	Slate.DestroyWindowImmediately(Window);
	return true;
}

#endif

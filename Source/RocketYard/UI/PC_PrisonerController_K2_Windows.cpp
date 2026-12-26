// Window manager of the local player (F2-04).
// One window at a time; a window the server opens while another is up waits in a queue.
// Only the manager changes input mode and mouse cursor. ESC closes the top window, shock or knockdown closes all.

#include "UI/PC_PrisonerController_K2.h"
#include "Blueprint/UserWidget.h"
#include "Engine/World.h"
#include "Player/CH_Prisoner.h"
#include "UI/RYWindow.h"
#include "UI/WBP_MainHUDBase.h"

bool APC_PrisonerController_K2::OpenWindow(UUserWidget* Window, int32 ZOrder, bool bGameAndUI, float TimeoutSeconds)
{
	if (!Window || !IsLocalController())
	{
		return false;
	}
	PruneWindows();
	if (OpenWindows.Num() > 0)
	{
		return false;
	}
	// HUD panels (inventory, pause, upgrade bench) count as windows too: only one thing is open
	if (ActiveHUD)
	{
		ActiveHUD->CloseAllPanels();
	}
	if (!Window->IsInViewport())
	{
		Window->AddToViewport(ZOrder);
	}
	FOpenWindow& Entry = OpenWindows.AddDefaulted_GetRef();
	Entry.Widget = Window;
	Entry.bGameAndUI = bGameAndUI;
	Entry.Deadline = TimeoutSeconds > 0.f && GetWorld() ? GetWorld()->GetTimeSeconds() + TimeoutSeconds : 0.0;
	RefreshWindowInput();
	return true;
}

bool APC_PrisonerController_K2::QueueWindowIfBusy(TFunction<void()>&& Open)
{
	PruneWindows();
	if (OpenWindows.Num() == 0)
	{
		return false;
	}
	PendingWindows.Add(MoveTemp(Open));
	return true;
}

bool APC_PrisonerController_K2::IsWindowOpen() const
{
	for (const FOpenWindow& Entry : OpenWindows)
	{
		if (Entry.Widget.IsValid() && Entry.Widget->IsInViewport())
		{
			return true;
		}
	}
	return false;
}

int32 APC_PrisonerController_K2::GetOpenWindowCount() const
{
	int32 Count = 0;
	for (const FOpenWindow& Entry : OpenWindows)
	{
		Count += (Entry.Widget.IsValid() && Entry.Widget->IsInViewport()) ? 1 : 0;
	}
	return Count;
}

UUserWidget* APC_PrisonerController_K2::GetTopWindow() const
{
	for (int32 i = OpenWindows.Num() - 1; i >= 0; --i)
	{
		if (OpenWindows[i].Widget.IsValid() && OpenWindows[i].Widget->IsInViewport())
		{
			return OpenWindows[i].Widget.Get();
		}
	}
	return nullptr;
}

void APC_PrisonerController_K2::CloseWindowEntry(UUserWidget* Window, ERYWindowCloseReason Reason)
{
	if (!Window)
	{
		return;
	}
	if (IRYWindow* Managed = Cast<IRYWindow>(Window))
	{
		Managed->CloseWindow(Reason);
	}
	else
	{
		Window->RemoveFromParent();
		NotifyWindowClosed(Window);
	}
}

void APC_PrisonerController_K2::CloseTopWindow()
{
	UUserWidget* Top = GetTopWindow();
	if (!Top)
	{
		return;
	}
	if (const IRYWindow* Managed = Cast<IRYWindow>(Top))
	{
		if (!Managed->CanEscapeClose())
		{
			return;
		}
	}
	CloseWindowEntry(Top, ERYWindowCloseReason::Escape);
}

void APC_PrisonerController_K2::CloseAllWindows()
{
	PendingWindows.Empty();
	TArray<UUserWidget*> ToClose;
	for (const FOpenWindow& Entry : OpenWindows)
	{
		if (Entry.Widget.IsValid())
		{
			ToClose.Add(Entry.Widget.Get());
		}
	}
	for (int32 i = ToClose.Num() - 1; i >= 0; --i)
	{
		CloseWindowEntry(ToClose[i], ERYWindowCloseReason::Forced);
	}
	if (ActiveHUD)
	{
		ActiveHUD->CloseAllPanels();
	}
	RefreshWindowInput();
}

void APC_PrisonerController_K2::NotifyWindowClosed(UUserWidget* Window)
{
	if (Window)
	{
		OpenWindows.RemoveAll([Window](const FOpenWindow& Entry) { return Entry.Widget.Get() == Window; });
	}
	RefreshWindowInput();
}

void APC_PrisonerController_K2::ReleaseWindow(APlayerController* PC, UUserWidget* Window)
{
	if (APC_PrisonerController_K2* Manager = Cast<APC_PrisonerController_K2>(PC))
	{
		Manager->NotifyWindowClosed(Window);
	}
	else if (PC)
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}
}

void APC_PrisonerController_K2::PruneWindows()
{
	OpenWindows.RemoveAll([](const FOpenWindow& Entry) { return !Entry.Widget.IsValid() || !Entry.Widget->IsInViewport(); });
}

void APC_PrisonerController_K2::RefreshWindowInput()
{
	if (!IsLocalController())
	{
		return;
	}
	PruneWindows();
	if (OpenWindows.Num() > 0)
	{
		const FOpenWindow& Top = OpenWindows.Last();
		FocusWidgetUI(Top.Widget.Get(), Top.bGameAndUI);
		return;
	}
	// A HUD panel sets its own mode when it opens; leave it alone while one is still open
	if (ActiveHUD && ActiveHUD->IsAnyPanelOpen())
	{
		return;
	}
	SetInputMode(FInputModeGameOnly());
	SetShowMouseCursor(false);
}

void APC_PrisonerController_K2::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);
	if (!IsLocalController() || !GetWorld())
	{
		return;
	}

	// Shocked or knocked down: every window closes and tells the server it was cancelled
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	const bool bStunned = Prisoner && Prisoner->IsTased();
	if (bStunned && !bWasStunned)
	{
		CloseAllWindows();
	}
	bWasStunned = bStunned;
	UpdatePreGame(); // G-170

	const double Now = GetWorld()->GetTimeSeconds();
	TArray<UUserWidget*> Expired;
	for (const FOpenWindow& Entry : OpenWindows)
	{
		if (Entry.Widget.IsValid() && Entry.Deadline > 0.0 && Now >= Entry.Deadline)
		{
			Expired.Add(Entry.Widget.Get());
		}
	}
	for (UUserWidget* Window : Expired)
	{
		CloseWindowEntry(Window, ERYWindowCloseReason::Timeout);
	}

	if (!bStunned && PendingWindows.Num() > 0 && !IsWindowOpen())
	{
		TFunction<void()> Next = MoveTemp(PendingWindows[0]);
		PendingWindows.RemoveAt(0);
		Next();
	}
}

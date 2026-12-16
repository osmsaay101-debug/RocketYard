#include "UI/PC_MainMenuController_K2.h"
#include "Blueprint/UserWidget.h"
#include "UI/WBP_MainMenuBase.h"

void APC_MainMenuController_K2::BeginPlay()
{
	Super::BeginPlay();

	if (IsLocalController() && !MainMenuClass)
	{
		MainMenuClass = LoadClass<UWBP_MainMenuBase>(nullptr, TEXT("/Game/UI/WBP_MainMenu.WBP_MainMenu_C"));
	}

	if (IsLocalController() && MainMenuClass && !ActiveMainMenu)
	{
		ActiveMainMenu = CreateWidget<UWBP_MainMenuBase>(this, MainMenuClass);
		if (ActiveMainMenu)
		{
			ActiveMainMenu->AddToViewport(0);
			FInputModeUIOnly Mode;
			Mode.SetWidgetToFocus(ActiveMainMenu->TakeWidget());
			Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
			SetInputMode(Mode);
			SetShowMouseCursor(true);
		}
	}
}

#include "UI/GM_MainMenu_K2.h"
#include "UI/PC_MainMenuController_K2.h"

AGM_MainMenu_K2::AGM_MainMenu_K2()
{
	PlayerControllerClass = APC_MainMenuController_K2::StaticClass();
	DefaultPawnClass = nullptr;
}

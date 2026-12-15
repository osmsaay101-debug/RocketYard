#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "RYWindow.generated.h"

/** Why the window manager closes a window (F2-04) */
UENUM(BlueprintType)
enum class ERYWindowCloseReason : uint8
{
	Escape,		// the player pressed ESC
	Timeout,	// the window's time ran out
	Forced		// the player was shocked or knocked down, or another screen took over
};

UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class URYWindow : public UInterface
{
	GENERATED_BODY()
};

/**
 * A window the player controller's window manager can close (APC_PrisonerController_K2::OpenWindow).
 * CloseWindow does what closing by hand does, including telling the server it was cancelled,
 * and ends with APC_PrisonerController_K2::ReleaseWindow.
 */
class ROCKETYARD_API IRYWindow
{
	GENERATED_BODY()

public:
	virtual void CloseWindow(ERYWindowCloseReason Reason) = 0;

	/** False for screens ESC must not close (match end) */
	virtual bool CanEscapeClose() const { return true; }
};

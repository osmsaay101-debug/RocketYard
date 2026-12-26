// G-174: the tool squares and the bag are not on the screen all the time: [Tab] shows both and takes both away, the squares come up for a
// moment when he takes or chooses a tool, and a forgotten bag closes by itself
// Part of UWBP_MainHUDBase

#include "UI/WBP_MainHUDInternal.h"

namespace
{
	constexpr float DockSeconds = 3.5f;
	constexpr float DockFade = 0.4f;
	constexpr float BagSeconds = 10.f;
}

float UWBP_MainHUDBase::ToolDockAlpha(float SecondsLeft, bool bBag, bool bGame)
{
	return bGame ? 0.f : bBag ? 1.f : FMath::Clamp(SecondsLeft / DockFade, 0.f, 1.f);
}

void UWBP_MainHUDBase::ShowToolDock()
{
	ToolDockLeft = DockSeconds;
}

bool UWBP_MainHUDBase::IsToolDockShown() const
{
	return ToolDockAlpha(ToolDockLeft, bIsInventoryOpen, bAtGameTable) > 0.f;
}

void UWBP_MainHUDBase::TickToolDock(float DeltaTime)
{
	if (bIsInventoryOpen)
	{
		const FVector2D MouseAt = FSlateApplication::IsInitialized() ? FSlateApplication::Get().GetCursorPos() : BagCursor;
		if (bIsDraggingItem || bIsSplitPopupOpen || !MouseAt.Equals(BagCursor, 1.0))
		{
			BagCursor = MouseAt;
			BagIdle = 0.f;
		}
		else if ((BagIdle += DeltaTime) >= BagSeconds)
		{
			SetInventoryOpen(false);
		}
	}

	ToolDockLeft = FMath::Max(0.f, ToolDockLeft - DeltaTime);
	if (ToolDockRow)
	{
		// Hidden, not Collapsed: the quota bar keeps its place beside it (FitQuotaBar)
		const float Alpha = ToolDockAlpha(ToolDockLeft, bIsInventoryOpen, bAtGameTable);
		const ESlateVisibility Now = Alpha > 0.f ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Hidden;
		if (ToolDockRow->GetVisibility() != Now)
		{
			ToolDockRow->SetVisibility(Now);
		}
		if (ToolDockRow->GetRenderOpacity() != Alpha)
		{
			ToolDockRow->SetRenderOpacity(Alpha);
		}
	}
}

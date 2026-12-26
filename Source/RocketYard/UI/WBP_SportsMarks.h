#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "WBP_SportsMarks.generated.h"

class UCOMP_Sports;

/** G-188: over the heads of the others while he has the ball: who is free, who is covered and whom the pass goes to; in a match also his own team, and who calls for it */
UCLASS()
class ROCKETYARD_API UWBP_SportsMarks : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(Transient)
	TObjectPtr<UCOMP_Sports> Sports;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual int32 NativePaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect, FSlateWindowElementList& OutDrawElements,
		int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override;
};

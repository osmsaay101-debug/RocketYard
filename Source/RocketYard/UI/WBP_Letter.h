// Rocket Yard - G-310, G-311: a letter held before the eyes (ACellLetter). Built in code.
#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Intro/CellLetter.h"
#include "UI/RYWindow.h"
#include "WBP_Letter.generated.h"

UCLASS()
class ROCKETYARD_API UWBP_Letter : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** bLearnt: he has just learnt to pick locks from it. Before it goes on the screen */
	void Init(ERYLetter InKind, bool bInLearnt) { Kind = InKind; bLearnt = bInLearnt; }

	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

private:
	ERYLetter Kind = ERYLetter::Cell;
	bool bLearnt = false;
	bool bClosed = false;
};

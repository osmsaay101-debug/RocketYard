// Rocket Yard - G-350: the rocket journal of the hidden workshop held open (ACellLetter, ERYLetter::Journal): how the rocket is built, where the money
// and the parts come from, and the twelve parts with what they cost this team and how far each one is. Built in code.
#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "WBP_Journal.generated.h"

class UCanvasPanel;

UCLASS()
class ROCKETYARD_API UWBP_Journal : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** Two pages lie open at a time */
	static int32 CountSpreads();

	/** What is written on a page: the numbers in it come from the game's tables. Page 0 is the first left one */
	static FString TitleOf(int32 Page);
	static FString TextOf(int32 Page);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI") // -1 = back, 1 = on
	void Turn(int32 By);
	int32 GetSpread() const { return Spread; }

	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

private:
	void Write();
	void WritePage(int32 Page, float Left);
	void WriteParts(int32 First, float Left, float Top);

	/** Everything written on the two pages; empty again before the next two */
	UPROPERTY(Transient)
	TObjectPtr<UCanvasPanel> Ink;

	UPROPERTY(Transient)
	TObjectPtr<class UTextBlock> Txt_Back;

	UPROPERTY(Transient)
	TObjectPtr<class UTextBlock> Txt_On;

	int32 Spread = 0;
	bool bClosed = false;
};

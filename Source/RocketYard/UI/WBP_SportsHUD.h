// Rocket Yard — G-179: the score, the clock and the referee's words at the top of the screen while a match goes on (the scrap look, G-154)

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Sports/SportsScoreboard.h"
#include "Tactile/RYTactileStation.h"
#include "UI/RYTextCache.h"
#include "WBP_SportsHUD.generated.h"

class UBorder;
class UTextBlock;

UCLASS()
class ROCKETYARD_API UWBP_SportsHUD : public UUserWidget
{
	GENERATED_BODY()

public:
	/** Before it is shown */
	UPROPERTY(Transient)
	TObjectPtr<ASportsScoreboard> Board;

	void Add(ERYMatchNews News, int32 Team, const APlayerState* Who, int32 Number);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	void Say(const FString& Line, ERYTactileHudTone Tone, float Seconds);

	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_Red;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_Blue;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_Clock;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_Under;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_Big;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_News;
	UPROPERTY(Transient) TObjectPtr<UBorder> NewsLine;

	FRYTextCache TextCache;
	FString Line;
	ERYTactileHudTone LineTone = ERYTactileHudTone::Neutral;
	float LineFor = 0.f;
};

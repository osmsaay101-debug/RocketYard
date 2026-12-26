// Rocket Yard - G-170: the names over the other players' heads, small and always the same size on the screen, with a little sound wave
// beside the name of whoever speaks. One widget of the local player draws them all: at most seven texts that only move, and a line of
// sight for those in range a few times a second. Who is behind a wall or hides in the corn has no name here: it must not give him away.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYTextCache.h"
#include "WBP_NameTags.generated.h"

class ACH_Prisoner;
class UCanvasPanel;
class UHorizontalBox;
class UImage;
class UTextBlock;

/** One name on the screen */
USTRUCT()
struct FRYNameTag
{
	GENERATED_BODY()

	UPROPERTY(Transient) TObjectPtr<UHorizontalBox> Row;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Name;
	UPROPERTY(Transient) TArray<TObjectPtr<UImage>> Wave;
	TWeakObjectPtr<ACH_Prisoner> Who;
	/** From his feet to the place of the name, smoothed: a walking head nods */
	FVector Up = FVector::ZeroVector;
	float Alpha = 0.f;
	bool bSeen = false;
	bool bSpeaks = false;
};

UCLASS()
class ROCKETYARD_API UWBP_NameTags : public UUserWidget
{
	GENERATED_BODY()

public:
	/** How much of his name is on this screen: 0 nothing .. 1 all of it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|NameTag")
	float GetNameAlpha(const ACH_Prisoner* Who) const;

	/** The sound wave beside his name is lit */
	UFUNCTION(BlueprintPure, Category = "RocketYard|NameTag")
	bool ShowsSpeaking(const ACH_Prisoner* Who) const;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	const FRYNameTag* Find(const ACH_Prisoner* Who) const;
	FRYNameTag& TagFor(ACH_Prisoner* Who);
	/** Who is here, who is in sight, who speaks */
	void LookRound(const ACH_Prisoner* Me, const FVector& Eye);
	bool CanSee(const FVector& Eye, const ACH_Prisoner& Who, const TArray<const AActor*>& People) const;
	void Place(FRYNameTag& Tag, const FVector& Eye, const FVector2D& Screen, float Dt);

	UPROPERTY(Transient) TObjectPtr<UCanvasPanel> Canvas;
	UPROPERTY(Transient) TArray<FRYNameTag> Tags;
	FRYTextCache Texts;
	float LookIn = 0.f;
	float Clock = 0.f;
};

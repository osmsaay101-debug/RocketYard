// Rocket Yard - G-291: tells somebody who plays for the first time what there is to do: one short line at the top right, about what he is at
// right now. A step is over when he has done the thing itself, on his own machine and for himself alone; the server knows nothing of it.
// [Caps Lock] puts the card away and it never comes again by itself. What is done is kept with the settings of this computer.
#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYTextCache.h"
#include "WBP_Guide.generated.h"

class ACH_Prisoner;
class APC_PrisonerController_K2;
class UBorder;
class UTextBlock;

UCLASS()
class ROCKETYARD_API UWBP_Guide : public UUserWidget
{
	GENERATED_BODY()

public:
	/** The HUD calls it every frame: a widget that is away does not tick */
	void Refresh(float DeltaSeconds);
	/** The key: puts the card away for good, or brings it back while there is still something to tell */
	void Toggle();

	/** Tests: the step on the card ("Quota"); empty: there is no card */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	FString GetShownStep() const;
	/** Tests: "Walk,Work" */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	FString GetDoneSteps() const;
	/** Tests and pictures: as if he played for the first time */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void StartOver();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;

private:
	void BuildLayout();
	void Load();
	void Save() const;
	/** Has he done it, now or before? */
	bool IsDone(int32 Step, const ACH_Prisoner* Me, const APC_PrisonerController_K2* PC);
	/** Is this the time to speak of it? */
	bool Fits(int32 Step, const ACH_Prisoner* Me) const;
	FString WordsOf(int32 Step) const;

	UPROPERTY(Transient) TObjectPtr<UBorder> Card;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Title;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Words;
	FRYTextCache Texts;

	bool bLoaded = false;
	bool bClosed = false;
	/** A bit for each step */
	uint32 Done = 0;
	int32 Shown = INDEX_NONE;
	/** > 0: the shown step is done, the card stays green so long */
	float Praise = 0.f;
	float UntilLook = 0.f;
	float Seen = 0.f;
	/** On his own feet, cm */
	double Walked = 0.0;
	FVector LastPlace = FVector::ZeroVector;
};

// Rocket Yard — G-194: what the guards know of this player, as paint sprayed through a stencil like the marks on a prison crate. The eye is
// what they see: shut, half open while one is near, wide and red in a broken ring while one really sees him. The ear is what they hear of
// him, one to three waves. One word under them. Nothing here moves by itself but the red ring. No number and no bar. Reads UCOMP_PrisonerWatch of the local prisoner.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Player/COMP_PrisonerWatch.h"
#include "WBP_GuardEye.generated.h"

class UImage;

UCLASS()
class ROCKETYARD_API UWBP_GuardEye : public UUserWidget
{
	GENERATED_BODY()

public:
	/** 0 shut .. 1 wide open: what the eye shows now */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Security")
	float GetOpenness() const { return Open; }

	/** The rows of T_Scrap_GuardWords */
	enum class EWord : int8 { None = -1, Hidden, Heard, Near, Seen };

	/** The word for what they see and hear (Noise 0..1). bSteps: a guard hears his feet, that is said even beside one who is near */
	static EWord WordFor(ERYWatched Watched, float Noise, bool bSteps = false);
	/** 0: no ear .. 3: three waves */
	static int32 WavesFor(ERYWatched Watched, float Noise);

	/** For pictures: this state at once, without a player */
	void ShowForShot(ERYWatched Watched, float Noise, bool bSteps = false);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	void BuildLayout();
	void Animate(float Dt);

	UPROPERTY(Transient) TObjectPtr<UImage> EyeUnder; // the next wider frame, and the one before it fading over it
	UPROPERTY(Transient) TObjectPtr<UImage> EyeOver;
	UPROPERTY(Transient) TObjectPtr<UImage> Ring;
	UPROPERTY(Transient) TObjectPtr<UImage> Ear;
	UPROPERTY(Transient) TObjectPtr<UImage> Word;

	// what is known
	ERYWatched Watched = ERYWatched::Unseen;
	float Noise = 0.f;
	bool bSteps = false;
	bool bShot = false;

	// what is shown
	ERYWatched State = ERYWatched::Unseen; // Watched, without its flicker: a guard who looks away for a moment changes nothing here
	float StateHold = 0.f;
	float Heard = 0.f;                     // the noise, trailing it a little
	int32 Waves = 0;
	float WavesHold = 0.f;
	float Open = 0.f;
	int32 EyeFrame = -1;
	FLinearColor EyeColor = FLinearColor::White;
	FLinearColor EarColor = FLinearColor::White;
	float RingAlpha = 0.f;
	float EarAlpha = 0.f;
	EWord Shown = EWord::None;
	float WordAlpha = 0.f;
	float Clock = 0.f;
};

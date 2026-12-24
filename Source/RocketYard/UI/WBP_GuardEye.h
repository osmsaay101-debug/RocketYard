// Rocket Yard — G-155: how the guards have this player, as a torn photo of a guard's eye instead of a bar. It opens with his suspicion,
// looks straight at him while one really sees him, wanders while one is near, and stays shut when he keeps his head down. Beside it an ear
// that hears the noise at his place. Reads UCOMP_PrisonerWatch and the stash of the local prisoner.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Tactile/RYTactileStation.h"
#include "WBP_GuardEye.generated.h"

class UBorder;
class UImage;
class UTextBlock;

UCLASS()
class ROCKETYARD_API UWBP_GuardEye : public UUserWidget
{
	GENERATED_BODY()

public:
	/** 0 shut .. 1 wide open: what the lid shows now */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Security")
	float GetOpenness() const { return Open; }

	/** For pictures: this state at once, without a player */
	void ShowForShot(float Suspicion, ERYWatched Watched, float Noise);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	void BuildLayout();
	void Say(const TCHAR* Line, ERYTactileHudTone Tone);
	void Animate(float Dt);

	UPROPERTY(Transient) TObjectPtr<UImage> Photo;
	UPROPERTY(Transient) TObjectPtr<UImage> Veins;
	UPROPERTY(Transient) TObjectPtr<UImage> Iris;
	UPROPERTY(Transient) TObjectPtr<UImage> Lid;
	UPROPERTY(Transient) TObjectPtr<UImage> Ear;
	UPROPERTY(Transient) TObjectPtr<UBorder> Word;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> WordText;

	// what is known
	float Suspicion = 0.f; // 0..100
	ERYWatched Watched = ERYWatched::Unseen;
	float Noise = 0.f;
	int32 HonestSeen = -1;
	bool bShot = false;

	// what is shown
	float Open = 0.f;
	FVector2D Look = FVector2D::ZeroVector;
	FVector2D LookAt = FVector2D::ZeroVector;
	float LookLeft = 0.f;
	float BlinkIn = 3.f;
	float PraiseLeft = 0.f;
	float Flash = 0.f;
	float Clock = 0.f;
	int32 EarFrame = -1;
	const TCHAR* Said = nullptr;
};

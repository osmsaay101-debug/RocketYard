#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraShakeBase.h"
#include "RYImpactCameraShake.generated.h"

/** A short jolt that dies out: the view dips and rattles, then settles. For hard landings and big hits (F2-07). */
UCLASS()
class ROCKETYARD_API URYImpactShakePattern : public UCameraShakePattern
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, Category = "Shake")
	float Duration = 0.38f;

	/** Look-down kick at full scale, in degrees */
	UPROPERTY(EditAnywhere, Category = "Shake")
	float PitchDegrees = 2.4f;

	UPROPERTY(EditAnywhere, Category = "Shake")
	float RollDegrees = 1.1f;

	/** How far the view drops at full scale, in cm */
	UPROPERTY(EditAnywhere, Category = "Shake")
	float DipCm = 7.f;

	UPROPERTY(EditAnywhere, Category = "Shake")
	float Frequency = 16.f;

private:
	float Elapsed = 0.f;
	float RollSign = 1.f;

	virtual void GetShakePatternInfoImpl(FCameraShakeInfo& OutInfo) const override;
	virtual void StartShakePatternImpl(const FCameraShakePatternStartParams& Params) override;
	virtual void UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& OutResult) override;
	virtual bool IsFinishedImpl() const override;
};

/** Camera shake class to start on the player's camera manager; the scale sets how hard it hits */
UCLASS()
class ROCKETYARD_API URYImpactCameraShake : public UCameraShakeBase
{
	GENERATED_BODY()

public:
	URYImpactCameraShake(const FObjectInitializer& ObjectInitializer);
};

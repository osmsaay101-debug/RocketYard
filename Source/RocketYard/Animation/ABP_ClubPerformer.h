#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "ABP_ClubPerformer.generated.h"

class UAnimSequence;

/**
 * G-100: the body of who is on the club ship's stage. The stage says every frame which clip is on and where in it (it comes from the
 * server's clock, so that the steps fall on the music on every machine); a new clip fades in over the one before.
 */
UCLASS(Transient, NotBlueprintable)
class ROCKETYARD_API UABP_ClubPerformer : public UAnimInstance
{
	GENERATED_BODY()

public:
	/** Game thread, before the body ticks */
	void Show(UAnimSequence* Clip, float Time, bool bLoop, float FadeSeconds = 0.3f);

	const UAnimSequence* GetShown() const { return Now; }

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

private:
	friend struct FClubPerformerProxy;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Now;
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Before;

	float NowTime = 0.f;
	float BeforeTime = 0.f;
	bool bNowLoops = false;
	bool bBeforeLoops = false;
	/** 1: only the new clip is left */
	float Fade = 1.f;
	float FadeRate = 3.f;
};

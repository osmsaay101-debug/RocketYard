#include "Animation/ABP_ClubPerformer.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"

struct FClubPerformerProxy : public FAnimInstanceProxy
{
	explicit FClubPerformerProxy(UAnimInstance* InInstance)
		: FAnimInstanceProxy(InInstance)
	{
	}

	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
	{
		FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
		const UABP_ClubPerformer* Owner = CastChecked<UABP_ClubPerformer>(InAnimInstance);
		Now = Owner->Now;
		Before = Owner->Fade < 1.f ? Owner->Before : nullptr;
		NowTime = Owner->NowTime;
		BeforeTime = Owner->BeforeTime;
		bNowLoops = Owner->bNowLoops;
		bBeforeLoops = Owner->bBeforeLoops;
		Weight = FMath::SmoothStep(0.f, 1.f, Owner->Fade);
	}

	virtual bool Evaluate(FPoseContext& Output) override
	{
		if (!Now)
		{
			Output.ResetToRefPose();
			return true;
		}
		if (!Before)
		{
			Sample(Now, NowTime, bNowLoops, Output);
			return true;
		}
		FPoseContext Old(Output), New(Output);
		Sample(Before, BeforeTime, bBeforeLoops, Old);
		Sample(Now, NowTime, bNowLoops, New);
		const FAnimationPoseData OldData(Old), NewData(New);
		FAnimationPoseData Result(Output);
		FAnimationRuntime::BlendTwoPosesTogether(NewData, OldData, Weight, Result);
		return true;
	}

private:
	static void Sample(const UAnimSequence* Clip, float Time, bool bLoop, FPoseContext& Out)
	{
		FAnimationPoseData Data(Out);
		Clip->GetAnimationPose(Data, FAnimExtractContext(static_cast<double>(Time), false, FDeltaTimeRecord(), bLoop));
	}

	const UAnimSequence* Now = nullptr;
	const UAnimSequence* Before = nullptr;
	float NowTime = 0.f;
	float BeforeTime = 0.f;
	bool bNowLoops = false;
	bool bBeforeLoops = false;
	float Weight = 1.f;
};

FAnimInstanceProxy* UABP_ClubPerformer::CreateAnimInstanceProxy()
{
	return new FClubPerformerProxy(this);
}

void UABP_ClubPerformer::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete InProxy;
}

void UABP_ClubPerformer::Show(UAnimSequence* Clip, float Time, bool bLoop, float FadeSeconds)
{
	if (!Clip)
	{
		return;
	}
	const float Length = FMath::Max(0.01f, Clip->GetPlayLength());
	if (Clip != Now)
	{
		Before = Now;
		BeforeTime = NowTime;
		bBeforeLoops = bNowLoops;
		Fade = Before && FadeSeconds > 0.f ? 0.f : 1.f;
		FadeRate = 1.f / FMath::Max(0.01f, FadeSeconds);
	}
	Now = Clip;
	bNowLoops = bLoop;
	NowTime = bLoop ? FMath::Fmod(FMath::Max(0.f, Time), Length) : FMath::Clamp(Time, 0.f, Length);
}

void UABP_ClubPerformer::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	if (Fade < 1.f && Before)
	{
		Fade = FMath::Min(1.f, Fade + DeltaSeconds * FadeRate);
		const float Length = FMath::Max(0.01f, Before->GetPlayLength());
		BeforeTime = bBeforeLoops ? FMath::Fmod(BeforeTime + DeltaSeconds, Length) : FMath::Min(Length, BeforeTime + DeltaSeconds);
	}
}

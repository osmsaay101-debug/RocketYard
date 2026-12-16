#include "Player/RYImpactCameraShake.h"

void URYImpactShakePattern::GetShakePatternInfoImpl(FCameraShakeInfo& OutInfo) const
{
	OutInfo.Duration = FCameraShakeDuration(Duration);
}

void URYImpactShakePattern::StartShakePatternImpl(const FCameraShakePatternStartParams& Params)
{
	Elapsed = 0.f;
	RollSign = FMath::RandBool() ? 1.f : -1.f;
}

void URYImpactShakePattern::UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& OutResult)
{
	Elapsed += Params.DeltaTime;
	const float T = FMath::Clamp(Elapsed / FMath::Max(0.01f, Duration), 0.f, 1.f);
	const float Decay = FMath::Square(1.f - T);
	const float Phase = 2.f * PI * Frequency * Elapsed;
	const float Osc = FMath::Cos(Phase); // starts at 1: the first frames are the dip itself
	const float Scale = Params.GetTotalScale();

	OutResult.Rotation = FRotator(-PitchDegrees * Decay * Osc * Scale, 0.f, RollSign * RollDegrees * Decay * FMath::Sin(Phase * 0.5f) * Scale);
	OutResult.Location = FVector(0.f, 0.f, -DipCm * Decay * FMath::Max(0.f, Osc) * Scale);
}

bool URYImpactShakePattern::IsFinishedImpl() const
{
	return Elapsed >= Duration;
}

URYImpactCameraShake::URYImpactCameraShake(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	bSingleInstance = true; // a new hit restarts the jolt instead of stacking two
	SetRootShakePattern(CreateDefaultSubobject<URYImpactShakePattern>(TEXT("ImpactPattern")));
}

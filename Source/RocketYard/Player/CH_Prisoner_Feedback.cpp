// Fall damage and hard-landing feedback (F2-07).
// Part of ACH_Prisoner; the rest of the class is in CH_Prisoner.cpp.

#include "Player/CH_Prisoner.h"
#include "Core/PC_PrisonerController.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Player/RYImpactCameraShake.h"
#include "Sound/SoundBase.h"
#include "Components/AudioComponent.h"

namespace
{
	const TCHAR* HardLandingSoundPath = TEXT("/Game/Audio/Player/SFX_Player_LandHard.SFX_Player_LandHard");
}

bool ACH_Prisoner::IsHardLandingSoundPlaying() const
{
	return LastHardLandingAudio.IsValid() && LastHardLandingAudio->IsPlaying();
}

void ACH_Prisoner::Landed(const FHitResult& Hit)
{
	Super::Landed(Hit);

	// Still the falling speed here: the movement component zeroes it after this call
	const float ImpactSpeed = -GetVelocity().Z;

	// Server: a long fall costs health, more the faster you hit
	if (HasAuthority() && ImpactSpeed > FallDamageMinSpeed && !IsAdminSpectating())
	{
		const float Alpha = (ImpactSpeed - FallDamageMinSpeed) / FMath::Max(1.f, FallDamageLethalSpeed - FallDamageMinSpeed);
		const float Damage = FMath::Clamp(Alpha, 0.f, 1.f) * MaxHealth;
		if (Damage >= 1.f)
		{
			ApplyHealthDamage(Damage);
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("YUKSEKTEN DUSTUN  -%d CAN"), FMath::RoundToInt(Damage))),
					Damage >= 25.f ? ENotifySeverity::Danger : ENotifySeverity::Warning);
			}
		}
	}

	// The player who landed: a thud and a jolt, so a hard landing is felt even before any damage arrives
	if (IsLocallyControlled() && ImpactSpeed > HardLandingSpeed)
	{
		const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
		if (Now - LastHardLandingTime < 0.4)
		{
			return; // a replayed move after a correction lands again; one thud is enough
		}
		LastHardLandingTime = Now;
		++HardLandingCount;

		const float Strength = FMath::Clamp((ImpactSpeed - HardLandingSpeed) / FMath::Max(1.f, FallDamageLethalSpeed - HardLandingSpeed), 0.f, 1.f);
		if (!HardLandingSound)
		{
			HardLandingSound = LoadObject<USoundBase>(nullptr, HardLandingSoundPath);
		}
		if (HardLandingSound)
		{
			LastHardLandingAudio = UGameplayStatics::SpawnSound2D(this, HardLandingSound, FMath::Lerp(0.55f, 1.f, Strength), FMath::Lerp(1.05f, 0.9f, Strength));
		}
		if (APlayerController* PC = Cast<APlayerController>(GetController()))
		{
			if (PC->PlayerCameraManager)
			{
				PC->PlayerCameraManager->StartCameraShake(URYImpactCameraShake::StaticClass(), FMath::Lerp(0.45f, 1.3f, Strength));
			}
		}
	}
}

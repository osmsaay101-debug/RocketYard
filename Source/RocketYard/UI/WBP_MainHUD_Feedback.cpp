// Fatigue feedback (F2-07), part of UWBP_MainHUDBase.
// - Stamina runs out: a breathless sound plays once and the stamina bar shakes and pulses red until it recovers.

#include "UI/WBP_MainHUDInternal.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Components/AudioComponent.h"

namespace
{
	const TCHAR* ExhaustedBreathSoundPath = TEXT("/Game/Audio/Player/SFX_Player_ExhaustedBreath.SFX_Player_ExhaustedBreath");

	const FLinearColor StaminaYellow(0.918f, 0.702f, 0.031f, 1.f); // the bar's own colour (WBP_MainHUD_Hotbar.cpp)
	const FLinearColor StaminaRed(0.86f, 0.22f, 0.12f, 1.f);

	constexpr float BreathCooldownSeconds = 3.f;
}

bool UWBP_MainHUDBase::IsBreathSoundPlaying() const
{
	return LastBreathAudio.IsValid() && LastBreathAudio->IsPlaying();
}

void UWBP_MainHUDBase::BuildLayout_Feedback(UCanvasPanel* Canvas)
{
	HudStaminaBorder = Cast<UBorder>(WidgetTree->FindWidget(TEXT("HudStaminaBorder")));
	if (!ExhaustedBreathSound)
	{
		ExhaustedBreathSound = LoadObject<USoundBase>(nullptr, ExhaustedBreathSoundPath);
	}
}

void UWBP_MainHUDBase::TickFeedback(float DeltaTime)
{
	APlayerController* PC = GetOwningPlayer();
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;

	if (Prisoner != FeedbackPawn.Get())
	{
		FeedbackPawn = Prisoner;
		bWasExhausted = Prisoner && Prisoner->IsStaminaExhausted();
	}

	if (Prisoner)
	{
		// --- stamina: a breath when it runs out, then the bar shakes and pulses until it recovers
		const bool bExhausted = Prisoner->IsStaminaExhausted();
		if (bExhausted && !bWasExhausted && Now - LastBreathTime > BreathCooldownSeconds)
		{
			LastBreathTime = Now;
			++BreathPlayCount;
			if (ExhaustedBreathSound)
			{
				LastBreathAudio = UGameplayStatics::SpawnSound2D(this, ExhaustedBreathSound, 0.9f);
			}
		}
		bWasExhausted = bExhausted;

		if (bExhausted)
		{
			ExhaustShakeTime += DeltaTime;
			if (HudStaminaBorder)
			{
				HudStaminaBorder->SetRenderTranslation(FVector2D(FMath::Sin(ExhaustShakeTime * 48.f) * 3.f, FMath::Sin(ExhaustShakeTime * 31.f) * 1.2f));
			}
			if (Bar_HudStamina)
			{
				const float Pulse = 0.5f + 0.5f * FMath::Sin(ExhaustShakeTime * 8.f);
				Bar_HudStamina->SetFillColorAndOpacity(FMath::Lerp(StaminaYellow, StaminaRed, Pulse));
				bStaminaBarTinted = true;
			}
		}
		else if (ExhaustShakeTime > 0.f || bStaminaBarTinted)
		{
			ExhaustShakeTime = 0.f;
			if (HudStaminaBorder)
			{
				HudStaminaBorder->SetRenderTranslation(FVector2D::ZeroVector);
			}
			if (Bar_HudStamina)
			{
				Bar_HudStamina->SetFillColorAndOpacity(StaminaYellow);
			}
			bStaminaBarTinted = false;
		}
	}
}

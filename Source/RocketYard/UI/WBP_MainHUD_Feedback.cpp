// Damage and fatigue feedback (F2-07), part of UWBP_MainHUDBase.
// - Health drops (fall, cave-in, drowning...): a red edge flashes; a big hit also jolts the camera.
// - Stamina runs out: a breathless sound plays once and the stamina bar shakes and pulses red until it recovers.

#include "UI/WBP_MainHUDInternal.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"
#include "Player/RYImpactCameraShake.h"
#include "Sound/SoundBase.h"
#include "Components/AudioComponent.h"

namespace
{
	const TCHAR* DamageEdgeTexturePath = TEXT("/Game/UI/Theme/Feedback/T_UI_DamageEdge.T_UI_DamageEdge");
	const TCHAR* ExhaustedBreathSoundPath = TEXT("/Game/Audio/Player/SFX_Player_ExhaustedBreath.SFX_Player_ExhaustedBreath");

	const FLinearColor StaminaYellow(0.918f, 0.702f, 0.031f, 1.f); // the bar's own colour (WBP_MainHUD_Hotbar.cpp)
	const FLinearColor StaminaRed(0.86f, 0.22f, 0.12f, 1.f);

	constexpr float FlashFadeSeconds = 0.7f;
	constexpr float BigHitPoints = 8.f;       // a drop this big in one go also jolts the camera
	constexpr float BreathCooldownSeconds = 3.f;
}

bool UWBP_MainHUDBase::IsBreathSoundPlaying() const
{
	return LastBreathAudio.IsValid() && LastBreathAudio->IsPlaying();
}

void UWBP_MainHUDBase::BuildLayout_Feedback(UCanvasPanel* Canvas)
{
	Img_DamageEdge = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_DamageEdge"));
	if (UTexture2D* EdgeTex = LoadObject<UTexture2D>(nullptr, DamageEdgeTexturePath))
	{
		Img_DamageEdge->SetBrushFromTexture(EdgeTex, false);
	}
	else
	{
		Img_DamageEdge->SetColorAndOpacity(FLinearColor(0.7f, 0.03f, 0.02f, 0.3f)); // no texture: a flat red tint still reads
	}
	Img_DamageEdge->SetVisibility(ESlateVisibility::Collapsed);
	Img_DamageEdge->SetRenderOpacity(0.f);
	if (UCanvasPanelSlot* EdgeSlot = Canvas->AddChildToCanvas(Img_DamageEdge))
	{
		EdgeSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		EdgeSlot->SetOffsets(FMargin(0.f));
		EdgeSlot->SetZOrder(-10); // under every other HUD element
	}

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
		// New body (spawn, respawn): start from its health, do not flash for the change
		FeedbackPawn = Prisoner;
		LastHealthPct = Prisoner ? Prisoner->GetHealthPercent() : -1.f;
		PendingHealthDrop = 0.f;
		bWasExhausted = Prisoner && Prisoner->IsStaminaExhausted();
	}

	if (Prisoner)
	{
		// --- health: small steady losses (drowning) add up, one big loss flashes at once
		const float Health = Prisoner->GetHealthPercent();
		const float Drop = (LastHealthPct - Health) * 100.f; // in points of a 100-point bar
		LastHealthPct = Health;
		PendingHealthDrop = FMath::Max(0.f, PendingHealthDrop - DeltaTime) + FMath::Max(0.f, Drop);
		if (PendingHealthDrop >= 2.f)
		{
			DamageFlash = FMath::Max(DamageFlash, FMath::Clamp(0.35f + PendingHealthDrop / 25.f * 0.65f, 0.35f, 1.f));
			++DamageFlashCount;
			// A hard landing already jolted the camera; do not shake twice for the same fall
			if (PendingHealthDrop >= BigHitPoints && Now - Prisoner->GetLastHardLandingTime() > 0.5 && PC->PlayerCameraManager)
			{
				PC->PlayerCameraManager->StartCameraShake(URYImpactCameraShake::StaticClass(), FMath::Clamp(PendingHealthDrop / 30.f, 0.4f, 1.2f));
				++DamageShakeCount;
			}
			PendingHealthDrop = 0.f;
		}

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

	// --- red edge fades out
	if (Img_DamageEdge)
	{
		DamageFlash = FMath::Max(0.f, DamageFlash - DeltaTime / FlashFadeSeconds);
		const bool bShow = DamageFlash > 0.01f;
		Img_DamageEdge->SetVisibility(bShow ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		Img_DamageEdge->SetRenderOpacity(FMath::SmoothStep(0.f, 1.f, DamageFlash));
	}
}

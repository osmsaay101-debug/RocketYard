#include "Environment/IslandAtmosphereController.h"

#include "Core/GS_IslandState.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SpotLight.h"
#include "Engine/PointLight.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/PointLightComponent.h"
#include "EngineUtils.h"

AIslandAtmosphereController::AIslandAtmosphereController()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.0f;
}

void AIslandAtmosphereController::CacheLevelActors()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	if (!SunLight)
	{
		for (TActorIterator<ADirectionalLight> It(World); It; ++It)
		{
			SunLight = *It;
			break;
		}
	}
	if (!SkyLight)
	{
		for (TActorIterator<ASkyLight> It(World); It; ++It)
		{
			SkyLight = *It;
			break;
		}
	}
	if (!HeightFog)
	{
		for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
		{
			HeightFog = *It;
			break;
		}
	}

	WatchtowerSpotLights.Reset();
	SearchlightBaseRots.Reset();
	for (TActorIterator<ASpotLight> It(World); It; ++It)
	{
		if (It->ActorHasTag(FName("WatchtowerSearchlight")))
		{
			WatchtowerSpotLights.Add(*It);
			SearchlightBaseRots.Add(It->GetActorRotation());
		}
	}

	NightPointLights.Reset();
	NightLightBaseIntensities.Reset();
	for (TActorIterator<APointLight> It(World); It; ++It)
	{
		if (It->ActorHasTag(FName("NightGlowLight")))
		{
			NightPointLights.Add(*It);
			const float BaseInt = It->PointLightComponent ? It->PointLightComponent->Intensity : 400.0f;
			NightLightBaseIntensities.Add(BaseInt);
		}
	}
}

void AIslandAtmosphereController::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	CacheLevelActors();
	if (PreviewPreset != EIslandAtmospherePreset::AutoRuntime)
	{
		ApplyAtmosphere(ComputeTargetForPreset(PreviewPreset), 1.0f, true);
	}
}

void AIslandAtmosphereController::BeginPlay()
{
	Super::BeginPlay();
	CacheLevelActors();
	bStateInitialized = false;

	if (PreviewPreset != EIslandAtmospherePreset::AutoRuntime)
	{
		ApplyAtmosphere(ComputeTargetForPreset(PreviewPreset), 1.0f, true);
	}
	else if (const AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		ApplyAtmosphere(ComputeTargetForState(GS->CurrentPhase, GS->PhaseTimeRemaining), 1.0f, true);
	}
}

void AIslandAtmosphereController::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	FAtmosphereTarget Target;
	if (PreviewPreset != EIslandAtmospherePreset::AutoRuntime)
	{
		Target = ComputeTargetForPreset(PreviewPreset);
	}
	else if (const AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		Target = ComputeTargetForState(GS->CurrentPhase, GS->PhaseTimeRemaining);
	}
	else
	{
		Target = ComputeTargetForPreset(EIslandAtmospherePreset::Day_Noon);
	}

	ApplyAtmosphere(Target, DeltaTime, !bStateInitialized);
	UpdateSearchlights(DeltaTime, CurrentState.NightLightAlpha);
}

AIslandAtmosphereController::FAtmosphereTarget AIslandAtmosphereController::ComputeTargetForPreset(EIslandAtmospherePreset Preset) const
{
	FAtmosphereTarget T;
	switch (Preset)
	{
	case EIslandAtmospherePreset::Day_Morning:
		T.SunRot = FRotator(-24.f, -92.f, 0.f);
		T.SunIntensity = 4.1f;
		T.SunColor = FLinearColor(1.0f, 0.88f, 0.72f);
		T.SkyIntensity = 0.95f;
		T.SkyTint = FLinearColor(0.86f, 0.91f, 1.0f);
		T.FogDensity = 0.009f;
		T.FogColor = FLinearColor(0.55f, 0.68f, 0.84f);
		T.NightLightAlpha = 0.25f;
		break;

	case EIslandAtmospherePreset::Evening_Sunset:
		T.SunRot = FRotator(-9.f, -12.f, 0.f);
		T.SunIntensity = 2.4f;
		T.SunColor = FLinearColor(1.0f, 0.48f, 0.22f);
		T.SkyIntensity = 0.65f;
		T.SkyTint = FLinearColor(0.85f, 0.56f, 0.52f);
		T.FogDensity = 0.011f;
		T.FogColor = FLinearColor(0.62f, 0.36f, 0.30f);
		T.NightLightAlpha = 0.85f;
		break;

	case EIslandAtmospherePreset::Night_Moon:
		T.SunRot = FRotator(-42.f, 135.f, 0.f);
		T.SunIntensity = 1.15f;
		T.SunColor = FLinearColor(0.45f, 0.62f, 0.96f);
		T.SkyIntensity = 0.42f;
		T.SkyTint = FLinearColor(0.24f, 0.34f, 0.56f);
		T.FogDensity = 0.013f;
		T.FogColor = FLinearColor(0.06f, 0.10f, 0.19f);
		T.NightLightAlpha = 1.0f;
		break;

	case EIslandAtmospherePreset::Day_Noon:
	default:
		T.SunRot = FRotator(-46.f, -52.f, 0.f);
		T.SunIntensity = 4.8f;
		T.SunColor = FLinearColor(1.0f, 0.94f, 0.84f);
		T.SkyIntensity = 1.08f;
		T.SkyTint = FLinearColor(0.88f, 0.95f, 1.0f);
		T.FogDensity = 0.0075f;
		T.FogColor = FLinearColor(0.45f, 0.66f, 0.86f);
		T.NightLightAlpha = 0.18f;
		break;
	}
	return T;
}

AIslandAtmosphereController::FAtmosphereTarget AIslandAtmosphereController::ComputeTargetForState(EDayPhase Phase, float TimeRemaining) const
{
	if (Phase == EDayPhase::Night)
	{
		return ComputeTargetForPreset(EIslandAtmospherePreset::Night_Moon);
	}
	if (Phase == EDayPhase::EveningBridgeCheck)
	{
		return ComputeTargetForPreset(EIslandAtmospherePreset::Evening_Sunset);
	}

	// Day phase (720s -> 0s): smoothly progress Morning -> Noon -> Golden Sunset!
	const float Progress = FMath::Clamp(1.0f - (TimeRemaining / 720.0f), 0.0f, 1.0f);
	const FAtmosphereTarget Morning = ComputeTargetForPreset(EIslandAtmospherePreset::Day_Morning);
	const FAtmosphereTarget Noon    = ComputeTargetForPreset(EIslandAtmospherePreset::Day_Noon);
	const FAtmosphereTarget Sunset  = ComputeTargetForPreset(EIslandAtmospherePreset::Evening_Sunset);

	auto LerpTarget = [](const FAtmosphereTarget& A, const FAtmosphereTarget& B, float Alpha) -> FAtmosphereTarget
	{
		FAtmosphereTarget R;
		R.SunRot          = FMath::Lerp(A.SunRot, B.SunRot, Alpha);
		R.SunIntensity    = FMath::Lerp(A.SunIntensity, B.SunIntensity, Alpha);
		R.SunColor        = FMath::Lerp(A.SunColor, B.SunColor, Alpha);
		R.SkyIntensity    = FMath::Lerp(A.SkyIntensity, B.SkyIntensity, Alpha);
		R.SkyTint         = FMath::Lerp(A.SkyTint, B.SkyTint, Alpha);
		R.FogDensity      = FMath::Lerp(A.FogDensity, B.FogDensity, Alpha);
		R.FogColor        = FMath::Lerp(A.FogColor, B.FogColor, Alpha);
		R.NightLightAlpha = FMath::Lerp(A.NightLightAlpha, B.NightLightAlpha, Alpha);
		return R;
	};

	if (Progress < 0.35f)
	{
		return LerpTarget(Morning, Noon, Progress / 0.35f);
	}
	if (Progress < 0.78f)
	{
		return Noon;
	}
	return LerpTarget(Noon, Sunset, (Progress - 0.78f) / 0.22f);
}

void AIslandAtmosphereController::ApplyAtmosphere(const FAtmosphereTarget& Target, float DeltaTime, bool bInstant)
{
	const float Alpha = bInstant ? 1.0f : FMath::Clamp(DeltaTime * TransitionSpeed, 0.0f, 1.0f);
	if (bInstant)
	{
		CurrentState = Target;
		bStateInitialized = true;
	}
	else
	{
		CurrentState.SunRot          = FMath::RInterpTo(CurrentState.SunRot, Target.SunRot, DeltaTime, TransitionSpeed);
		CurrentState.SunIntensity    = FMath::Lerp(CurrentState.SunIntensity, Target.SunIntensity, Alpha);
		CurrentState.SunColor        = FMath::Lerp(CurrentState.SunColor, Target.SunColor, Alpha);
		CurrentState.SkyIntensity    = FMath::Lerp(CurrentState.SkyIntensity, Target.SkyIntensity, Alpha);
		CurrentState.SkyTint         = FMath::Lerp(CurrentState.SkyTint, Target.SkyTint, Alpha);
		CurrentState.FogDensity      = FMath::Lerp(CurrentState.FogDensity, Target.FogDensity, Alpha);
		CurrentState.FogColor        = FMath::Lerp(CurrentState.FogColor, Target.FogColor, Alpha);
		CurrentState.NightLightAlpha = FMath::Lerp(CurrentState.NightLightAlpha, Target.NightLightAlpha, Alpha);
	}

	if (SunLight)
	{
		SunLight->SetActorRotation(CurrentState.SunRot);
		if (UDirectionalLightComponent* DLC = Cast<UDirectionalLightComponent>(SunLight->GetLightComponent()))
		{
			DLC->SetIntensity(CurrentState.SunIntensity);
			DLC->SetLightColor(CurrentState.SunColor);
		}
	}

	if (SkyLight && SkyLight->GetLightComponent())
	{
		SkyLight->GetLightComponent()->SetIntensity(CurrentState.SkyIntensity);
		SkyLight->GetLightComponent()->SetLightColor(CurrentState.SkyTint);
	}

	if (HeightFog && HeightFog->GetComponent())
	{
		HeightFog->GetComponent()->SetFogDensity(CurrentState.FogDensity);
		HeightFog->GetComponent()->SetFogInscatteringColor(CurrentState.FogColor);
	}

	for (int32 i = 0; i < NightPointLights.Num(); ++i)
	{
		if (APointLight* PL = NightPointLights[i])
		{
			if (PL->PointLightComponent)
			{
				PL->PointLightComponent->SetIntensity(NightLightBaseIntensities[i] * CurrentState.NightLightAlpha);
			}
		}
	}
}

void AIslandAtmosphereController::UpdateSearchlights(float DeltaTime, float NightAlpha)
{
	SweepClock += DeltaTime * SearchlightSweepSpeed;
	const bool bActive = NightAlpha > 0.45f;
	const float SpotScale = FMath::Clamp((NightAlpha - 0.40f) / 0.60f, 0.0f, 1.0f);

	for (int32 i = 0; i < WatchtowerSpotLights.Num(); ++i)
	{
		ASpotLight* SL = WatchtowerSpotLights[i];
		if (!SL || !SL->SpotLightComponent)
		{
			continue;
		}
		SL->SpotLightComponent->SetVisibility(bActive);
		SL->SpotLightComponent->SetIntensity(SearchlightNightIntensity * SpotScale);

		if (bActive && SearchlightBaseRots.IsValidIndex(i))
		{
			const float PhaseOffset = static_cast<float>(i) * 1.9f;
			const float YawOffset = FMath::Sin(SweepClock + PhaseOffset) * SearchlightSweepAngle;
			FRotator NewRot = SearchlightBaseRots[i];
			NewRot.Yaw += YawOffset;
			SL->SetActorRotation(NewRot);
		}
	}
}

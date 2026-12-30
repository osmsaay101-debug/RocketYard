#include "Environment/IslandAtmosphereController.h"

#include "Core/GS_IslandState.h"
#include "Core/GM_PrisonIsland.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Light.h"
#include "Engine/SkyLight.h"
#include "Cave/CaveEntrancePortalActor.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SpotLight.h"
#include "Engine/PointLight.h"
#include "Engine/StaticMeshActor.h"
#include "Components/LightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"

namespace
{
	// F2-11: Read live replicated phase lengths from GS_IslandState so runtime/GM duration changes stay in sync on both server & clients.
	float GetScheduledPhaseLength(const UWorld* World, EDayPhase Phase)
	{
		if (const AGS_IslandState* IslandGS = World ? World->GetGameState<AGS_IslandState>() : nullptr)
		{
			switch (Phase)
			{
			case EDayPhase::EveningBridgeCheck:
				return FMath::Max(1.f, IslandGS->EveningBridgeDuration);
			case EDayPhase::Night:
				return FMath::Max(1.f, IslandGS->NightDuration);
			case EDayPhase::Day:
			default:
				return FMath::Max(1.f, IslandGS->DayDuration);
			}
		}
		const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
		const AGM_PrisonIsland* GM = (GS && GS->GameModeClass) ? Cast<AGM_PrisonIsland>(GS->GameModeClass->GetDefaultObject()) : nullptr;
		if (!GM)
		{
			GM = GetDefault<AGM_PrisonIsland>();
		}
		switch (Phase)
		{
		case EDayPhase::EveningBridgeCheck:
			return FMath::Max(1.f, GM->EveningBridgeDuration);
		case EDayPhase::Night:
			return FMath::Max(1.f, GM->NightDuration);
		case EDayPhase::Day:
		default:
			return FMath::Max(1.f, GM->DayDuration);
		}
	}
}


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
			if (It->GetLevel() == GetLevel() && !It->ActorHasTag(FName("MoonLight")))
			{
				SunLight = *It;
				break;
			}
		}
	}
	if (!MoonLight)
	{
		for (TActorIterator<ADirectionalLight> It(World); It; ++It)
		{
			if (It->GetLevel() == GetLevel() && It->ActorHasTag(FName("MoonLight")))
			{
				MoonLight = *It;
				break;
			}
		}
	}
	if (!SkyLight)
	{
		for (TActorIterator<ASkyLight> It(World); It; ++It)
		{
			if (It->GetLevel() == GetLevel())
			{
				SkyLight = *It;
				break;
			}
		}
	}
	if (!HeightFog)
	{
		for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
		{
			if (It->GetLevel() == GetLevel())
			{
				HeightFog = *It;
				break;
			}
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

	if (!WindRotor.IsValid())
	{
		for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
		{
			if (It->ActorHasTag(FName("WindRotor")))
			{
				WindRotor = *It;
				WindRotorBase = It->GetActorQuat();
				break;
			}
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

	// A lamp that is known already keeps its first intensity: by now it may be switched off
	static const FName LampTag(TEXT("NightLamp"));
	NightLampLights.RemoveAll([](const FNightLampLight& L) { return !L.Light.IsValid(); });
	for (TActorIterator<ALight> It(World); It; ++It)
	{
		ULightComponent* Light = It->ActorHasTag(LampTag) ? It->GetLightComponent() : nullptr;
		if (Light && !NightLampLights.ContainsByPredicate([Light](const FNightLampLight& L) { return L.Light == Light; }))
		{
			NightLampLights.Add({Light, Light->Intensity});
		}
	}
	NightLampMeshes.Reset();
	for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
	{
		if (It->ActorHasTag(LampTag) && It->GetStaticMeshComponent())
		{
			NightLampMeshes.Add(It->GetStaticMeshComponent());
		}
	}
	NightLampPower = -1.0f;
}

void AIslandAtmosphereController::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	CacheLevelActors();
	if (PreviewPreset != EIslandAtmospherePreset::AutoRuntime)
	{
		ApplyAtmosphere(ComputeTargetForPreset(PreviewPreset), 1.0f, true);
		UpdateSearchlights(0.0f, CurrentState.NightLightAlpha);
	}
}

void AIslandAtmosphereController::BeginPlay()
{
	Super::BeginPlay();
	CacheLevelActors();
	for (ADirectionalLight* Light : { SunLight.Get(), MoonLight.Get() })
	{
		if (UDirectionalLightComponent* Beam = Light ? Cast<UDirectionalLightComponent>(Light->GetLightComponent()) : nullptr)
		{
			// G-279: one sun and one moon: the sun is the disc of the sky itself (it reddens in the evening, the white ball beside it is gone), the moon is its mesh
			if (Light == MoonLight.Get())
			{
				Beam->SetAtmosphereSunDiskColorScale(FLinearColor::Black);
			}
			else
			{
				Beam->SetLightSourceAngle(SunSize);
			}
			// G-278: 2048 pixels per slice: fine ones around the player, no line on the ground where one slice hands over to the next
			Beam->SetDynamicShadowDistanceMovableLight(ShadowDistance);
			Beam->SetDynamicShadowCascades(4);
			Beam->SetCascadeDistributionExponent(ShadowSliceGrowth);
			Beam->SetCascadeTransitionFraction(0.25f);
			Beam->SetShadowDistanceFadeoutFraction(0.2f);
			// Grass, stones and feet have no shadow of their own in the slices: a short one is found in the picture itself
			Beam->ContactShadowLength = ContactShadow;
			Beam->ContactShadowLengthInWS = true;
			Beam->ContactShadowCastingIntensity = 0.6f;
			Beam->ContactShadowNonCastingIntensity = 0.6f;
			Beam->MarkRenderStateDirty();
		}
	}
	bStateInitialized = false;

	if (PreviewPreset != EIslandAtmospherePreset::AutoRuntime)
	{
		ApplyAtmosphere(ComputeTargetForPreset(PreviewPreset), 1.0f, true);
	}
	else if (const AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		ApplyAtmosphere(ComputeTargetForState(GS->CurrentPhase, GS->GetPhaseTimeRemaining()), 1.0f, true);
	}
	if (bStateInitialized)
	{
		UpdateNightLamps(CurrentState.NightLightAlpha);
	}
}

void AIslandAtmosphereController::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (AActor* Rotor = WindRotor.Get(); Rotor && GetNetMode() != NM_DedicatedServer)
	{
		WindRotorAngle = FMath::Fmod(WindRotorAngle + DeltaTime * WindRotorSpeed, 360.0);
		Rotor->SetActorRotation(WindRotorBase * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(WindRotorAngle)));
	}

	FAtmosphereTarget Target;
	if (bFastForwardTestCycle)
	{
		FastForwardClock = FMath::Fmod(FastForwardClock + DeltaTime, FMath::Max(FastForwardCycleSeconds, 8.0f));
		const float CycleNorm = FastForwardClock / FMath::Max(FastForwardCycleSeconds, 8.0f);
		if (CycleNorm < 0.56f)
		{
			// 0.00..0.56 -> Day (DayDuration -> 0s)
			const float DayP = CycleNorm / 0.56f;
			Target = ComputeTargetForState(EDayPhase::Day, (1.0f - DayP) * GetScheduledPhaseLength(GetWorld(), EDayPhase::Day));
		}
		else if (CycleNorm < 0.64f)
		{
			// 0.56..0.64 -> Evening Sunset transition
			Target = ComputeTargetForState(EDayPhase::EveningBridgeCheck, 0.0f);
		}
		else
		{
			// 0.64..1.00 -> Starry Night (NightDuration -> 0s)
			const float NightP = (CycleNorm - 0.64f) / 0.36f;
			Target = ComputeTargetForState(EDayPhase::Night, (1.0f - NightP) * GetScheduledPhaseLength(GetWorld(), EDayPhase::Night));
		}
		ApplyAtmosphere(Target, DeltaTime * 3.5f, !bStateInitialized);
		UpdateSearchlights(DeltaTime, CurrentState.NightLightAlpha);
		return;
	}

	if (SceneSky != EIslandAtmospherePreset::AutoRuntime)
	{
		Target = ComputeTargetForPreset(SceneSky);
	}
	else if (PreviewPreset != EIslandAtmospherePreset::AutoRuntime)
	{
		Target = ComputeTargetForPreset(PreviewPreset);
	}
	else if (const AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		Target = ComputeTargetForState(GS->CurrentPhase, GS->GetPhaseTimeRemaining());
	}
	else
	{
		Target = ComputeTargetForPreset(EIslandAtmospherePreset::Day_Noon);
	}

	ApplyAtmosphere(Target, DeltaTime, !bStateInitialized || bSkyJumps);
	bSkyJumps = false;
	UpdateSearchlights(DeltaTime, CurrentState.NightLightAlpha);
}

void AIslandAtmosphereController::SetSceneSky(EIslandAtmospherePreset Preset)
{
	bSkyJumps |= SceneSky != Preset;
	SceneSky = Preset;
}

AIslandAtmosphereController::FAtmosphereTarget AIslandAtmosphereController::ComputeTargetForPreset(EIslandAtmospherePreset Preset) const
{
	FAtmosphereTarget T;
	switch (Preset)
	{
	case EIslandAtmospherePreset::Day_Morning:
		// Sun low on East horizon, fresh golden-pink dawn!
		T.SunRot = FRotator(-11.f, -110.f, 0.f);
		T.SunIntensity = 3.8f;
		T.SunColor = FLinearColor(1.0f, 0.78f, 0.56f);
		T.MoonRot = FRotator(16.f, 70.f, 0.f);
		T.MoonIntensity = 0.0f;
		T.SkyIntensity = 1.95f; // G-187, G-279: shade is dim, not black
		T.CaveSkyScale = 0.38f;
		T.SkyTint = FLinearColor(0.88f, 0.86f, 0.98f);
		T.FogDensity = 0.010f;
		T.FogColor = FLinearColor(0.72f, 0.68f, 0.76f);
		T.NightLightAlpha = 0.28f;
		T.bShowSun = true;
		T.bShowMoon = false;
		T.bShowStars = false;
		break;

	case EIslandAtmospherePreset::Evening_Sunset:
		// Big fiery sun right on the West horizon, Moon just peeking up in East!
		T.SunRot = FRotator(-5.f, -8.f, 0.f);
		T.SunIntensity = 2.6f;
		T.SunColor = FLinearColor(1.0f, 0.42f, 0.16f);
		T.MoonRot = FRotator(-14.f, 165.f, 0.f);
		T.MoonIntensity = 0.25f;
		T.SkyIntensity = 2.20f;
		T.CaveSkyScale = 0.22f;
		T.SkyTint = FLinearColor(0.90f, 0.62f, 0.58f);
		T.FogDensity = 0.0115f;
		T.FogColor = FLinearColor(0.68f, 0.34f, 0.26f);
		T.NightLightAlpha = 0.88f;
		T.bShowSun = true;
		T.bShowMoon = false;
		T.bShowStars = false;
		break;

	case EIslandAtmospherePreset::Night_Moon:
		// CRITICAL: Sun pitched ABOVE +14 deg (BELOW horizon!) so UE5 SkyAtmosphere turns TRUE DARK NIGHT!
		// MoonLight casts crisp silver-blue moonlight & big glowing Moon shines high in the starry sky!
		T.SunRot = FRotator(16.f, 25.f, 0.f);
		T.SunIntensity = 0.0f;
		T.SunColor = FLinearColor(0.1f, 0.15f, 0.3f);
		T.MoonRot = FRotator(-44.f, 130.f, 0.f);
		T.MoonIntensity = 1.55f;
		T.MoonColor = FLinearColor(0.48f, 0.68f, 1.0f);
		T.SkyIntensity = 0.95f; // G-187: moonlit shade can be read, the night stays blue
		T.SkyTint = FLinearColor(0.22f, 0.31f, 0.50f);
		T.CaveSkyScale = 0.16f;
		T.FogDensity = 0.0135f;
		T.FogColor = FLinearColor(0.03f, 0.06f, 0.14f);
		T.NightLightAlpha = 1.0f;
		T.bShowSun = false;
		T.bShowMoon = true;
		T.bShowStars = true;
		break;

	case EIslandAtmospherePreset::Day_Noon:
	default:
		// High bright tropical sun overhead!
		T.SunRot = FRotator(-60.f, -55.f, 0.f);
		T.SunIntensity = 5.2f;
		T.SunColor = FLinearColor(1.0f, 0.96f, 0.88f);
		T.MoonRot = FRotator(20.f, 125.f, 0.f);
		T.MoonIntensity = 0.0f;
		T.SkyIntensity = 1.90f;
		T.CaveSkyScale = 0.53f;
		T.SkyTint = FLinearColor(0.88f, 0.95f, 1.0f);
		T.FogDensity = 0.007f;
		T.FogColor = FLinearColor(0.44f, 0.68f, 0.90f);
		T.NightLightAlpha = 0.12f;
		T.bShowSun = true;
		T.bShowMoon = false;
		T.bShowStars = false;
		break;
	}
	return T;
}

AIslandAtmosphereController::FAtmosphereTarget AIslandAtmosphereController::ComputeTargetForState(EDayPhase Phase, float TimeRemaining) const
{
	if (Phase == EDayPhase::Night)
	{
		// Moon rises in East (t=0 -> pitch -14), peaks overhead (t=0.5 -> pitch -56), sets in West (t=1 -> pitch -14)!
		const float P = FMath::Clamp(1.0f - (TimeRemaining / GetScheduledPhaseLength(GetWorld(), EDayPhase::Night)), 0.0f, 1.0f);
		FAtmosphereTarget T = ComputeTargetForPreset(EIslandAtmospherePreset::Night_Moon);
		const float MoonPitch = -14.0f - 44.0f * FMath::Sin(P * PI);
		const float MoonYaw   = FMath::Lerp(175.0f, 65.0f, P);
		T.MoonRot = FRotator(MoonPitch, MoonYaw, 0.0f);
		return T;
	}
	if (Phase == EDayPhase::EveningBridgeCheck)
	{
		return ComputeTargetForPreset(EIslandAtmospherePreset::Evening_Sunset);
	}

	// Day phase (DayDuration -> 0s): Real rising & setting Sun arc!
	const float P = FMath::Clamp(1.0f - (TimeRemaining / GetScheduledPhaseLength(GetWorld(), EDayPhase::Day)), 0.0f, 1.0f);
	const FAtmosphereTarget Morning = ComputeTargetForPreset(EIslandAtmospherePreset::Day_Morning);
	const FAtmosphereTarget Noon    = ComputeTargetForPreset(EIslandAtmospherePreset::Day_Noon);
	const FAtmosphereTarget Sunset  = ComputeTargetForPreset(EIslandAtmospherePreset::Evening_Sunset);

	auto LerpT = [](const FAtmosphereTarget& A, const FAtmosphereTarget& B, float Alpha) -> FAtmosphereTarget
	{
		FAtmosphereTarget R = (Alpha < 0.5f) ? A : B;
		R.SunIntensity    = FMath::Lerp(A.SunIntensity, B.SunIntensity, Alpha);
		R.SunColor        = FMath::Lerp(A.SunColor, B.SunColor, Alpha);
		R.MoonIntensity   = FMath::Lerp(A.MoonIntensity, B.MoonIntensity, Alpha);
		R.SkyIntensity    = FMath::Lerp(A.SkyIntensity, B.SkyIntensity, Alpha);
		R.SkyTint         = FMath::Lerp(A.SkyTint, B.SkyTint, Alpha);
		R.CaveSkyScale    = FMath::Lerp(A.CaveSkyScale, B.CaveSkyScale, Alpha);
		R.FogDensity      = FMath::Lerp(A.FogDensity, B.FogDensity, Alpha);
		R.FogColor        = FMath::Lerp(A.FogColor, B.FogColor, Alpha);
		R.NightLightAlpha = FMath::Lerp(A.NightLightAlpha, B.NightLightAlpha, Alpha);
		return R;
	};

	FAtmosphereTarget Out = (P < 0.40f)
		? LerpT(Morning, Noon, P / 0.40f)
		: (P < 0.78f ? Noon : LerpT(Noon, Sunset, (P - 0.78f) / 0.22f));

	// Continuous smooth parabolic Sun arc from East (-115) -> Overhead -> West (-5)!
	const float SunPitch = -6.0f - 58.0f * FMath::Sin(P * PI);
	const float SunYaw   = FMath::Lerp(-115.0f, -5.0f, P);
	Out.SunRot = FRotator(SunPitch, SunYaw, 0.0f);
	Out.bShowSun = true;
	Out.bShowMoon = false;
	Out.bShowStars = false;
	return Out;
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
		// G-278: a light that comes or goes stays where it is and only changes its brightness; turning meanwhile, it swept every shadow across the island
		const auto Turn = [&](FRotator& Now, const FRotator& To, float Bright, float BrightTo)
		{
			if (Bright < 0.03f)
			{
				Now = To; // nobody sees it jump
			}
			else if (BrightTo > 0.0f)
			{
				Now = FMath::RInterpTo(Now, To, DeltaTime, TransitionSpeed);
			}
		};
		Turn(CurrentState.SunRot, Target.SunRot, CurrentState.SunIntensity, Target.SunIntensity);
		Turn(CurrentState.MoonRot, Target.MoonRot, CurrentState.MoonIntensity, Target.MoonIntensity);
		CurrentState.SunIntensity    = FMath::Lerp(CurrentState.SunIntensity, Target.SunIntensity, Alpha);
		CurrentState.SunColor        = FMath::Lerp(CurrentState.SunColor, Target.SunColor, Alpha);
		CurrentState.MoonIntensity   = FMath::Lerp(CurrentState.MoonIntensity, Target.MoonIntensity, Alpha);
		CurrentState.MoonColor       = FMath::Lerp(CurrentState.MoonColor, Target.MoonColor, Alpha);
		CurrentState.SkyIntensity    = FMath::Lerp(CurrentState.SkyIntensity, Target.SkyIntensity, Alpha);
		CurrentState.SkyTint         = FMath::Lerp(CurrentState.SkyTint, Target.SkyTint, Alpha);
		CurrentState.CaveSkyScale    = FMath::Lerp(CurrentState.CaveSkyScale, Target.CaveSkyScale, Alpha);
		CurrentState.FogDensity      = FMath::Lerp(CurrentState.FogDensity, Target.FogDensity, Alpha);
		CurrentState.FogColor        = FMath::Lerp(CurrentState.FogColor, Target.FogColor, Alpha);
		CurrentState.NightLightAlpha = FMath::Lerp(CurrentState.NightLightAlpha, Target.NightLightAlpha, Alpha);
		CurrentState.bShowSun        = Target.bShowSun;
		CurrentState.bShowMoon       = Target.bShowMoon;
		CurrentState.bShowStars      = Target.bShowStars;
	}

	if (SunLight)
	{
		SunLight->SetActorRotation(CurrentState.SunRot);
		if (UDirectionalLightComponent* DLC = Cast<UDirectionalLightComponent>(SunLight->GetLightComponent()))
		{
			DLC->SetIntensity(CurrentState.SunIntensity);
			DLC->SetLightColor(CurrentState.SunColor);
			// G-297: sun and moon would otherwise compete for forward shading, fog and water (an on-screen warning in the evening). The engine
			// makes 0 of everything below 0, so the brighter one gets 1 and the other 0
			DLC->SetForwardShadingPriority(CurrentState.MoonIntensity > CurrentState.SunIntensity ? 0 : 1);
		}
	}

	if (MoonLight)
	{
		MoonLight->SetActorRotation(CurrentState.MoonRot);
		if (UDirectionalLightComponent* MLC = Cast<UDirectionalLightComponent>(MoonLight->GetLightComponent()))
		{
			MLC->SetForwardShadingPriority(CurrentState.MoonIntensity > CurrentState.SunIntensity ? 1 : 0);
			if (bMoonOnSea != CurrentState.bShowMoon)
			{
				// Its streak on the sea without a moon above it looks like a second sun (G-297). Only at the change: ARocketFlightView has its own values
				bMoonOnSea = CurrentState.bShowMoon;
				MLC->SetSpecularScale(bMoonOnSea ? 1.f : 0.f);
			}
			MLC->SetVisibility(CurrentState.MoonIntensity > 0.05f);
			MLC->SetIntensity(CurrentState.MoonIntensity);
			MLC->SetLightColor(CurrentState.MoonColor);
		}
	}

	// Position visible glowing Sun & Moon discs in the sky along the exact light direction!
	// G-279: seen from the eye, else they stand beside the light and its glitter on the sea (there were two suns)
	FVector Anchor(0.0f, -4000.0f, 500.0f);
	if (const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr; PC && PC->IsLocalController() && PC->PlayerCameraManager)
	{
		Anchor = PC->PlayerCameraManager->GetCameraLocation();
	}
	if (CelestialSun)
	{
		const FVector SunDir = -CurrentState.SunRot.Vector();
		CelestialSun->SetActorLocation(Anchor + SunDir * CelestialOrbitDistance);
		CelestialSun->SetActorHiddenInGame(true);
		if (CelestialSun->GetStaticMeshComponent())
		{
			CelestialSun->GetStaticMeshComponent()->SetVisibility(CurrentState.bShowSun); // still there for a preview in the editor
		}
	}

	if (CelestialMoon)
	{
		const FVector MoonDir = -CurrentState.MoonRot.Vector();
		CelestialMoon->SetActorLocation(Anchor + MoonDir * (CelestialOrbitDistance * 0.90f));
		CelestialMoon->SetActorHiddenInGame(!CurrentState.bShowMoon);
		if (CelestialMoon->GetStaticMeshComponent())
		{
			CelestialMoon->GetStaticMeshComponent()->SetVisibility(CurrentState.bShowMoon);
		}
	}

	if (NightStarDome)
	{
		// G-297: they come out and go in softly, and they stand round the eye (they moved past him when he walked)
		StarLight = bInstant ? (CurrentState.bShowStars ? 1.0f : 0.0f) : FMath::FInterpConstantTo(StarLight, CurrentState.bShowStars ? 1.0f : 0.0f, DeltaTime, 0.25f);
		NightStarDome->SetActorHiddenInGame(StarLight <= 0.0f);
		if (UStaticMeshComponent* Stars = NightStarDome->GetStaticMeshComponent())
		{
			Stars->SetVisibility(StarLight > 0.0f);
			Stars->SetCustomPrimitiveDataFloat(0, StarLight);
			Stars->SetCustomPrimitiveDataFloat(1, 0.0f);
			if (StarLight > 0.0f && Stars->Mobility == EComponentMobility::Movable)
			{
				NightStarDome->SetActorLocation(Anchor);
			}
		}
	}

	if (SkyLight && SkyLight->GetLightComponent())
	{
		SkyLight->GetLightComponent()->SetIntensity(CurrentState.SkyIntensity * FMath::Lerp(1.0f, CurrentState.CaveSkyScale, ACaveEntrancePortalActor::GetCameraCaveAir(GetWorld())));
		SkyLight->GetLightComponent()->SetLightColor(CurrentState.SkyTint);
	}

	if (HeightFog && HeightFog->GetComponent())
	{
		float Density = CurrentState.FogDensity;
		FLinearColor Color = CurrentState.FogColor;
		ACaveEntrancePortalActor::BlendFog(GetWorld(), Density, Color); // G-174: into the mine without a jump
		HeightFog->GetComponent()->SetFogDensity(Density);
		HeightFog->GetComponent()->SetFogInscatteringColor(Color);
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

void AIslandAtmosphereController::UpdateNightLamps(float NightAlpha)
{
	const float Power = FMath::SmoothStep(static_cast<float>(NightLampRange.X), static_cast<float>(NightLampRange.Y), NightAlpha);
	if (Power == NightLampPower || (FMath::Abs(Power - NightLampPower) < 0.01f && Power > 0.0f && Power < 1.0f))
	{
		return;
	}
	NightLampPower = Power;
	const bool bOn = Power > 0.0f;
	for (const FNightLampLight& Lamp : NightLampLights)
	{
		if (ULightComponent* Light = Lamp.Light.Get())
		{
			Light->SetIntensity(Lamp.BaseIntensity * Power);
			Light->SetVisibility(bOn);
		}
	}
	for (const TWeakObjectPtr<UStaticMeshComponent>& Weak : NightLampMeshes)
	{
		if (UStaticMeshComponent* Mesh = Weak.Get())
		{
			Mesh->SetCustomPrimitiveDataFloat(0, Power);
			if (Mesh->GetOwner() && Mesh->GetOwner()->ActorHasTag(FName("NightLampBeam")))
			{
				Mesh->SetVisibility(bOn);
			}
		}
	}
}

void AIslandAtmosphereController::UpdateSearchlights(float DeltaTime, float NightAlpha)
{
	UpdateNightLamps(NightAlpha);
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

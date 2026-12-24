#include "Environment/RYUnderwaterView.h"

#include "Components/LightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/IslandAtmosphereController.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

URYUnderwaterView::URYUnderwaterView()
{
	// Loaded with the class: the first dive must not wait for the disk or for a shader
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> ViewFinder(TEXT("/Game/Art/VFX/Water/M_UnderwaterView.M_UnderwaterView"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> HushFinder(TEXT("/Game/Art/VFX/Water/M_UnderwaterHush.M_UnderwaterHush"));
	ViewMaterial = ViewFinder.Object;
	HushMaterial = HushFinder.Object;
}

bool URYUnderwaterView::ShouldCreateSubsystem(UObject* Outer) const
{
	// a dedicated server draws nothing
	return Super::ShouldCreateSubsystem(Outer) && !IsRunningDedicatedServer();
}

bool URYUnderwaterView::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId URYUnderwaterView::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(URYUnderwaterView, STATGROUP_Tickables);
}

void URYUnderwaterView::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (!ViewMaterial || InWorld.GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.ObjectFlags |= RF_Transient;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Volume = InWorld.SpawnActor<APostProcessVolume>(Params);
	if (!Volume)
	{
		return;
	}
	ViewInstance = UMaterialInstanceDynamic::Create(ViewMaterial, this);
	Volume->bUnbound = true;
	Volume->bEnabled = false;
	Volume->Priority = 100.f; // over the map's own
	Volume->Settings.AddBlendable(ViewInstance, 1.f);
	if (HushMaterial)
	{
		Volume->Settings.AddBlendable(HushMaterial, 1.f);
	}
	// The eye keeps the brightness it came with: the blue does not depend on it, and coming up again does not dazzle
	Volume->Settings.bOverride_AutoExposureSpeedUp = true;
	Volume->Settings.bOverride_AutoExposureSpeedDown = true;
	Volume->Settings.AutoExposureSpeedUp = 0.02f;
	Volume->Settings.AutoExposureSpeedDown = 0.02f;
}

bool URYUnderwaterView::IsEyeUnder(const FVector& Eye, float& OutSurfaceZ) const
{
	// The mines and caves under sea level are not covered by the sea water boxes: there it stays dry
	if (!USeaWaterLibrary::GetWaterSurfaceAt(this, Eye, OutSurfaceZ))
	{
		return false;
	}
	const double Above = Eye.Z - OutSurfaceZ;
	return Above < (bUnder ? SwitchOffAbove : SwitchOnAbove)
		&& (Above > -SwitchOffAbove || USeaWaterLibrary::IsPointInWater(this, Eye)); // under the bottom of the box is no water either
}

float URYUnderwaterView::DayLight()
{
	if (!Atmosphere.IsValid())
	{
		for (TActorIterator<AIslandAtmosphereController> It(GetWorld()); It; ++It)
		{
			Atmosphere = *It;
			break;
		}
	}
	const ADirectionalLight* Sun = Atmosphere.IsValid() ? Atmosphere->SunLight.Get() : nullptr;
	const ULightComponent* Light = Sun ? Sun->GetLightComponent() : nullptr;
	return Light ? FMath::Clamp(Light->Intensity / FMath::Max(0.1f, FullSunIntensity), 0.f, 1.f) : 1.f; // a test map without a sky: day
}

void URYUnderwaterView::SetUnder(bool bNewUnder)
{
	bUnder = bNewUnder;
	Volume->bEnabled = bNewUnder;
}

void URYUnderwaterView::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!Volume || !ViewInstance)
	{
		return;
	}
	const APlayerController* Local = GEngine ? GEngine->GetFirstLocalPlayerController(GetWorld()) : nullptr;
	if (!Local)
	{
		if (bUnder)
		{
			SetUnder(false);
		}
		return;
	}
	// Whatever this player looks through: his own eyes, a seat, the body he watches
	FVector Eye;
	FRotator Look;
	Local->GetPlayerViewPoint(Eye, Look);

	// The camera of this frame is set after this tick: take the step it is about to make, or falling in shows the bare island for a frame
	const double Step = Eye.Z - LastEyeZ;
	LastEyeZ = Eye.Z;
	if (FMath::Abs(Step) < 100.0)
	{
		Eye.Z += Step;
	}

	float SurfaceZ = 0.f;
	const bool bNowUnder = IsEyeUnder(Eye, SurfaceZ);
	if (bNowUnder != bUnder)
	{
		SetUnder(bNowUnder);
	}
	if (bUnder)
	{
		static const FName SurfaceName(TEXT("SurfaceZ"));
		static const FName LightName(TEXT("Light"));
		ViewInstance->SetScalarParameterValue(SurfaceName, SurfaceZ);
		ViewInstance->SetScalarParameterValue(LightName, DayLight());
	}
}

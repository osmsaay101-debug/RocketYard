#include "UI/ItemUpgradePreviewStage.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"

UStaticMesh* AItemUpgradePreviewStage::LoadUpgradeAttachmentMesh(int32 ToolIndex, int32 TierLevel)
{
	if (TierLevel < 2 || TierLevel > 5 || ToolIndex < 0 || ToolIndex > 5)
	{
		return nullptr;
	}
	static const TCHAR* ToolPrefixes[6] = { TEXT("PickAxe"), TEXT("Hoe"), TEXT("Rod"), TEXT("Flash"), TEXT("Axe"), TEXT("Basket") };
	const FString AssetPath = FString::Printf(
		TEXT("/Game/Art/Tools/Upgrades/SM_Upg_%s_Lv%d.SM_Upg_%s_Lv%d"),
		ToolPrefixes[ToolIndex], TierLevel, ToolPrefixes[ToolIndex], TierLevel);
	return LoadObject<UStaticMesh>(nullptr, *AssetPath);
}

AItemUpgradePreviewStage::AItemUpgradePreviewStage()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = false;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	// Outer turntable pivot: rotates purely in centered Yaw & Pitch around (0,0,0) -> ZERO wobble!
	ItemPivot = CreateDefaultSubobject<USceneComponent>(TEXT("ItemPivot"));
	ItemPivot->SetupAttachment(RootScene);
	ItemPivot->SetRelativeLocation(FVector::ZeroVector);

	// Clean upright display tilt applied around the mesh's TRUE geometric center
	MeshCenterTilt = CreateDefaultSubobject<USceneComponent>(TEXT("MeshCenterTilt"));
	MeshCenterTilt->SetupAttachment(ItemPivot);
	MeshCenterTilt->SetRelativeLocation(FVector::ZeroVector);

	PreviewMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PreviewMesh"));
	PreviewMesh->SetupAttachment(MeshCenterTilt);
	PreviewMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	PreviewMesh->SetCastShadow(false);
	PreviewMesh->SetBoundsScale(10.f);

	SecondaryReelMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SecondaryReelMesh"));
	SecondaryReelMesh->SetupAttachment(PreviewMesh);
	SecondaryReelMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SecondaryReelMesh->SetCastShadow(false);
	SecondaryReelMesh->SetBoundsScale(10.f);
	SecondaryReelMesh->SetVisibility(false);

	// 4 cumulative 3D upgrade attachment slots (LV.2, LV.3, LV.4, LV.5) attached at exact local origin of PreviewMesh
	for (int32 i = 0; i < 4; ++i)
	{
		UStaticMeshComponent* Att = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("UpgradeAttach_Lv%d"), i + 2));
		Att->SetupAttachment(PreviewMesh);
		Att->SetRelativeLocation(FVector::ZeroVector);
		Att->SetRelativeRotation(FRotator::ZeroRotator);
		Att->SetRelativeScale3D(FVector(1.f));
		Att->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Att->SetCastShadow(false);
		Att->SetBoundsScale(10.f);
		Att->SetVisibility(false);
		UpgradeAttachMeshes.Add(Att);
	}

	SceneCapture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("SceneCapture"));
	SceneCapture->SetupAttachment(RootScene);
	SceneCapture->SetRelativeLocation(FVector(-118.f, 0.f, 2.f));
	SceneCapture->SetRelativeRotation(FRotator(-1.f, 0.f, 0.f));
	SceneCapture->FOVAngle = 38.f;
	SceneCapture->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	SceneCapture->CaptureSource = ESceneCaptureSource::SCS_SceneColorSceneDepth;
	SceneCapture->bCaptureEveryFrame = false;
	SceneCapture->bCaptureOnMovement = false;
	SceneCapture->bAlwaysPersistRenderingState = true;
	SceneCapture->ShowFlags.SetAtmosphere(false);
	SceneCapture->ShowFlags.SetFog(false);
	SceneCapture->ShowFlags.SetSkyLighting(false);
	SceneCapture->ShowFlags.SetMotionBlur(false);

	// 3-Point Warm Forge Studio Lighting (non-inverse-squared for consistent rich illumination)
	KeyLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("KeyLight"));
	KeyLight->SetupAttachment(RootScene);
	KeyLight->SetRelativeLocation(FVector(-110.f, -95.f, 95.f));
	KeyLight->SetLightColor(FLinearColor(1.0f, 0.92f, 0.78f));
	KeyLight->bUseInverseSquaredFalloff = false;
	KeyLight->SetIntensity(5.2f);
	KeyLight->SetAttenuationRadius(600.f);
	KeyLight->SetCastShadows(false);

	RimLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("RimLight"));
	RimLight->SetupAttachment(RootScene);
	RimLight->SetRelativeLocation(FVector(105.f, 85.f, 80.f));
	RimLight->SetLightColor(FLinearColor(1.0f, 0.62f, 0.22f));
	RimLight->bUseInverseSquaredFalloff = false;
	RimLight->SetIntensity(7.0f);
	RimLight->SetAttenuationRadius(600.f);
	RimLight->SetCastShadows(false);

	FillLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FillLight"));
	FillLight->SetupAttachment(RootScene);
	FillLight->SetRelativeLocation(FVector(-90.f, 105.f, -35.f));
	FillLight->SetLightColor(FLinearColor(0.62f, 0.78f, 0.98f));
	FillLight->bUseInverseSquaredFalloff = false;
	FillLight->SetIntensity(2.8f);
	FillLight->SetAttenuationRadius(600.f);
	FillLight->SetCastShadows(false);

	UpgradeFlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("UpgradeFlashLight"));
	UpgradeFlashLight->SetupAttachment(RootScene);
	UpgradeFlashLight->SetRelativeLocation(FVector(-70.f, 0.f, 20.f));
	UpgradeFlashLight->SetLightColor(FLinearColor(1.0f, 0.84f, 0.32f));
	UpgradeFlashLight->bUseInverseSquaredFalloff = false;
	UpgradeFlashLight->SetIntensity(0.f);
	UpgradeFlashLight->SetAttenuationRadius(500.f);
	UpgradeFlashLight->SetCastShadows(false);

	// G-82: only these four light the tool; the sun of the island reaches the stage too and washed it out
	TInlineComponentArray<UActorComponent*> Parts(this);
	for (UActorComponent* Part : Parts)
	{
		if (UPrimitiveComponent* Seen = Cast<UPrimitiveComponent>(Part))
		{
			Seen->SetLightingChannels(false, false, true);
		}
		else if (ULightComponent* Light = Cast<ULightComponent>(Part))
		{
			Light->SetLightingChannels(false, false, true);
		}
	}
}

void AItemUpgradePreviewStage::RefreshShowOnlyList()
{
	if (!SceneCapture)
	{
		return;
	}
	SceneCapture->ShowOnlyComponents.Empty();
	if (PreviewMesh)
	{
		SceneCapture->ShowOnlyComponents.Add(PreviewMesh);
	}
	if (SecondaryReelMesh && SecondaryReelMesh->IsVisible())
	{
		SceneCapture->ShowOnlyComponents.Add(SecondaryReelMesh);
	}
	for (UStaticMeshComponent* Att : UpgradeAttachMeshes)
	{
		if (Att && Att->IsVisible())
		{
			SceneCapture->ShowOnlyComponents.Add(Att);
		}
	}
}

void AItemUpgradePreviewStage::SetStageActive(bool bActive)
{
	bStageActive = bActive;
	SetActorTickEnabled(bActive);

	if (bActive && !RenderTarget)
	{
		RenderTarget = NewObject<UTextureRenderTarget2D>(this, TEXT("RT_UpgradeItemPreview"));
		if (RenderTarget)
		{
			RenderTarget->RenderTargetFormat = ETextureRenderTargetFormat::RTF_RGBA16f;
			RenderTarget->ClearColor = FLinearColor(0.f, 0.f, 0.f, 65000.f);
			RenderTarget->bAutoGenerateMips = false;
			RenderTarget->InitAutoFormat(768, 768);
			RenderTarget->UpdateResourceImmediate(true);
		}
	}

	if (SceneCapture)
	{
		SceneCapture->TextureTarget = bActive ? RenderTarget.Get() : nullptr;
		RefreshShowOnlyList();
		SceneCapture->bCaptureEveryFrame = bActive;
		if (bActive)
		{
			SceneCapture->CaptureScene();
		}
	}
}

void AItemUpgradePreviewStage::UpdateToolUpgradeAttachments(int32 ToolIndex, int32 ToolLevel)
{
	for (int32 i = 0; i < UpgradeAttachMeshes.Num(); ++i)
	{
		UStaticMeshComponent* Att = UpgradeAttachMeshes[i];
		if (!Att)
		{
			continue;
		}
		const int32 TierLv = i + 2; // 2..5
		const bool bUnlocked = (ToolLevel >= TierLv);
		if (bUnlocked)
		{
			UStaticMesh* AttMesh = LoadUpgradeAttachmentMesh(ToolIndex, TierLv);
			Att->SetStaticMesh(AttMesh);
			Att->SetVisibility(AttMesh != nullptr);
		}
		else
		{
			Att->SetStaticMesh(nullptr);
			Att->SetVisibility(false);
		}
	}
	RefreshShowOnlyList();
	if (bStageActive && SceneCapture)
	{
		SceneCapture->CaptureScene();
	}
}

void AItemUpgradePreviewStage::ShowToolMesh(int32 ToolIndex, int32 ToolLevel, UStaticMesh* MainMesh, UStaticMesh* OptionalReelMesh)
{
	if (!PreviewMesh)
	{
		return;
	}

	PreviewMesh->SetStaticMesh(MainMesh);

	// Center the mesh's EXACT bounding midpoint onto MeshCenterTilt's (0,0,0) BEFORE applying any display tilt -> ZERO wobble!
	if (MainMesh)
	{
		const FBoxSphereBounds Bounds = MainMesh->GetBounds();
		const float MaxExtent = FMath::Max3(Bounds.BoxExtent.X, Bounds.BoxExtent.Y, Bounds.BoxExtent.Z);
		const float DesiredHalfExtent = 34.f;
		const float UniformScale = (MaxExtent > 1.f) ? FMath::Clamp(DesiredHalfExtent / MaxExtent, 0.12f, 4.0f) : 1.0f;

		PreviewMesh->SetRelativeScale3D(FVector(UniformScale));
		PreviewMesh->SetRelativeRotation(FRotator::ZeroRotator);
		PreviewMesh->SetRelativeLocation(-Bounds.Origin * UniformScale);

		// Clean subtle display cant around the true center (no eccentric orbit!)
		if (MeshCenterTilt)
		{
			const float TiltRoll = (ToolIndex == 3 || ToolIndex == 5) ? 0.f : -16.f;
			MeshCenterTilt->SetRelativeRotation(FRotator(0.f, 0.f, TiltRoll));
		}
	}

	if (SecondaryReelMesh)
	{
		const bool bShowReel = (ToolIndex == 2 && OptionalReelMesh != nullptr);
		SecondaryReelMesh->SetStaticMesh(bShowReel ? OptionalReelMesh : nullptr);
		SecondaryReelMesh->SetVisibility(bShowReel);
		if (bShowReel)
		{
			SecondaryReelMesh->SetRelativeLocation(FVector(16.f, 0.f, -6.f));
			SecondaryReelMesh->SetRelativeRotation(FRotator::ZeroRotator);
			SecondaryReelMesh->SetRelativeScale3D(FVector(1.f));
		}
	}

	// G-82: the pick and the axe are two ends of one tool: it starts with the end that is asked for in front, from its side
	UserYawDeg = ToolIndex == 4 ? 62.f : ToolIndex == 0 ? -118.f : -20.f;
	UserPitchDeg = 6.f;
	ItemPivot->SetRelativeRotation(FRotator(UserPitchDeg, UserYawDeg, 0.f));
	CameraDistCm = 118.f;
	DragCooldownTimer = 0.f;

	UpdateToolUpgradeAttachments(ToolIndex, ToolLevel);
}

void AItemUpgradePreviewStage::AddDragRotation(float DeltaYawDeg, float DeltaPitchDeg)
{
	UserYawDeg = FMath::Fmod(UserYawDeg + DeltaYawDeg, 360.f);
	UserPitchDeg = FMath::Clamp(UserPitchDeg + DeltaPitchDeg, -70.f, 70.f);
	DragCooldownTimer = 2.0f;
}

void AItemUpgradePreviewStage::AddZoomDelta(float WheelDelta)
{
	CameraDistCm = FMath::Clamp(CameraDistCm - WheelDelta * 10.f, 72.f, 165.f);
}

void AItemUpgradePreviewStage::TriggerUpgradeFlash()
{
	UpgradeFlashTimer = 0.75f;
}

void AItemUpgradePreviewStage::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bStageActive)
	{
		return;
	}

	IdleTime += DeltaSeconds;
	if (DragCooldownTimer > 0.f)
	{
		DragCooldownTimer = FMath::Max(0.f, DragCooldownTimer - DeltaSeconds);
	}
	else
	{
		UserYawDeg = FMath::Fmod(UserYawDeg + DeltaSeconds * 18.f, 360.f);
	}

	if (UpgradeFlashTimer > 0.f)
	{
		UpgradeFlashTimer = FMath::Max(0.f, UpgradeFlashTimer - DeltaSeconds);
		const float Pulse = FMath::Sin((UpgradeFlashTimer / 0.75f) * PI);
		UserYawDeg = FMath::Fmod(UserYawDeg + DeltaSeconds * 220.f * Pulse, 360.f);
		if (UpgradeFlashLight)
		{
			UpgradeFlashLight->SetIntensity(24.0f * Pulse);
		}
	}
	else if (UpgradeFlashLight)
	{
		UpgradeFlashLight->SetIntensity(0.f);
	}

	if (ItemPivot)
	{
		const float BobZ = FMath::Sin(IdleTime * 2.1f) * 1.8f;
		ItemPivot->SetRelativeLocation(FVector(0.f, 0.f, BobZ));
		// Pure centered Yaw turntable + Pitch tilt (no Roll wobble!)
		ItemPivot->SetRelativeRotation(FRotator(UserPitchDeg, UserYawDeg, 0.f));
	}

	if (SceneCapture)
	{
		SceneCapture->SetRelativeLocation(FVector(-CameraDistCm, 0.f, 2.f));
	}
}

#include "UI/ItemUpgradePreviewStage.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"

AItemUpgradePreviewStage::AItemUpgradePreviewStage()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = false;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	ItemPivot = CreateDefaultSubobject<USceneComponent>(TEXT("ItemPivot"));
	ItemPivot->SetupAttachment(RootScene);
	ItemPivot->SetRelativeLocation(FVector::ZeroVector);

	PreviewMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PreviewMesh"));
	PreviewMesh->SetupAttachment(ItemPivot);
	PreviewMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	PreviewMesh->SetCastShadow(false);
	PreviewMesh->SetBoundsScale(10.f);

	SecondaryReelMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SecondaryReelMesh"));
	SecondaryReelMesh->SetupAttachment(PreviewMesh);
	SecondaryReelMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SecondaryReelMesh->SetCastShadow(false);
	SecondaryReelMesh->SetBoundsScale(10.f);
	SecondaryReelMesh->SetVisibility(false);

	SceneCapture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("SceneCapture"));
	SceneCapture->SetupAttachment(RootScene);
	SceneCapture->SetRelativeLocation(FVector(-118.f, 0.f, 4.f));
	SceneCapture->SetRelativeRotation(FRotator(-2.f, 0.f, 0.f));
	SceneCapture->FOVAngle = 38.f;
	SceneCapture->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	// SCS_SceneColorSceneDepth writes exact SceneDepth (cm) into Alpha so M_UI_ItemPreview3D cuts out background with 100% reliability!
	SceneCapture->CaptureSource = ESceneCaptureSource::SCS_SceneColorSceneDepth;
	SceneCapture->bCaptureEveryFrame = false;
	SceneCapture->bCaptureOnMovement = false;
	SceneCapture->bAlwaysPersistRenderingState = true;
	SceneCapture->ShowFlags.SetAtmosphere(false);
	SceneCapture->ShowFlags.SetFog(false);
	SceneCapture->ShowFlags.SetSkyLighting(false);
	SceneCapture->ShowFlags.SetMotionBlur(false);

	// 3-Point Warm Forge Studio Lighting (non-inverse-squared so brightness is consistent & rich!)
	KeyLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("KeyLight"));
	KeyLight->SetupAttachment(RootScene);
	KeyLight->SetRelativeLocation(FVector(-110.f, -95.f, 95.f));
	KeyLight->SetLightColor(FLinearColor(1.0f, 0.92f, 0.78f));
	KeyLight->bUseInverseSquaredFalloff = false;
	KeyLight->SetIntensity(8.5f);
	KeyLight->SetAttenuationRadius(600.f);
	KeyLight->SetCastShadows(false);

	RimLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("RimLight"));
	RimLight->SetupAttachment(RootScene);
	RimLight->SetRelativeLocation(FVector(105.f, 85.f, 80.f));
	RimLight->SetLightColor(FLinearColor(1.0f, 0.62f, 0.22f));
	RimLight->bUseInverseSquaredFalloff = false;
	RimLight->SetIntensity(11.0f);
	RimLight->SetAttenuationRadius(600.f);
	RimLight->SetCastShadows(false);

	FillLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FillLight"));
	FillLight->SetupAttachment(RootScene);
	FillLight->SetRelativeLocation(FVector(-90.f, 105.f, -35.f));
	FillLight->SetLightColor(FLinearColor(0.62f, 0.78f, 0.98f));
	FillLight->bUseInverseSquaredFalloff = false;
	FillLight->SetIntensity(4.5f);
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
		SceneCapture->ShowOnlyComponents.Empty();
		if (PreviewMesh)
		{
			SceneCapture->ShowOnlyComponents.Add(PreviewMesh);
		}
		if (SecondaryReelMesh && SecondaryReelMesh->IsVisible())
		{
			SceneCapture->ShowOnlyComponents.Add(SecondaryReelMesh);
		}
		SceneCapture->bCaptureEveryFrame = bActive;
		if (bActive)
		{
			SceneCapture->CaptureScene();
		}
	}
}

void AItemUpgradePreviewStage::ShowToolMesh(int32 ToolIndex, UStaticMesh* MainMesh, UStaticMesh* OptionalReelMesh)
{
	if (!PreviewMesh)
	{
		return;
	}

	PreviewMesh->SetStaticMesh(MainMesh);

	// Auto-center and normalize scale so every tool fills the 360-degree hero frame cleanly
	if (MainMesh)
	{
		const FBoxSphereBounds Bounds = MainMesh->GetBounds();
		const float MaxExtent = FMath::Max3(Bounds.BoxExtent.X, Bounds.BoxExtent.Y, Bounds.BoxExtent.Z);
		const float DesiredHalfExtent = 34.f;
		const float UniformScale = (MaxExtent > 1.f) ? FMath::Clamp(DesiredHalfExtent / MaxExtent, 0.12f, 4.0f) : 1.0f;

		PreviewMesh->SetRelativeScale3D(FVector(UniformScale));
		// Center mesh geometric midpoint directly onto ItemPivot origin
		PreviewMesh->SetRelativeLocation(-Bounds.Origin * UniformScale);

		// Heroic diagonal display angle matching Concept Artwork
		FRotator BaseMeshRot(0.f, 0.f, 0.f);
		if (ToolIndex == 0)      BaseMeshRot = FRotator(22.f, 0.f, -24.f);  // PickAxe
		else if (ToolIndex == 1) BaseMeshRot = FRotator(18.f, 0.f, -22.f);  // Hoe / Axe
		else if (ToolIndex == 2) BaseMeshRot = FRotator(14.f, 20.f, -32.f); // Fishing Rod
		else                     BaseMeshRot = FRotator(18.f, -15.f, -26.f);// Flashlight
		PreviewMesh->SetRelativeRotation(BaseMeshRot);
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

	UserYawDeg = -24.f;
	UserPitchDeg = 8.f;
	CameraDistCm = 118.f;
	DragCooldownTimer = 0.f;

	if (SceneCapture)
	{
		SceneCapture->ShowOnlyComponents.Empty();
		SceneCapture->ShowOnlyComponents.Add(PreviewMesh);
		if (SecondaryReelMesh && SecondaryReelMesh->IsVisible())
		{
			SceneCapture->ShowOnlyComponents.Add(SecondaryReelMesh);
		}
		if (bStageActive)
		{
			SceneCapture->CaptureScene();
		}
	}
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
		// Gentle cinematic turntable spin when player isn't dragging
		UserYawDeg = FMath::Fmod(UserYawDeg + DeltaSeconds * 16.f, 360.f);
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
		const float BobZ = FMath::Sin(IdleTime * 2.1f) * 2.2f;
		ItemPivot->SetRelativeLocation(FVector(0.f, 0.f, BobZ));
		ItemPivot->SetRelativeRotation(FRotator(UserPitchDeg, UserYawDeg, 0.f));
	}

	if (SceneCapture)
	{
		SceneCapture->SetRelativeLocation(FVector(-CameraDistCm, 0.f, 3.f));
	}
}

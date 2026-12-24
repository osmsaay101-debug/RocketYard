#include "UI/ItemUpgradePreviewStage.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Player/COMP_PrisonerTools.h"

UStaticMesh* AItemUpgradePreviewStage::LoadBasketPiece(int32 Level)
{
	return Level < 2 || Level > UCOMP_PrisonerTools::MaxToolLevel ? nullptr
		: LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Art/Tools/Upgrades/SM_Upg_Basket_Lv%d.SM_Upg_Basket_Lv%d"), Level, Level));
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

	RodHooks = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("RodHooks"));
	RodHooks->SetupAttachment(PreviewMesh);
	RodHooks->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RodHooks->SetCastShadow(false);
	RodHooks->SetBoundsScale(10.f);
	RodHooks->SetVisibility(false);

	// The corn basket's pieces, at the basket's own origin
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
		BasketPieces.Add(Att);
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
	if (RodHooks && RodHooks->IsVisible())
	{
		SceneCapture->ShowOnlyComponents.Add(RodHooks);
	}
	for (UStaticMeshComponent* Att : BasketPieces)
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

void AItemUpgradePreviewStage::ShowLevel(int32 ToolLevel)
{
	using FTools = UCOMP_PrisonerTools;
	UStaticMesh* Mesh = FTools::GetToolMesh(ShownTool, ToolLevel);
	PreviewMesh->SetStaticMesh(Mesh);
	if (const UStaticMesh* Largest = FTools::GetToolMesh(ShownTool, FTools::MaxToolLevel); Mesh && Largest)
	{
		// One scale for all levels: the tool is seen to grow. Its own middle stands on the pivot, so it does not wobble
		const float Half = ShownTool == FTools::Rod ? 44.f : 34.f; // the rod lies across the picture
		const float Scale = FMath::Clamp(Half / FMath::Max(1.f, static_cast<float>(Largest->GetBounds().BoxExtent.GetMax())), 0.12f, 4.f);
		PreviewMesh->SetRelativeTransform(FTransform(FQuat::Identity, -Mesh->GetBounds().Origin * Scale, FVector(Scale)));
	}

	UStaticMesh* Reel = ShownTool == FTools::Rod ? FTools::GetReelMesh(ToolLevel) : nullptr;
	SecondaryReelMesh->SetStaticMesh(Reel);
	SecondaryReelMesh->SetVisibility(Reel != nullptr);
	SecondaryReelMesh->SetRelativeLocation(FTools::ReelPlace);
	if (Reel)
	{
		FTools::HangHooksOnRod(RodHooks, ToolLevel);
	}
	RodHooks->SetVisibility(Reel != nullptr);

	for (int32 i = 0; i < BasketPieces.Num(); ++i)
	{
		UStaticMesh* Piece = ShownTool == FTools::Basket && ToolLevel >= i + 2 ? LoadBasketPiece(i + 2) : nullptr;
		BasketPieces[i]->SetStaticMesh(Piece);
		BasketPieces[i]->SetVisibility(Piece != nullptr);
	}
	RefreshShowOnlyList();
	if (bStageActive && SceneCapture)
	{
		SceneCapture->CaptureScene();
	}
}

void AItemUpgradePreviewStage::ShowTool(int32 ToolIndex, int32 ToolLevel)
{
	using FTools = UCOMP_PrisonerTools;
	ShownTool = ToolIndex;
	const bool bUpright = ToolIndex == FTools::Lamp || ToolIndex == FTools::Basket;
	MeshCenterTilt->SetRelativeRotation(FRotator(0.f, 0.f, bUpright ? 0.f : ToolIndex == FTools::Rod ? -40.f : -16.f));

	// The camera looks along +X: the pick and the axe strike to the right, the lamp shines at us, the rod's reel is on our side
	UserYawDeg = ToolIndex == FTools::Pick || ToolIndex == FTools::Axe ? 108.f : ToolIndex == FTools::Lamp ? 150.f : -20.f;
	UserPitchDeg = ToolIndex == FTools::Lamp ? -20.f : 6.f; // the lamp's strap is a flat ring: seen a little from above
	ItemPivot->SetRelativeRotation(FRotator(UserPitchDeg, UserYawDeg, 0.f));
	CameraDistCm = ToolIndex == FTools::Lamp ? 98.f : 118.f;
	DragCooldownTimer = 0.f;

	ShowLevel(ToolLevel);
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

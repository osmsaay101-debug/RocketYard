#include "UI/ItemUpgradePreviewStage.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SceneComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "ContentStreaming.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Player/COMP_PrisonerTools.h"
#include "UObject/ConstructorHelpers.h"

namespace UpgradeBench
{
	using FTools = UCOMP_PrisonerTools;

	// The bench: x away from the player, y to his right, z up, 0 = the planks (Tools/Blender/build_upgrade_bench_g152.py, which has the same camera)
	/** Below the mines, between the character stage (-5000) and the trade goods (-12000); the lights do not reach them */
	const FVector StagePlace(0.0, 0.0, -9000.0);
	constexpr float CameraPitch = 50.f;
	constexpr float CameraDistance = 254.f;
	/** What a 16:9 screen sees from left to right */
	constexpr float CameraFov = 40.f;
	constexpr int32 MostPictureHeight = 1440;

	/** The middle of the mat, a little left: the card on the right is wider than the rail on the left */
	const FVector MatMiddle(0.0, -6.5, 0.5);

	/** The lamp over the bench. The shadows in the bench's colours come from the same place (LAMP in build_upgrade_bench_g152.py) */
	const FVector LampPlace(45.0, -100.0, 155.0);
	/** The sheet for the tool's shadow (cm): from the bench's front edge to the wall. How wide the lamp's picture of the tool is and how far away it is taken */
	const FVector SheetPlace(4.0, 0.0, 0.62);
	const FVector2D SheetSize(108.0, 230.0);
	constexpr double LampWidth = 200.0;
	constexpr double LampAway = 170.0;
	constexpr int32 LampPixels = 768;

	constexpr float DropSeconds = 0.17f;
	constexpr float DropHeight = 9.f;
	constexpr float BounceSeconds = 0.13f;
	constexpr float BounceHeight = 1.1f;
	constexpr float StrikeSeconds = 0.62f;
	constexpr float RaiseSeconds = 0.17f;
	constexpr float MostPitch = 65.f;
	constexpr float DragRest = 1.6f;

	constexpr float StreamSeconds = 3.f;

	/** How a tool is put down: how long its longest side is there (cm) and which way it points (degrees from "away" to the right).
	 *  bStands: it stands as it is, turned by Turn, and Nearer (cm) to the player if it is high; the others lie on their flat side */
	struct FLies
	{
		float Long;
		float Turn;
		bool bStands = false;
		float Nearer = 0.f;
	};
	FLies GetLies(int32 Tool)
	{
		switch (Tool)
		{
		case FTools::Rod: return { 104.f, 56.f };
		case FTools::Lamp: return { 58.f, 205.f, true };
		case FTools::Basket: return { 44.f, 24.f, true, 9.f };
		case FTools::Bag: return { 46.f, 200.f, true, 6.f };
		default: return { 80.f, 36.f };
		}
	}

	/** Half of a handle's thickness (cm of the model) */
	constexpr float HandleHalf = 3.f;

	/** It falls on the mat, then one small hop */
	float GetHeight(float Since)
	{
		if (Since < DropSeconds)
		{
			return DropHeight * (1.f - FMath::Square(Since / DropSeconds));
		}
		const float Hop = (Since - DropSeconds) / BounceSeconds;
		return Hop < 1.f ? BounceHeight * 4.f * Hop * (1.f - Hop) : 0.f;
	}
}

UStaticMesh* AItemUpgradePreviewStage::LoadBasketPiece(int32 Level)
{
	return Level < 2 || Level > UCOMP_PrisonerTools::MaxToolLevel ? nullptr
		: LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Art/Tools/Upgrades/SM_Upg_Basket_Lv%d.SM_Upg_Basket_Lv%d"), Level, Level));
}

AItemUpgradePreviewStage::AItemUpgradePreviewStage()
{
	using namespace UpgradeBench;
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = false;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	BenchTop = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BenchTop"));
	BenchKit = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BenchKit"));
	Hammer = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Hammer"));
	ToolMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ToolMesh"));
	ReelMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ReelMesh"));
	RodHooks = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("RodHooks"));
	for (UStaticMeshComponent* Part : { BenchTop.Get(), BenchKit.Get(), Hammer.Get(), ToolMesh.Get() })
	{
		SetUpPart(Part, RootScene);
	}
	SetUpPart(ReelMesh, ToolMesh);
	SetUpPart(RodHooks, ToolMesh);
	ReelMesh->SetRelativeLocation(FTools::ReelPlace);
	for (int32 Level = 2; Level <= FTools::MaxToolLevel; ++Level) // at the basket's own origin
	{
		UStaticMeshComponent* Piece = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("BasketPiece_Lv%d"), Level));
		SetUpPart(Piece, ToolMesh);
		BasketPieces.Add(Piece);
	}

	Camera = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Camera"));
	Camera->SetupAttachment(RootScene);
	const FRotator Look(-CameraPitch, 0.f, 0.f);
	Camera->SetRelativeLocationAndRotation(-Look.Vector() * CameraDistance, Look);
	Camera->FOVAngle = CameraFov;
	Camera->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	Camera->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
	Camera->bCaptureEveryFrame = false;
	Camera->bCaptureOnMovement = false;
	Camera->ShowFlags.SetTemporalAA(false); // FXAA: one picture is enough
	Camera->ShowFlags.SetDynamicShadows(false);
	Camera->ShowFlags.SetAtmosphere(false);
	Camera->ShowFlags.SetFog(false);
	Camera->ShowFlags.SetVolumetricFog(false);
	Camera->ShowFlags.SetCloud(false);
	Camera->ShowFlags.SetSkyLighting(false);
	Camera->ShowFlags.SetMotionBlur(false);
	Camera->ShowFlags.SetBloom(false);
	Camera->ShowFlags.SetGlobalIllumination(false);
	Camera->ShowFlags.SetLumenGlobalIllumination(false);
	Camera->ShowFlags.SetLumenReflections(false);
	Camera->ShowFlags.SetReflectionEnvironment(false);
	Camera->ShowFlags.SetScreenSpaceReflections(false);
	Camera->ShowFlags.SetDistanceFieldAO(false);
	Camera->ShowFlags.SetDecals(false);
	Camera->PostProcessSettings.bOverride_AutoExposureMethod = true;
	Camera->PostProcessSettings.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
	Camera->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	Camera->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
	Camera->PostProcessSettings.bOverride_AutoExposureBias = true;
	Camera->PostProcessSettings.AutoExposureBias = 0.f;
	Camera->PostProcessSettings.bOverride_VignetteIntensity = true;
	Camera->PostProcessSettings.VignetteIntensity = 0.f;
	// Only the stage's own lights in its picture, and none of them in the player's
	FViewLightingChannels StageView;
	StageView.bViewChannel0 = false;
	StageView.bViewChannel1 = true;
	Camera->ViewLightingChannels = StageView;

	auto SetUpLight = [&](ULightComponent* Light, const FVector& From, const FLinearColor& Color, float Power)
	{
		Light->SetupAttachment(RootScene);
		Light->SetMobility(EComponentMobility::Movable);
		Light->SetRelativeLocationAndRotation(From, (MatMiddle - From).Rotation());
		Light->SetLightColor(Color);
		Light->SetIntensity(Power);
		Light->SetCastShadows(false);
		Light->SetLightingChannels(false, false, true);
		Light->ViewLightingChannels = StageView;
		Light->bAffectGlobalIllumination = false;
		Light->VolumetricScatteringIntensity = 0.f;
	};
	auto SetUpBulb = [&](UPointLightComponent* Light, float Radius, float Falloff)
	{
		Light->bUseInverseSquaredFalloff = false;
		Light->LightFalloffExponent = Falloff;
		Light->SetAttenuationRadius(Radius);
	};
	// A lamp over the bench on the left
	KeyLight = CreateDefaultSubobject<USpotLightComponent>(TEXT("KeyLight"));
	SetUpLight(KeyLight, LampPlace, FLinearColor(1.f, 0.84f, 0.64f), 6.6f);
	SetUpBulb(KeyLight, 620.f, 1.6f);
	KeyLight->SetInnerConeAngle(20.f);
	KeyLight->SetOuterConeAngle(58.f);
	KeyLight->SetSourceRadius(5.f);
	FillLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FillLight"));
	SetUpLight(FillLight, FVector(-170.f, 110.f, 95.f), FLinearColor(0.72f, 0.84f, 1.f), 2.4f);
	SetUpBulb(FillLight, 900.f, 1.f);
	RimLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("RimLight"));
	SetUpLight(RimLight, FVector(120.f, 110.f, 70.f), FLinearColor(1.f, 0.78f, 0.52f), 1.6f);
	SetUpBulb(RimLight, 500.f, 1.4f);
	SparkLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("SparkLight"));
	SetUpLight(SparkLight, FVector(10.f, 5.f, 34.f), FLinearColor(1.f, 0.72f, 0.34f), 0.f);
	SetUpBulb(SparkLight, 160.f, 2.f);

	ShadowSheet = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ShadowSheet"));
	SetUpPart(ShadowSheet, RootScene);
	static const ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	ShadowSheet->SetStaticMesh(Plane.Object);
	ShadowSheet->SetRelativeLocation(SheetPlace);
	ShadowSheet->SetRelativeScale3D(FVector(SheetSize.X / 100.0, SheetSize.Y / 100.0, 1.0));
	LampEye = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("LampEye"));
	LampEye->SetupAttachment(RootScene);
	const FVector Down = (MatMiddle - LampPlace).GetSafeNormal();
	LampEye->SetRelativeLocationAndRotation(MatMiddle - Down * LampAway, Down.Rotation());
	LampEye->ProjectionType = ECameraProjectionMode::Orthographic;
	LampEye->OrthoWidth = LampWidth;
	LampEye->bAutoCalculateOrthoPlanes = false;
	LampEye->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	LampEye->CaptureSource = ESceneCaptureSource::SCS_SceneDepth;
	LampEye->bCaptureEveryFrame = false;
	LampEye->bCaptureOnMovement = false;
	LampEye->CaptureSortPriority = 1; // before the camera's picture
	LampEye->ShowFlags.SetLighting(false);
	LampEye->ShowFlags.SetPostProcessing(false);
	LampEye->ShowFlags.SetAtmosphere(false);
	LampEye->ShowFlags.SetFog(false);
}

void AItemUpgradePreviewStage::SetUpPart(UStaticMeshComponent* Part, USceneComponent* Parent)
{
	Part->SetupAttachment(Parent);
	Part->SetMobility(EComponentMobility::Movable);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->SetGenerateOverlapEvents(false);
	Part->SetCanEverAffectNavigation(false);
	Part->SetReceivesDecals(false);
	Part->SetLightingChannels(false, false, true);
	Part->SetForcedLodModel(1); // the player's own eyes are far away from here
	Part->bVisibleInSceneCaptureOnly = true;
	Part->bVisibleInRayTracing = false;
	Part->bAffectDynamicIndirectLighting = false;
	Part->bAffectDistanceFieldLighting = false;
}

AItemUpgradePreviewStage* AItemUpgradePreviewStage::SpawnFor(UWorld* World)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer)
	{
		return nullptr;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	AItemUpgradePreviewStage* Stage = World->SpawnActor<AItemUpgradePreviewStage>(StaticClass(), UpgradeBench::StagePlace, FRotator::ZeroRotator, Params);
	if (Stage)
	{
		auto Load = [](const TCHAR* Part) { return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Art/Tools/UpgradeBench/SM_UpgradeBench_%s.SM_UpgradeBench_%s"), Part, Part)); };
		Stage->BenchTop->SetStaticMesh(Load(TEXT("Top")));
		Stage->BenchKit->SetStaticMesh(Load(TEXT("Kit")));
		Stage->Hammer->SetStaticMesh(Load(TEXT("Hammer")));
		Stage->MissingLook = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/Tools/UpgradeBench/M_UpgradeBench_Missing.M_UpgradeBench_Missing"));
		// Something for the metals to mirror: the plain studio of the trade goods, only in this picture
		if (UTextureCube* Studio = LoadObject<UTextureCube>(nullptr, TEXT("/Game/UI/Theme/IronBrass/TC_TradeStudio.TC_TradeStudio")))
		{
			Stage->Camera->PostProcessSettings.AmbientCubemap = Studio;
			Stage->Camera->PostProcessSettings.bOverride_AmbientCubemapIntensity = true;
			Stage->Camera->PostProcessSettings.AmbientCubemapIntensity = 0.55f;
		}
		Stage->Camera->ShowOnlyActors.Add(Stage);
		TArray<UStaticMeshComponent*> Throwing = { Stage->Hammer, Stage->ToolMesh, Stage->ReelMesh, Stage->RodHooks };
		Throwing.Append(Stage->BasketPieces);
		for (UStaticMeshComponent* Part : Throwing)
		{
			Stage->LampEye->ShowOnlyComponent(Part);
		}
		Stage->MakeShadowLook();
		Stage->PoseHammer();
		Stage->SetActorHiddenInGame(true);
	}
	return Stage;
}

void AItemUpgradePreviewStage::SetStageActive(bool bActive)
{
	if (bActive == bStageActive)
	{
		return;
	}
	bStageActive = bActive;
	SetActorTickEnabled(bActive);
	SetActorHiddenInGame(!bActive); // its lights too
	if (bActive)
	{
		MakeRenderTarget();
		SinceNew = 0.f;
		SinceStreaming = 1000.f;
	}
	else
	{
		// What was moving is at rest when it opens again
		SincePut = SinceStrike = 1000.f;
		SparkLight->SetIntensity(0.f);
		PoseHammer();
		if (ShownLevel > 0)
		{
			PoseTool();
		}
		Camera->TextureTarget = LampEye->TextureTarget = nullptr;
		RenderTarget = LampTarget = nullptr;
		if (ShadowLook)
		{
			ShadowLook->ClearParameterValues();
		}
	}
}

void AItemUpgradePreviewStage::SetPictureSize(const FIntPoint& Pixels)
{
	if (Pixels.X < 16 || Pixels.Y < 16)
	{
		return;
	}
	const double Shrink = FMath::Min(1.0, static_cast<double>(UpgradeBench::MostPictureHeight) / Pixels.Y);
	const FIntPoint Size(FMath::Min(4096, FMath::RoundToInt32(Pixels.X * Shrink)), FMath::RoundToInt32(Pixels.Y * Shrink));
	if (Size != PictureSize)
	{
		PictureSize = Size;
		if (bStageActive)
		{
			MakeRenderTarget();
		}
	}
}

void AItemUpgradePreviewStage::MakeRenderTarget()
{
	using namespace UpgradeBench;
	if (!RenderTarget)
	{
		RenderTarget = NewObject<UTextureRenderTarget2D>(this);
		RenderTarget->RenderTargetFormat = ETextureRenderTargetFormat::RTF_RGBA8_SRGB;
		RenderTarget->ClearColor = FLinearColor::Black;
		RenderTarget->bAutoGenerateMips = false;
	}
	RenderTarget->InitAutoFormat(PictureSize.X, PictureSize.Y);
	RenderTarget->UpdateResourceImmediate(true);
	Camera->TextureTarget = RenderTarget;
	if (!LampTarget)
	{
		LampTarget = NewObject<UTextureRenderTarget2D>(this);
		LampTarget->RenderTargetFormat = ETextureRenderTargetFormat::RTF_R32f;
		LampTarget->ClearColor = FLinearColor::White;
		LampTarget->bAutoGenerateMips = false;
		LampTarget->AddressX = LampTarget->AddressY = TA_Clamp;
		LampTarget->InitAutoFormat(LampPixels, LampPixels);
		LampTarget->UpdateResourceImmediate(true);
		LampEye->TextureTarget = LampTarget;
		MakeShadowLook();
	}

	// The page keeps its 16:9 middle on every screen: a wider one sees more of the bench at its sides, a higher one above and below
	const float Wider = FMath::Max(1.f, (static_cast<float>(PictureSize.X) / PictureSize.Y) / (16.f / 9.f));
	Camera->FOVAngle = FMath::RadiansToDegrees(2.f * FMath::Atan(FMath::Tan(FMath::DegreesToRadians(CameraFov * 0.5f)) * Wider));
	Touch();
}

void AItemUpgradePreviewStage::MakeShadowLook()
{
	using namespace UpgradeBench;
	if (!ShadowLook)
	{
		UMaterialInterface* Look = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/Tools/UpgradeBench/M_UpgradeBench_Shadow.M_UpgradeBench_Shadow"));
		ShadowLook = Look ? UMaterialInstanceDynamic::Create(Look, this) : nullptr;
		ShadowSheet->SetMaterial(0, ShadowLook);
		ShadowSheet->SetVisibility(ShadowLook != nullptr);
	}
	if (!ShadowLook || !LampTarget)
	{
		return;
	}
	// From a place on the sheet (its texture coordinates) to the place in the lamp's picture and to how far it is from there
	const FRotationMatrix Turn(LampEye->GetRelativeRotation());
	const FVector Corner = SheetPlace - FVector(SheetSize * 0.5, 0.0) - LampEye->GetRelativeLocation();
	auto Row = [&](const FVector& Axis, double Size, double Middle) { return FLinearColor(SheetSize.X * Axis.X / Size, SheetSize.Y * Axis.Y / Size, FVector::DotProduct(Corner, Axis) / Size + Middle, 0.f); };
	ShadowLook->SetVectorParameterValue(TEXT("ToU"), Row(Turn.GetScaledAxis(EAxis::Y), LampWidth, 0.5));
	ShadowLook->SetVectorParameterValue(TEXT("ToV"), Row(-Turn.GetScaledAxis(EAxis::Z), LampWidth, 0.5));
	ShadowLook->SetVectorParameterValue(TEXT("ToFar"), Row(Turn.GetScaledAxis(EAxis::X), 1.0, 0.0));
	ShadowLook->SetScalarParameterValue(TEXT("Width"), LampWidth);
	ShadowLook->SetTextureParameterValue(TEXT("LampRT"), LampTarget);
}

void AItemUpgradePreviewStage::KeepSharp(float Seconds)
{
	TInlineComponentArray<UStaticMeshComponent*> Parts(this);
	for (UStaticMeshComponent* Part : Parts)
	{
		if (Part->GetStaticMesh() && Part != ShadowSheet)
		{
			Part->PrestreamTextures(Seconds, false);
		}
	}
}

void AItemUpgradePreviewStage::ShowTool(int32 ToolIndex, int32 ToolLevel, bool bOwned)
{
	const bool bOther = ToolIndex != ShownTool || ShownLevel == 0;
	if (!bOther && ToolLevel == ShownLevel && bOwned == bShownOwned)
	{
		return;
	}
	ShownTool = ToolIndex;
	bShownOwned = bOwned;
	SinceStrike = 1000.f;
	PoseHammer();
	SparkLight->SetIntensity(0.f);
	if (bOther)
	{
		Yaw = Pitch = DragPause = 0.f;
		SincePut = 0.f;
	}
	PutOnMat(ToolLevel);
}

void AItemUpgradePreviewStage::PutOnMat(int32 ToolLevel)
{
	using namespace UpgradeBench;
	ShownLevel = ToolLevel;
	UStaticMesh* Mesh = FTools::GetToolMesh(ShownTool, ToolLevel);
	UStaticMesh* Reel = ShownTool == FTools::Rod ? FTools::GetReelMesh(ToolLevel) : nullptr;
	ToolMesh->SetStaticMesh(Mesh);
	ReelMesh->SetStaticMesh(Reel);
	ReelMesh->SetVisibility(Reel != nullptr);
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

	TArray<UStaticMeshComponent*> Pieces = { ToolMesh, ReelMesh, RodHooks };
	Pieces.Append(BasketPieces);
	for (UStaticMeshComponent* Piece : Pieces)
	{
		Piece->EmptyOverrideMaterials();
		for (int32 i = 0; !bShownOwned && MissingLook && i < Piece->GetNumMaterials(); ++i)
		{
			Piece->SetMaterial(i, MissingLook);
		}
	}

	const UStaticMesh* Largest = FTools::GetToolMesh(ShownTool, FTools::MaxToolLevel);
	if (Mesh && Largest)
	{
		// One scale for all levels: the tool is seen to grow
		const FLies Lies = GetLies(ShownTool);
		Scale = Lies.Long / FMath::Max(1.f, static_cast<float>(Largest->GetBounds().BoxExtent.GetMax()) * 2.f);
		ToolBox = Mesh->GetBoundingBox();
		Middle = ToolBox.GetCenter();
		double Side, Away;
		FMath::SinCos(&Side, &Away, FMath::DegreesToRadians(static_cast<double>(Lies.Turn)));
		// Lying: the handle (z) points away and to the right, the tool's flat side (y) up
		const FVector Handle(Away, Side, 0.0);
		// The head is thicker than the handle: it lies on the head and on the handle's end, a little sloped
		const double Slope = FMath::Atan2(FMath::Max(0.0, ToolBox.GetExtent().Y - HandleHalf), 0.8 * FMath::Max(1.0, ToolBox.GetSize().Z));
		double Up, Along;
		FMath::SinCos(&Up, &Along, Slope);
		Lying = Lies.bStands ? FRotator(0.f, Lies.Turn, 0.f).Quaternion()
			: FQuat(FMatrix(FVector(-Side, Away, 0.0), FVector::UpVector * Along - Handle * Up, Handle * Along + FVector::UpVector * Up, FVector::ZeroVector));
	}
	PoseTool();
	SinceNew = 0.f;
	SinceStreaming = 1000.f;
}

void AItemUpgradePreviewStage::PoseTool()
{
	using namespace UpgradeBench;
	// The mouse turns it about its own middle: to the side round the upright axis, up and down towards the camera
	const FQuat Flat = FRotator(0.f, Yaw, 0.f).Quaternion() * Lying;
	const FQuat Turned = FRotator(Pitch, 0.f, 0.f).Quaternion() * Flat;

	// Never deeper than the mat: standing or held by the mouse the corners of its box count, lying its head and the end of its handle
	const FLies Lies = GetLies(ShownTool);
	auto HeightOf = [&](const FQuat& Turn, double Tilt)
	{
		auto Below = [&](const FVector& Point) { return Turn.RotateVector(Point - Middle).Z; };
		double Lowest = 0.0;
		for (int32 i = 0; i < 8; ++i)
		{
			Lowest = FMath::Min(Lowest, Below(FVector(i & 1 ? ToolBox.Max.X : ToolBox.Min.X, i & 2 ? ToolBox.Max.Y : ToolBox.Min.Y, i & 4 ? ToolBox.Max.Z : ToolBox.Min.Z)));
		}
		if (!Lies.bStands)
		{
			const double OnMat = FMath::Min(Below(FVector(Middle.X, ToolBox.Min.Y, FMath::Lerp(ToolBox.Min.Z, ToolBox.Max.Z, 0.8))), Below(FVector(Middle.X, Middle.Y - HandleHalf, ToolBox.Min.Z)));
			Lowest = FMath::Lerp(OnMat, Lowest, FMath::Min(1.0, FMath::Abs(Tilt) / 15.0));
		}
		return -Lowest * Scale;
	};
	const double Height = HeightOf(Turned, Pitch);
	// What the mouse lifts comes towards the camera: it stays in the middle of the picture
	const double Lifted = Height - HeightOf(Flat, 0.0);
	const double Nearer = Lies.Nearer + Lifted / FMath::Tan(FMath::DegreesToRadians(static_cast<double>(CameraPitch)));
	const FVector Pivot = MatMiddle + FVector(-Nearer, 0.0, Height + GetHeight(SincePut));
	ToolMesh->SetRelativeTransform(FTransform(Turned, Pivot - Turned.RotateVector(Middle * Scale), FVector(Scale)));
	Touch();
}

void AItemUpgradePreviewStage::PoseHammer()
{
	using namespace UpgradeBench;
	// At rest it lies on the bench in front of the mat, its handle to the right
	const FTransform Rest(FRotator(0.f, -84.f, 0.f), FVector(-43.8, -6.0, 1.9));
	if (SinceStrike >= StrikeSeconds)
	{
		Hammer->SetRelativeTransform(Rest);
		return;
	}
	// In the hand: the handle comes from the player's right, the head goes down on the tool's upper half
	constexpr double Reach = 29.0;
	const FVector ToHead = FVector(0.72, -0.69, 0.0).GetSafeNormal();
	const FLies Lies = GetLies(ShownTool);
	const bool bRod = ShownTool == FTools::Rod; // above its reel; the others at the head
	const FVector Target = ToolMesh->GetRelativeTransform().TransformPosition(FVector(bRod ? 0.0 : Middle.X * 0.6, bRod ? HandleHalf : ToolBox.Max.Y, FMath::Lerp(ToolBox.Min.Z, ToolBox.Max.Z, bRod ? 0.44 : 0.72)));
	const double Rim = 0.66 * ToolBox.GetExtent().X * Scale; // what stands is hollow: on its rim, on the side of the hand
	const FVector Hit = (Lies.bStands ? MatMiddle + FVector(-Lies.Nearer - Rim, Rim, ToolBox.GetSize().Z * Scale) : FVector(Target.X, Target.Y, FMath::Max(Target.Z, 3.0))) + FVector(0.0, 0.0, 5.4);
	const FVector Hand = Hit - ToHead * Reach;
	auto InHand = [&](double Angle, double Up)
	{
		const FVector Along = FQuat(FVector::CrossProduct(ToHead, FVector::UpVector), FMath::DegreesToRadians(Angle)).RotateVector(ToHead);
		const FVector Top = FQuat(FVector::CrossProduct(ToHead, FVector::UpVector), FMath::DegreesToRadians(Angle)).RotateVector(FVector::UpVector);
		return FTransform(FRotationMatrix::MakeFromXY(Along, Top).ToQuat(), Hand + FVector(0.0, 0.0, Up) + Along * Reach);
	};
	FTransform Now;
	if (SinceStrike < RaiseSeconds)
	{
		Now.Blend(Rest, InHand(62.0, 7.0), FMath::SmoothStep(0.f, 1.f, SinceStrike / RaiseSeconds));
	}
	else if (SinceStrike < HitAfter)
	{
		const double A = FMath::Square((SinceStrike - RaiseSeconds) / (HitAfter - RaiseSeconds));
		Now = InHand(62.0 * (1.0 - A), 7.0 * (1.0 - A));
	}
	else
	{
		const double A = (SinceStrike - HitAfter) / (StrikeSeconds - HitAfter); // it springs back and is laid down
		Now.Blend(InHand(26.0 * FMath::Sin(FMath::Min(1.0, A * 2.2) * UE_HALF_PI), 4.0 * FMath::Min(1.0, A * 2.2)), Rest, FMath::SmoothStep(0.25, 1.0, A));
	}
	Hammer->SetRelativeTransform(Now);
	Touch();
}

void AItemUpgradePreviewStage::StrikeTo(int32 ToolLevel)
{
	if (SinceStrike < HitAfter) // bought again before the last strike has landed
	{
		PutOnMat(StrikeLevel);
	}
	StrikeLevel = ToolLevel;
	SinceStrike = 0.f;
}

void AItemUpgradePreviewStage::AddDragRotation(float AddYaw, float AddPitch)
{
	Yaw = FRotator::NormalizeAxis(Yaw + AddYaw);
	Pitch = FMath::Clamp(Pitch + AddPitch, -UpgradeBench::MostPitch, UpgradeBench::MostPitch);
	DragPause = UpgradeBench::DragRest;
	PoseTool();
}

void AItemUpgradePreviewStage::Tick(float DeltaSeconds)
{
	using namespace UpgradeBench;
	Super::Tick(DeltaSeconds);

	bool bMoved = false;
	if (SincePut < DropSeconds + BounceSeconds)
	{
		SincePut += DeltaSeconds;
		bMoved = true;
	}
	if (DragPause > 0.f)
	{
		DragPause -= DeltaSeconds;
	}
	else if (Pitch != 0.f) // laid down again, turned as he left it
	{
		Pitch = FMath::Abs(Pitch) < 0.2f ? 0.f : FMath::FInterpTo(Pitch, 0.f, DeltaSeconds, 5.f);
		bMoved = true;
	}
	if (SinceStrike < StrikeSeconds)
	{
		const bool bBefore = SinceStrike < HitAfter;
		SinceStrike += DeltaSeconds;
		if (bBefore && SinceStrike >= HitAfter)
		{
			PutOnMat(StrikeLevel);
			SincePut = DropSeconds; // one small hop
		}
		PoseHammer();
		SparkLight->SetIntensity(SinceStrike < HitAfter ? 0.f : 9.f * FMath::Square(FMath::Max(0.f, 1.f - (SinceStrike - HitAfter) / 0.28f)));
	}
	if (bMoved)
	{
		PoseTool();
	}

	SinceStreaming += DeltaSeconds;
	if (SinceStreaming > 2.f)
	{
		SinceStreaming = 0.f;
		KeepSharp(5.f);
	}
	if (SinceNew < StreamSeconds) // a few more pictures while its textures come in
	{
		bPictureDue |= FMath::FloorToInt(SinceNew * 6.f) != FMath::FloorToInt((SinceNew + DeltaSeconds) * 6.f);
		SinceNew += DeltaSeconds;
	}

	if (bPictureDue)
	{
		bPictureDue = false;
		LampEye->CaptureSceneDeferred(); // with the player's own picture of this frame
		Camera->CaptureSceneDeferred();
	}
}

void AItemUpgradePreviewStage::TakePicture()
{
	SincePut = SinceStrike = 1000.f;
	PoseTool();
	PoseHammer();
	KeepSharp(30.f);
	IStreamingManager::Get().StreamAllResources(3.f);
	LampEye->CaptureScene();
	Camera->CaptureScene();
	bPictureDue = false;
}

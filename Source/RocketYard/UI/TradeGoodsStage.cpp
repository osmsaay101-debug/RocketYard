#include "UI/TradeGoodsStage.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "ContentStreaming.h"
#include "Core/RYTrade.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"

namespace TradeGoodsStage
{
	/** Far below the island, the mines and the other two stages (-2500, -5000); the lights do not reach them */
	const FVector StagePlace(0.0, 0.0, -12000.0);

	constexpr int32 PictureSize = 1024;
	/** The picture's width on the rack: a small place is 100 cm wide, the big one 200 */
	constexpr float RackWidth = 400.f;
	constexpr float CameraDistance = 300.f;
	/** The empty background is this deep; M_UI_TradeGoods takes everything nearer for a thing */
	constexpr float FarPlane = 600.f;

	/** Seen a little from above, so a turning thing keeps showing its top */
	constexpr float ViewTilt = 12.f;
	constexpr float MostPitch = 65.f;

	constexpr float PictureEvery = 1.f / 30.f;
	constexpr float SettleSeconds = 3.f;
	constexpr float SettleEvery = 0.25f;
	constexpr float ChosenSpeed = 18.f; // degrees per second
	constexpr float HoverSpeed = 60.f;
	constexpr float DragRest = 2.f;

	const TCHAR* StudioPath = TEXT("/Game/UI/Theme/IronBrass/TC_TradeStudio.TC_TradeStudio");
}

ATradeGoodsStage::ATradeGoodsStage()
{
	using namespace TradeGoodsStage;
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = false;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	// Looks along +X at the rack; no perspective, so every place is seen straight from the front
	Camera = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Camera"));
	Camera->SetupAttachment(RootScene);
	Camera->SetRelativeLocation(FVector(-CameraDistance, 0.f, 0.f));
	Camera->ProjectionType = ECameraProjectionMode::Orthographic;
	Camera->OrthoWidth = RackWidth;
	Camera->bAutoCalculateOrthoPlanes = false;
	Camera->bUpdateOrthoPlanes = false;
	Camera->bUseCustomProjectionMatrix = true; // the engine's own far plane is kilometres away: too coarse a depth
	Camera->CustomProjectionMatrix = FReversedZOrthoMatrix(RackWidth * 0.5f, RackWidth * 0.5f, 1.f / FarPlane, 0.f);
	Camera->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	Camera->CaptureSource = ESceneCaptureSource::SCS_SceneColorSceneDepth;
	Camera->bCaptureEveryFrame = false;
	Camera->bCaptureOnMovement = false;
	Camera->bAlwaysPersistRenderingState = false;
	Camera->ShowFlags.SetAtmosphere(false);
	Camera->ShowFlags.SetFog(false);
	Camera->ShowFlags.SetVolumetricFog(false);
	Camera->ShowFlags.SetCloud(false);
	Camera->ShowFlags.SetSkyLighting(false);
	Camera->ShowFlags.SetMotionBlur(false);
	Camera->ShowFlags.SetBloom(false);
	Camera->ShowFlags.SetEyeAdaptation(false);
	Camera->ShowFlags.SetGlobalIllumination(false);
	Camera->ShowFlags.SetLumenGlobalIllumination(false);
	Camera->ShowFlags.SetLumenReflections(false);
	Camera->ShowFlags.SetReflectionEnvironment(false);
	Camera->ShowFlags.SetScreenSpaceReflections(false);
	Camera->ShowFlags.SetAmbientOcclusion(false);
	Camera->ShowFlags.SetDistanceFieldAO(false);
	Camera->ShowFlags.SetDynamicShadows(false);
	Camera->ShowFlags.SetContactShadows(false);
	Camera->ShowFlags.SetDecals(false);
	// Only the stage's own lights in its picture, and none of them in the player's
	FViewLightingChannels StageView;
	StageView.bViewChannel0 = false;
	StageView.bViewChannel1 = true;
	Camera->ViewLightingChannels = StageView;

	// From far away and without falloff: all places are lit alike
	auto MakeLight = [&](const TCHAR* Name, const FVector& From, const FLinearColor& Color, float Power)
	{
		UPointLightComponent* Light = CreateDefaultSubobject<UPointLightComponent>(Name);
		Light->SetupAttachment(RootScene);
		Light->SetMobility(EComponentMobility::Movable);
		Light->SetRelativeLocation(From);
		Light->bUseInverseSquaredFalloff = false;
		Light->LightFalloffExponent = 0.1f;
		Light->SetAttenuationRadius(4000.f);
		Light->SetLightColor(Color);
		Light->SetIntensity(Power);
		Light->SetCastShadows(false);
		Light->SetLightingChannels(false, false, true);
		Light->ViewLightingChannels = StageView;
		Light->bAffectGlobalIllumination = false;
		Light->VolumetricScatteringIntensity = 0.f;
		return Light;
	};
	KeyLight = MakeLight(TEXT("KeyLight"), FVector(-1500.f, -1000.f, 1200.f), FLinearColor(1.f, 0.95f, 0.86f), 4.f);
	RimLight = MakeLight(TEXT("RimLight"), FVector(1300.f, 1200.f, 900.f), FLinearColor(1.f, 0.8f, 0.55f), 5.f);
	FillLight = MakeLight(TEXT("FillLight"), FVector(-1300.f, 1500.f, -300.f), FLinearColor(0.7f, 0.84f, 1.f), 1.6f);

	Rack.SetNum(Places + 1);
}

ATradeGoodsStage* ATradeGoodsStage::SpawnFor(UWorld* World)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer)
	{
		return nullptr;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	ATradeGoodsStage* Stage = World->SpawnActor<ATradeGoodsStage>(StaticClass(), TradeGoodsStage::StagePlace, FRotator::ZeroRotator, Params);
	if (Stage)
	{
		Stage->MakePicture();
	}
	return Stage;
}

void ATradeGoodsStage::MakePicture()
{
	using namespace TradeGoodsStage;
	if (Picture)
	{
		return;
	}
	Picture = NewObject<UTextureRenderTarget2D>(this);
	Picture->RenderTargetFormat = ETextureRenderTargetFormat::RTF_RGBA16f; // the light's own colours, and the depth in the alpha
	Picture->ClearColor = FLinearColor(0.f, 0.f, 0.f, FarPlane);
	Picture->bAutoGenerateMips = false;
	Picture->InitAutoFormat(PictureSize, PictureSize);
	Picture->UpdateResourceImmediate(true);
	Camera->TextureTarget = Picture;

	// Something for the metals to mirror: a plain studio, only in this picture
	if (UTextureCube* Studio = LoadObject<UTextureCube>(nullptr, StudioPath))
	{
		Camera->PostProcessSettings.AmbientCubemap = Studio;
		Camera->PostProcessSettings.bOverride_AmbientCubemapIntensity = true;
		Camera->PostProcessSettings.AmbientCubemapIntensity = 1.f;
	}
}

void ATradeGoodsStage::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	for (TPair<FName, TSharedPtr<FStreamableHandle>>& Load : Loads)
	{
		if (Load.Value.IsValid())
		{
			Load.Value->CancelHandle();
		}
	}
	Loads.Empty();
	Camera->TextureTarget = nullptr;
	Picture = nullptr;
	Super::EndPlay(EndPlayReason);
}

FLinearColor ATradeGoodsStage::GetPart(int32 Place)
{
	if (Place < 0 || Place >= Places)
	{
		return FLinearColor(0.f, 0.5f, 0.5f, 0.5f);
	}
	return Place < 8 ? FLinearColor(0.25f * (Place % 4), 0.25f * (Place / 4), 0.25f, 0.25f)
		: FLinearColor(0.5f + 0.25f * (Place % 2), 0.5f + 0.25f * ((Place - 8) / 2), 0.25f, 0.25f);
}

void ATradeGoodsStage::ShowGoods(const TArray<FName>& ItemIds)
{
	for (int32 i = 0; i < Places; ++i)
	{
		PutOn(i, ItemIds.IsValidIndex(i) ? ItemIds[i] : NAME_None);
	}
}

void ATradeGoodsStage::ShowChosen(FName ItemId)
{
	PutOn(Places, ItemId);
}

void ATradeGoodsStage::SetTurning(int32 Place)
{
	Turning = Place >= 0 && Place < Places ? Place : INDEX_NONE;
}

void ATradeGoodsStage::DragChosen(float Yaw, float Pitch)
{
	FTradeGoodsPlace& Chosen = Rack[Places];
	Chosen.Yaw = FRotator::NormalizeAxis(Chosen.Yaw + Yaw);
	Chosen.Pitch = FMath::Clamp(Chosen.Pitch + Pitch, -TradeGoodsStage::MostPitch, TradeGoodsStage::MostPitch);
	DragPause = TradeGoodsStage::DragRest;
	Pose(Places);
	bDirty = true;
}

void ATradeGoodsStage::PutOn(int32 Index, FName ItemId)
{
	FTradeGoodsPlace& Place = Rack[Index];
	if (Place.ItemId == ItemId)
	{
		return;
	}
	Place.ItemId = ItemId;
	Place.Yaw = Place.Pitch = 0.f;
	Place.bLoading = false;
	for (UStaticMeshComponent* Piece : Place.Pieces)
	{
		Piece->SetStaticMesh(nullptr);
	}
	if (Index == Places)
	{
		DragPause = 0.f;
	}

	if (const FRYTradeGoodsRow* Row = FRYTrade::FindGoods(ItemId))
	{
		if (!Loads.Contains(ItemId))
		{
			TArray<FSoftObjectPath> Paths;
			for (const TSoftObjectPtr<UStaticMesh>& Model : Row->Models)
			{
				if (!Model.IsNull())
				{
					Paths.Add(Model.ToSoftObjectPath());
				}
			}
			// Also when they are in memory: they stay there while the window is open
			Loads.Add(ItemId, Paths.IsEmpty() ? nullptr : UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths),
				FStreamableDelegate::CreateUObject(this, &ATradeGoodsStage::OnLoaded, ItemId), FStreamableManager::AsyncLoadHighPriority));
		}
		Fill(Index);
	}
	RefreshCameraList();
	bDirty = true;
}

void ATradeGoodsStage::OnLoaded(FName ItemId)
{
	for (int32 i = 0; i < Rack.Num(); ++i)
	{
		if (Rack[i].bLoading && Rack[i].ItemId == ItemId)
		{
			Fill(i);
		}
	}
	RefreshCameraList();
	bDirty = true;
}

void ATradeGoodsStage::Fill(int32 Index)
{
	using namespace TradeGoodsStage;
	FTradeGoodsPlace& Place = Rack[Index];
	const FRYTradeGoodsRow* Row = FRYTrade::FindGoods(Place.ItemId);
	if (!Row)
	{
		return;
	}
	TArray<UStaticMesh*, TInlineAllocator<4>> Models;
	bool bAll = true;
	for (const TSoftObjectPtr<UStaticMesh>& Model : Row->Models)
	{
		if (UStaticMesh* Mesh = Model.Get())
		{
			Models.Add(Mesh);
		}
		else
		{
			bAll = false;
		}
	}
	const TSharedPtr<FStreamableHandle> Load = Loads.FindRef(Place.ItemId);
	Place.bLoading = !bAll && Load.IsValid() && !Load->HasLoadCompleted();
	if (Place.bLoading || Models.IsEmpty())
	{
		return;
	}

	FBox Box(ForceInit);
	for (const UStaticMesh* Mesh : Models)
	{
		Box += Mesh->GetBoundingBox();
	}
	Place.Middle = Box.GetCenter();
	Place.Turn = Row->ModelTurn.Quaternion();

	// How far it reaches while it turns: the corners of its box, but never more than the ball round it
	double Ball = 0.0;
	for (const UStaticMesh* Mesh : Models)
	{
		const FBoxSphereBounds Bounds = Mesh->GetBounds();
		Ball = FMath::Max(Ball, FVector::Dist(Bounds.Origin, Place.Middle) + Bounds.SphereRadius);
	}
	double Reach = Box.GetExtent().Size(); // the chosen one is turned every way
	if (Index < Places)
	{
		double TiltSin, TiltCos;
		FMath::SinCos(&TiltSin, &TiltCos, FMath::DegreesToRadians(static_cast<double>(ViewTilt)));
		Reach = 0.0;
		for (int32 i = 0; i < 8; ++i)
		{
			const FVector Corner = Place.Turn.RotateVector(Box.GetExtent() * FVector(i & 1 ? 1.0 : -1.0, i & 2 ? 1.0 : -1.0, i & 4 ? 1.0 : -1.0));
			const double Side = Corner.Size2D();
			Reach = FMath::Max3(Reach, Side, FMath::Abs(Corner.Z) * TiltCos + Side * TiltSin);
		}
	}
	Reach = FMath::Max(0.1, FMath::Min(Reach, Ball));
	Place.Scale = Row->ModelFill * GetPart(Index).B * RackWidth * 0.5f / Reach;

	while (Place.Pieces.Num() < Models.Num())
	{
		UStaticMeshComponent* Piece = NewObject<UStaticMeshComponent>(this);
		Piece->SetupAttachment(RootScene);
		Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Piece->SetGenerateOverlapEvents(false);
		Piece->SetCanEverAffectNavigation(false);
		Piece->SetCastShadow(false);
		Piece->SetReceivesDecals(false);
		Piece->SetLightingChannels(false, false, true);
		Piece->bVisibleInSceneCaptureOnly = true;
		Piece->bVisibleInRayTracing = false;
		Piece->bAffectDynamicIndirectLighting = false;
		Piece->bAffectDistanceFieldLighting = false;
		Piece->RegisterComponent();
		Place.Pieces.Add(Piece);
	}
	for (int32 i = 0; i < Place.Pieces.Num(); ++i)
	{
		Place.Pieces[i]->SetStaticMesh(Models.IsValidIndex(i) ? Models[i] : nullptr);
	}
	Pose(Index);
	Settling = SettleSeconds;
	SinceStreaming = 1000.f;
}

void ATradeGoodsStage::Pose(int32 Index)
{
	using namespace TradeGoodsStage;
	const FTradeGoodsPlace& Place = Rack[Index];
	const FLinearColor Part = GetPart(Index);
	const FVector Pivot(0.0, (Part.R + Part.B * 0.5f - 0.5f) * RackWidth, (0.5f - Part.G - Part.A * 0.5f) * RackWidth);

	// A turntable, tilted towards the camera: whatever the yaw, up and down stay up and down
	const FQuat Turned = FRotator(ViewTilt + Place.Pitch, 0.f, 0.f).Quaternion() * FRotator(0.f, Place.Yaw, 0.f).Quaternion() * Place.Turn;
	const FTransform At(Turned, Pivot - Turned.RotateVector(Place.Middle * Place.Scale), FVector(Place.Scale));
	for (UStaticMeshComponent* Piece : Place.Pieces)
	{
		Piece->SetRelativeTransform(At);
	}
}

void ATradeGoodsStage::RefreshCameraList()
{
	Camera->ShowOnlyComponents.Reset();
	for (const FTradeGoodsPlace& Place : Rack)
	{
		for (UStaticMeshComponent* Piece : Place.Pieces)
		{
			if (Piece->GetStaticMesh())
			{
				Camera->ShowOnlyComponents.Add(Piece);
			}
		}
	}
}

void ATradeGoodsStage::Tick(float DeltaSeconds)
{
	using namespace TradeGoodsStage;
	Super::Tick(DeltaSeconds);

	for (int32 i = 0; i < Rack.Num(); ++i)
	{
		FTradeGoodsPlace& Place = Rack[i];
		const bool bThere = !Place.Pieces.IsEmpty() && Place.Pieces[0]->GetStaticMesh();
		if (!bThere)
		{
			continue;
		}
		const float Before = Place.Yaw;
		if (i == Places)
		{
			if (DragPause > 0.f)
			{
				DragPause -= DeltaSeconds;
			}
			else
			{
				Place.Yaw = FRotator::NormalizeAxis(Place.Yaw + ChosenSpeed * DeltaSeconds);
			}
		}
		else if (i == Turning)
		{
			Place.Yaw = FRotator::NormalizeAxis(Place.Yaw + HoverSpeed * DeltaSeconds);
		}
		else if (Place.Yaw != 0.f)
		{
			Place.Yaw = FMath::Abs(Place.Yaw) < 0.3f ? 0.f : FMath::FInterpTo(Place.Yaw, 0.f, DeltaSeconds, 6.f);
		}
		if (Place.Yaw != Before)
		{
			Pose(i);
			bDirty = true;
		}
	}

	// The players are far away from here: without this view the textures would stay blurred
	SinceStreaming += DeltaSeconds;
	if (SinceStreaming > 1.f && !Camera->ShowOnlyComponents.IsEmpty())
	{
		SinceStreaming = 0.f;
		IStreamingManager::Get().AddViewInformation(Camera->GetComponentLocation(), PictureSize, 2.f * PictureSize * CameraDistance / RackWidth,
			1.5f, false, 2.f, nullptr, GetWorld());
	}

	SincePicture += DeltaSeconds;
	Settling -= DeltaSeconds;
	if (SincePicture >= PictureEvery && (bDirty || (Settling > 0.f && SincePicture >= SettleEvery)))
	{
		SincePicture = FMath::Min(SincePicture - PictureEvery, PictureEvery);
		bDirty = false;
		Camera->CaptureSceneDeferred(); // with the player's own picture of this frame
	}
}

void ATradeGoodsStage::TakePicture()
{
	MakePicture();
	for (const TPair<FName, TSharedPtr<FStreamableHandle>>& Load : Loads)
	{
		if (Load.Value.IsValid())
		{
			Load.Value->WaitUntilComplete();
		}
	}
	for (int32 i = 0; i < Rack.Num(); ++i)
	{
		if (Rack[i].bLoading)
		{
			Fill(i);
		}
	}
	RefreshCameraList();
	bDirty = false;
	Camera->CaptureScene();
}

UTextureRenderTarget2D* ATradeGoodsStage::ShowForPicture(const TArray<FName>& ItemIds, FName Chosen, float Yaw, float Pitch)
{
	ShowGoods(ItemIds);
	ShowChosen(Chosen);
	for (FTradeGoodsPlace& Place : Rack)
	{
		Place.Yaw = Yaw;
	}
	Rack[Places].Pitch = Pitch;
	TakePicture();
	for (int32 i = 0; i < Rack.Num(); ++i)
	{
		Pose(i);
	}
	Camera->CaptureScene();
	return Picture;
}

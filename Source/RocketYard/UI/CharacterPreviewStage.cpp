#include "UI/CharacterPreviewStage.h"
#include "Animation/AnimSequence.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Materials/MaterialInterface.h"
#include "Player/COMP_Avatar.h"
#include "UObject/ConstructorHelpers.h"

namespace StageLocal
{
	/** Distance and height looked at (cm), for each view */
	const FVector2D Views[] = { FVector2D(395.0, 90.0), FVector2D(235.0, 116.0), FVector2D(152.0, 149.0), FVector2D(215.0, 46.0) };
	constexpr float Fov = 28.f; // from far away with a long lens: a face keeps its shape
}

ACharacterPreviewStage::ACharacterPreviewStage()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = false;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	CharPivot = CreateDefaultSubobject<USceneComponent>(TEXT("CharPivot"));
	CharPivot->SetupAttachment(RootScene);

	CharacterMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("CharacterMesh"));
	CharacterMesh->SetupAttachment(CharPivot);
	CharacterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CharacterMesh->SetRelativeRotation(FRotator(0.f, 90.f, 0.f)); // the bodies look along +Y, the camera stands at -X
	CharacterMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones; // only the capture sees him

	CharacterMesh->bForceMipStreaming = true; // a capture alone does not call for sharp textures
	Avatar = CreateDefaultSubobject<UCOMP_Avatar>(TEXT("Avatar"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Paper(TEXT("/Game/UI/Avatar/M_AvatarBackdrop.M_AvatarBackdrop"));
	auto Sheet = [this](const TCHAR* Name, const FVector& At, const FRotator& Turn)
	{
		UStaticMeshComponent* S = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		S->SetupAttachment(RootScene);
		S->SetStaticMesh(Plane.Object);
		S->SetMaterial(0, Paper.Object);
		S->SetRelativeLocationAndRotation(At, Turn);
		S->SetRelativeScale3D(FVector(16.0));
		S->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		S->SetCastShadow(false);
		Backdrop.Add(S);
	};
	Sheet(TEXT("Floor"), FVector(0.0, 0.0, -0.5), FRotator::ZeroRotator);
	Sheet(TEXT("Wall"), FVector(330.0, 0.0, 0.0), FRotator(90.f, 0.f, 0.f));

	SceneCapture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("SceneCapture"));
	SceneCapture->SetupAttachment(RootScene);
	SceneCapture->FOVAngle = StageLocal::Fov;
	SceneCapture->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	SceneCapture->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
	SceneCapture->bCaptureEveryFrame = false;
	SceneCapture->bCaptureOnMovement = false;
	SceneCapture->bAlwaysPersistRenderingState = true;
	SceneCapture->ShowFlags.SetAtmosphere(false);
	SceneCapture->ShowFlags.SetFog(false);
	SceneCapture->ShowFlags.SetMotionBlur(false);
	FPostProcessSettings& Post = SceneCapture->PostProcessSettings; // the same light for the pale and the dark, whatever they wear
	Post.bOverride_AutoExposureMinBrightness = Post.bOverride_AutoExposureMaxBrightness = Post.bOverride_AutoExposureBias = true;
	Post.AutoExposureMinBrightness = Post.AutoExposureMaxBrightness = 1.f;
	Post.AutoExposureBias = 0.f;

	auto Lamp = [this](UPointLightComponent* L, const FVector& At, float Intensity, const FLinearColor& Color, bool bShadow)
	{
		L->SetupAttachment(RootScene);
		L->SetRelativeLocation(At);
		L->bUseInverseSquaredFalloff = false;
		L->AttenuationRadius = 1500.f;
		L->SetIntensity(Intensity);
		L->SetLightColor(Color);
		L->SetCastShadows(bShadow);
		return L;
	};
	USpotLightComponent* Spot = CreateDefaultSubobject<USpotLightComponent>(TEXT("KeyLight")); // the only one that throws a shadow
	Spot->InnerConeAngle = 24.f;
	Spot->OuterConeAngle = 46.f;
	KeyLight = Lamp(Spot, FVector(-260.f, -190.f, 270.f), 12.f, FLinearColor(1.0f, 0.96f, 0.90f), true);
	KeyLight->SetRelativeRotation((FVector(0.f, 0.f, 85.f) - FVector(-260.f, -190.f, 270.f)).Rotation());
	FillLight = Lamp(CreateDefaultSubobject<UPointLightComponent>(TEXT("FillLight")), FVector(-240.f, 230.f, 130.f), 4.f, FLinearColor(0.82f, 0.90f, 1.0f), false);
	RimLight = Lamp(CreateDefaultSubobject<UPointLightComponent>(TEXT("RimLight")), FVector(230.f, 90.f, 230.f), 8.f, FLinearColor(1.0f, 0.85f, 0.65f), false);
}

void ACharacterPreviewStage::SetStageActive(bool bActive)
{
	SetActorTickEnabled(bActive);
	SceneCapture->bCaptureEveryFrame = bActive;
	if (!bActive)
	{
		return;
	}
	if (!RenderTarget)
	{
		RenderTarget = NewObject<UTextureRenderTarget2D>(this, TEXT("RT_CharacterPreview"));
		RenderTarget->ClearColor = FLinearColor(0.021f, 0.028f, 0.038f, 1.f);
		RenderTarget->RenderTargetFormat = ETextureRenderTargetFormat::RTF_RGBA8_SRGB;
		RenderTarget->InitAutoFormat(Width, Height);
		SceneCapture->TextureTarget = RenderTarget;
	}
	SceneCapture->ShowOnlyActors = { this };
	Avatar->SetLeader(CharacterMesh);
	Avatar->Viewer = SceneCapture; // he looks at who dresses him
	Yaw = YawNow = 18.f;
	Eye = FVector2D::ZeroVector;
	PlaceCamera(0.f);
}

void ACharacterPreviewStage::Show(const FRYAvatar& Look)
{
	Avatar->SetLeader(CharacterMesh);
	const bool bFirst = !Avatar->GetLook().bSet;
	Avatar->Wear(Look);
	if (bFirst)
	{
		PlayClip(FMath::Max(0, Clip)); // the body has only just come
	}
}

void ACharacterPreviewStage::PlayClip(int32 Index)
{
	static const TCHAR* const Names[NumClips] = { TEXT("Idle"), TEXT("Walk"), TEXT("Run"), TEXT("Carry") };
	Clip = Index % NumClips;
	const FString Name = FString::Printf(TEXT("Anim_Prisoner_V3_%s"), Names[Clip]);
	if (UAnimSequence* Seq = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("/Game/Art/Characters/Rigged/%s.%s"), *Name, *Name)))
	{
		CharacterMesh->PlayAnimation(Seq, true);
	}
}

void ACharacterPreviewStage::PlaceCamera(float DeltaSeconds)
{
	FVector2D Want = StageLocal::Views[static_cast<int32>(View)];
	Want.X *= Zoom;
	Want.Y *= CharacterMesh->GetRelativeScale3D().Z;
	const bool bJump = Eye.IsZero() || DeltaSeconds <= 0.f;
	Eye = bJump ? Want : FMath::Vector2DInterpTo(Eye, Want, DeltaSeconds, 7.f);
	YawNow = bJump ? Yaw : FMath::FInterpTo(YawNow, Yaw, DeltaSeconds, 14.f);
	SceneCapture->SetRelativeLocation(FVector(-Eye.X, 0.0, Eye.Y + Eye.X * 0.05));
	SceneCapture->SetRelativeRotation(FRotator(-2.86f, 0.f, 0.f)); // from a little above
	CharPivot->SetRelativeRotation(FRotator(0.f, YawNow, 0.f));
}

void ACharacterPreviewStage::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	PlaceCamera(DeltaSeconds);
	SharpFor -= DeltaSeconds;
	if (SharpFor <= 0.f)
	{
		SharpFor = 15.f;
		Avatar->Sharpen(30.f); // as long as somebody looks
	}
}

void ACharacterPreviewStage::TakePicture()
{
	PlaceCamera(0.f);
	CharacterMesh->TickAnimation(0.7f, false);
	CharacterMesh->RefreshBoneTransforms();
	CharacterMesh->RefreshFollowerComponents();
	SceneCapture->CaptureScene();
}

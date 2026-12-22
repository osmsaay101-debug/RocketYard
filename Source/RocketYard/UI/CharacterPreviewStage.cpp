#include "UI/CharacterPreviewStage.h"
#include "Animation/AnimSequence.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/RYLookTypes.h"
#include "Engine/DataTable.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Materials/MaterialInterface.h"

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
	CharacterMesh->SetCastShadow(false);
	CharacterMesh->SetBoundsScale(10.f);
	CharacterMesh->SetRelativeLocation(FVector(0.f, 0.f, -88.f));
	CharacterMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));

	SceneCapture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("SceneCapture"));
	SceneCapture->SetupAttachment(RootScene);
	SceneCapture->SetRelativeLocation(FVector(-250.f, 0.f, 8.f));
	SceneCapture->SetRelativeRotation(FRotator(-2.f, 0.f, 0.f));
	SceneCapture->FOVAngle = 40.f;
	SceneCapture->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	SceneCapture->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
	SceneCapture->bCaptureEveryFrame = false;
	SceneCapture->bCaptureOnMovement = false;
	SceneCapture->bAlwaysPersistRenderingState = true;
	SceneCapture->ShowFlags.SetAtmosphere(false);
	SceneCapture->ShowFlags.SetFog(false);

	KeyLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("KeyLight"));
	KeyLight->SetupAttachment(RootScene);
	KeyLight->SetRelativeLocation(FVector(-180.f, -120.f, 140.f));
	KeyLight->bUseInverseSquaredFalloff = false;
	KeyLight->AttenuationRadius = 1500.f;
	KeyLight->SetIntensity(10.f);
	KeyLight->SetLightColor(FLinearColor(1.0f, 0.96f, 0.90f));
	KeyLight->SetCastShadows(false);

	FillLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FillLight"));
	FillLight->SetupAttachment(RootScene);
	FillLight->SetRelativeLocation(FVector(-150.f, 150.f, 60.f));
	FillLight->bUseInverseSquaredFalloff = false;
	FillLight->AttenuationRadius = 1500.f;
	FillLight->SetIntensity(5.f);
	FillLight->SetLightColor(FLinearColor(0.82f, 0.90f, 1.0f));
	FillLight->SetCastShadows(false);

	RimLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("RimLight"));
	RimLight->SetupAttachment(RootScene);
	RimLight->SetRelativeLocation(FVector(150.f, 40.f, 120.f));
	RimLight->bUseInverseSquaredFalloff = false;
	RimLight->AttenuationRadius = 1500.f;
	RimLight->SetIntensity(7.f);
	RimLight->SetLightColor(FLinearColor(1.0f, 0.85f, 0.65f));
	RimLight->SetCastShadows(false);
}

void ACharacterPreviewStage::SetStageActive(bool bActive)
{
	bIsActive = bActive;
	SetActorTickEnabled(bActive);

	if (bActive)
	{
		if (!RenderTarget)
		{
			RenderTarget = NewObject<UTextureRenderTarget2D>(this, TEXT("RT_CharacterPreview"));
			RenderTarget->ClearColor = FLinearColor(0.06f, 0.08f, 0.11f, 1.0f);
			RenderTarget->RenderTargetFormat = ETextureRenderTargetFormat::RTF_RGBA8_SRGB;
			RenderTarget->InitAutoFormat(512, 640);
			SceneCapture->TextureTarget = RenderTarget;
		}

		if (CharacterMesh && !CharacterMesh->GetSkeletalMeshAsset())
		{
			if (USkeletalMesh* Sk = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Art/Characters/Rigged/SK_Prisoner_V3_Clean.SK_Prisoner_V3_Clean")))
			{
				CharacterMesh->SetSkeletalMesh(Sk);
				if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/Characters/Rigged/M_SK_Prisoner_V3.M_SK_Prisoner_V3")))
				{
					CharacterMesh->SetMaterial(0, Mat);
				}
				const FBoxSphereBounds Bounds = Sk->GetBounds();
				const float TargetHeight = 175.f;
				const float MeshHeight = FMath::Max(1.f, Bounds.BoxExtent.Z * 2.f);
				const float ScaleFactor = (MeshHeight < 20.f || MeshHeight > 300.f) ? (TargetHeight / MeshHeight) : 1.f;
				CharacterMesh->SetRelativeScale3D(FVector(ScaleFactor));
				CharacterMesh->SetRelativeLocation(FVector(0.f, 0.f, -Bounds.Origin.Z * ScaleFactor));
			}
			ApplyLook(0);
			ApplyAnimationByIndex(CurrentAnimIndex);
		}

		SceneCapture->ShowOnlyActors.Reset();
		SceneCapture->ShowOnlyActors.Add(this);
		SceneCapture->bCaptureEveryFrame = true;
	}
	else
	{
		SceneCapture->bCaptureEveryFrame = false;
	}
}

void ACharacterPreviewStage::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bIsActive && CharPivot)
	{
		CharPivot->AddLocalRotation(FRotator(0.f, 32.f * DeltaSeconds, 0.f));
	}
}

FString ACharacterPreviewStage::CycleAnimation()
{
	CurrentAnimIndex = (CurrentAnimIndex + 1) % 5;
	ApplyLook(LookIndex + 1); // G-50: every press shows the next of the prisoners
	ApplyAnimationByIndex(CurrentAnimIndex);

	static const TCHAR* Labels[5] = { TEXT("IDLE"), TEXT("YURUME"), TEXT("KOSMA"), TEXT("ZIPLAMA"), TEXT("TASIMA") };
	return Labels[CurrentAnimIndex];
}

void ACharacterPreviewStage::ApplyLook(int32 Index)
{
	const UDataTable* Looks = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_CharacterLooks.DT_CharacterLooks"));
	if (!Looks || !CharacterMesh)
	{
		return;
	}
	auto Find = [Looks](int32 i) { return Looks->FindRow<FRYCharacterLookRow>(FName(*FString::Printf(TEXT("Prisoner_%d"), i + 1)), TEXT("Preview"), false); };
	const FRYCharacterLookRow* Look = Find(Index);
	if (!Look)
	{
		Index = 0;
		Look = Find(0);
	}
	if (Look && Look->Mesh)
	{
		LookIndex = Index;
		CharacterMesh->EmptyOverrideMaterials();
		CharacterMesh->SetSkeletalMesh(Look->Mesh);
		if (Look->Material)
		{
			CharacterMesh->SetMaterial(0, Look->Material);
		}
	}
}

void ACharacterPreviewStage::ApplyAnimationByIndex(int32 Index)
{
	static const TCHAR* Paths[5] = {
		TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Idle.Anim_Prisoner_V3_Idle"),
		TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Walk.Anim_Prisoner_V3_Walk"),
		TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Run.Anim_Prisoner_V3_Run"),
		TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Jump.Anim_Prisoner_V3_Jump"),
		TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Carry.Anim_Prisoner_V3_Carry")
	};

	if (CharacterMesh)
	{
		if (UAnimSequence* Seq = LoadObject<UAnimSequence>(nullptr, Paths[Index % 5]))
		{
			CharacterMesh->PlayAnimation(Seq, true);
		}
	}
}

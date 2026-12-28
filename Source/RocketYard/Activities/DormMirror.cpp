#include "Activities/DormMirror.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "UObject/ConstructorHelpers.h"

const FVector2D ADormMirror::HalfSize(25.6, 28.5);

namespace
{
	constexpr float FadeSeconds = 0.2f;
}

ADormMirror::ADormMirror()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork; // after the camera has moved, else the picture lags a frame behind
	bReplicates = false;
	SetCanBeDamaged(false);

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	Glass = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Glass"));
	Glass->SetupAttachment(RootComponent);
	Glass->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Glass->SetCanEverAffectNavigation(false);
	Glass->SetCastShadow(false);
	Glass->bReceivesDecals = false;
	Glass->SetCullDistance(900.f);
	// The engine's plane is 100 x 100 cm and looks up: its X to the right as seen on the glass (+Y here), its Z out of the wall
	Glass->SetRelativeRotation(FRotationMatrix::MakeFromZX(FVector::ForwardVector, FVector::RightVector).Rotator());
	Glass->SetRelativeLocation(FVector(0.6f, 0.f, 0.f)); // G-277: in front of the painted glass of the sink, else the two flicker
	Glass->SetRelativeScale3D(FVector(HalfSize.X / 50.0, HalfSize.Y / 50.0, 1.0));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	Glass->SetStaticMesh(Plane.Object);
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Look(TEXT("/Game/Art/DormIsland/Materials/M_Dorm_MirrorGlass.M_Dorm_MirrorGlass"));
	GlassMaterial = Look.Object;

	FaceLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FaceLight"));
	FaceLight->SetupAttachment(RootComponent);
	FaceLight->SetRelativeLocation(FVector(22.f, 0.f, 34.f));
	FaceLight->SetIntensityUnits(ELightUnits::Lumens);
	FaceLight->SetIntensity(0.f);
	FaceLight->SetLightColor(FLinearColor(1.f, 0.88f, 0.72f));
	FaceLight->SetAttenuationRadius(190.f);
	FaceLight->SetSourceRadius(18.f);
	FaceLight->SetSpecularScale(0.25f);
	FaceLight->SetCastShadows(false);
	FaceLight->SetVisibility(false);
	FaceLight->SetLightingChannels(false, true, false); // not the wall around the glass

	Eyes = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Eyes"));
	Eyes->SetupAttachment(RootComponent);
	Eyes->bCaptureEveryFrame = false;
	Eyes->bCaptureOnMovement = false;
	Eyes->bAlwaysPersistRenderingState = true;
	// Light as it is in the scene; the exposure comes with the glass in the player's own picture
	Eyes->CaptureSource = SCS_SceneColorHDRNoAlpha;
	Eyes->bUseCustomProjectionMatrix = true;
	Eyes->ShowFlags.SetMotionBlur(false);
	Eyes->ShowFlags.SetBloom(false);
	Eyes->ShowFlags.SetScreenSpaceReflections(false);
	Eyes->ShowFlags.SetContactShadows(false);
	Eyes->ShowFlags.SetVolumetricFog(false);
}

void ADormMirror::EndPlay(const EEndPlayReason::Type Reason)
{
	Rest();
	Super::EndPlay(Reason);
}

bool ADormMirror::Aim(const FVector& Eye)
{
	const FVector E = GetActorTransform().InverseTransformPosition(Eye);
	if (E.X < 2.0 || !GlassMaterial)
	{
		return false;
	}
	if (!Picture)
	{
		Picture = NewObject<UTextureRenderTarget2D>(this);
		Picture->ClearColor = FLinearColor::Black;
		Picture->bAutoGenerateMips = true; // from a few steps away the picture is larger than the glass on the screen
		Picture->InitCustomFormat(FMath::RoundToInt32(Pixels * HalfSize.X / HalfSize.Y), Pixels, PF_FloatRGBA, true);
		Eyes->TextureTarget = Picture;
	}
	if (!Material)
	{
		Material = UMaterialInstanceDynamic::Create(GlassMaterial, this);
		Glass->SetMaterial(0, Material);
	}
	Material->SetTextureParameterValue(TEXT("Reflection"), Picture);

	Eyes->SetRelativeLocationAndRotation(FVector(-E.X, E.Y, E.Z), FRotator::ZeroRotator);
	Eyes->MaxViewDistanceOverride = ViewDistance;
	// The four edges of the glass one unit in front of the mirrored eye, and everything up to the glass cut away
	const double L = (-HalfSize.X - E.Y) / E.X, R = (HalfSize.X - E.Y) / E.X;
	const double B = (-HalfSize.Y - E.Z) / E.X, T = (HalfSize.Y - E.Z) / E.X;
	Eyes->CustomProjectionMatrix = FMatrix(
		FPlane(2.0 / (R - L), 0.0, 0.0, 0.0),
		FPlane(0.0, 2.0 / (T - B), 0.0, 0.0),
		FPlane(-(R + L) / (R - L), -(T + B) / (T - B), 0.0, 1.0),
		FPlane(0.0, 0.0, E.X + 0.5, 0.0));
	return true;
}

void ADormMirror::Show(float NewAmount)
{
	Amount = NewAmount;
	if (Material)
	{
		Material->SetScalarParameterValue(TEXT("Amount"), Amount);
	}
	FaceLight->SetVisibility(Amount > 0.f);
	FaceLight->SetIntensity(FaceLumens * Amount);
}

void ADormMirror::ReflectNow(const FVector& Eye, ACH_Prisoner* Who)
{
	if (Aim(Eye))
	{
		Show(1.f);
		DressBody(Who);
		Eyes->CaptureScene();
	}
}

void ADormMirror::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const APlayerController* PC = GEngine ? GEngine->GetFirstLocalPlayerController(GetWorld()) : nullptr;
	const FVector Eye = PC && PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : FVector::ZeroVector;
	const float Away = PC ? static_cast<float>(FVector::Dist(Eye, GetActorLocation())) : MAX_flt;
	const bool bNear = Away < Range;
	const bool bSeen = bNear && Glass->WasRecentlyRendered(0.2f);

	const float Reach = 1.f - FMath::SmoothStep(Range * 0.8f, Range, Away);
	const float Goal = bSeen ? Reach : 0.f;
	const float Next = FMath::Min(FMath::FInterpConstantTo(Amount, Goal, DeltaSeconds, 1.f / FadeSeconds), Reach);
	if (Next <= 0.f || !Aim(Eye))
	{
		if (Amount > 0.f || Dressed.IsValid())
		{
			Show(0.f);
			Rest();
		}
		if (Picture && !bNear)
		{
			Eyes->TextureTarget = nullptr; // eight cells: only the one he is in keeps its picture
			Material->SetTextureParameterValue(TEXT("Reflection"), nullptr);
			Picture = nullptr;
		}
		return;
	}
	Show(Next);
	if (bSeen)
	{
		DressBody(Cast<ACH_Prisoner>(PC->GetPawn()));
		Eyes->CaptureSceneDeferred();
	}
}

void ADormMirror::DressBody(ACH_Prisoner* Prisoner)
{
	if (Dressed != Prisoner)
	{
		Rest();
		Dressed = Prisoner;
		if (Prisoner)
		{
			// Nobody drew his body on this machine so far, so its bones stood still
			OldAnimTick = static_cast<uint8>(Prisoner->GetMesh()->VisibilityBasedAnimTickOption);
			Prisoner->GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			OldChannels = Prisoner->GetMesh()->LightingChannels;
			Prisoner->GetMesh()->SetLightingChannels(OldChannels.bChannel0, true, OldChannels.bChannel2);
		}
	}
	Eyes->HiddenComponents.Reset();
	int32 Used = 0;
	FTransform InHand;
	FName Bone;
	const UCOMP_PrisonerTools* Tools = Prisoner ? Prisoner->FindComponentByClass<UCOMP_PrisonerTools>() : nullptr;
	if (UStaticMeshComponent* Held = Tools ? Tools->GetViewToolOnBody(InHand, Bone) : nullptr)
	{
		TArray<USceneComponent*> Parts;
		Held->GetChildrenComponents(true, Parts);
		Parts.Insert(Held, 0);
		const FTransform Tool = Held->GetComponentTransform();
		for (USceneComponent* C : Parts)
		{
			UStaticMeshComponent* Part = Cast<UStaticMeshComponent>(C);
			if (!Part || !Part->IsVisible() || !Part->GetStaticMesh())
			{
				continue;
			}
			Eyes->HiddenComponents.Add(Part);
			if (!ToolCopies.IsValidIndex(Used))
			{
				UStaticMeshComponent* New = NewObject<UStaticMeshComponent>(this);
				New->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				New->SetCanEverAffectNavigation(false);
				New->SetCastShadow(false);
				New->bVisibleInSceneCaptureOnly = true;
				New->SetupAttachment(RootComponent);
				New->RegisterComponent();
				ToolCopies.Add(New);
			}
			UStaticMeshComponent* Copy = ToolCopies[Used++];
			if (Copy->GetAttachParent() != Prisoner->GetMesh())
			{
				Copy->AttachToComponent(Prisoner->GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, Bone);
			}
			Copy->SetStaticMesh(Part->GetStaticMesh());
			for (int32 i = 0; i < Part->GetNumMaterials(); ++i)
			{
				Copy->SetMaterial(i, Part->GetMaterial(i));
			}
			Copy->SetRelativeTransform(Part->GetComponentTransform().GetRelativeTransform(Tool) * InHand);
			Copy->SetVisibility(true);
		}
	}
	for (int32 i = Used; i < ToolCopies.Num(); ++i)
	{
		ToolCopies[i]->SetVisibility(false);
	}
}

void ADormMirror::Rest()
{
	if (ACH_Prisoner* Prisoner = Dressed.Get())
	{
		Prisoner->GetMesh()->VisibilityBasedAnimTickOption = static_cast<EVisibilityBasedAnimTickOption>(OldAnimTick);
		Prisoner->GetMesh()->SetLightingChannels(OldChannels.bChannel0, OldChannels.bChannel1, OldChannels.bChannel2);
	}
	Dressed = nullptr;
	for (UStaticMeshComponent* Copy : ToolCopies)
	{
		if (Copy)
		{
			Copy->DestroyComponent(); // it hangs on the prisoner, who may leave
		}
	}
	ToolCopies.Reset();
}

#include "AI_And_Events/DormEscapePoster.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

const FVector ADormEscapePoster::HouseSpot(-855.7f, 0.f, 0.f);

ADormEscapePoster::ADormEscapePoster()
{
	bReplicates = true;
	bAlwaysRelevant = true; // it decides who gets through the wall
	SetNetUpdateFrequency(5.f);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false; // only while the paper moves

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(Root);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCanEverAffectNavigation(false);
	Mesh->SetCullDistance(4000.f);

	// The whole sheet, also while it is rolled up: so it can be let down again from outside, through the hole
	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	InteractBox->SetupAttachment(Root);
	InteractBox->SetRelativeLocation(FVector(1.5f, 0.f, 114.f));
	InteractBox->SetBoxExtent(FVector(2.f, 73.f, 112.f));
	InteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	InteractBox->SetCanEverAffectNavigation(false);

	Blocker = CreateDefaultSubobject<UBoxComponent>(TEXT("Blocker"));
	Blocker->SetupAttachment(Root);
	Blocker->SetRelativeLocation(FVector(-2.f, 0.f, 65.f));
	Blocker->SetBoxExtent(FVector(2.f, 60.f, 65.f));
	Blocker->SetCollisionResponseToAllChannels(ECR_Block);
	Blocker->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore); // the box above answers for it
	Blocker->SetCanEverAffectNavigation(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> MeshFinder(TEXT("/Game/Art/DormIsland/SM_Dorm_EscapePoster.SM_Dorm_EscapePoster"));
	if (MeshFinder.Succeeded()) { Mesh->SetStaticMesh(MeshFinder.Object); }
	static ConstructorHelpers::FObjectFinder<USoundBase> PaperFinder(TEXT("/Game/Audio/Dorm/SFX_Dorm_PaperRoll.SFX_Dorm_PaperRoll"));
	if (PaperFinder.Succeeded()) { PaperSound = PaperFinder.Object; }

	SoundReach = CreateDefaultSubobject<USoundAttenuation>(TEXT("SoundReach"));
	SoundReach->Attenuation.bAttenuate = true;
	SoundReach->Attenuation.bSpatialize = true;
	SoundReach->Attenuation.AttenuationShapeExtents = FVector(150.f);
	SoundReach->Attenuation.FalloffDistance = 1200.f;
}

void ADormEscapePoster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADormEscapePoster, bCovered);
}

void ADormEscapePoster::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() != NM_DedicatedServer && Mesh->GetStaticMesh())
	{
		Paper = Mesh->CreateDynamicMaterialInstance(0);
	}
	// Whoever joins now sees it as it is, without the movement
	Roll = bCovered ? 0.f : 1.f;
	ShowRoll(Roll);
	ApplyCovered();
}

void ADormEscapePoster::ShowRoll(float InRoll)
{
	if (Paper)
	{
		Paper->SetScalarParameterValue(TEXT("Roll"), FMath::InterpEaseInOut(0.f, 1.f, InRoll, 1.7f));
	}
}

FText ADormEscapePoster::GetBusyMessage() const
{
	return FText::FromString(TEXT("Delikte biri var, poster inmiyor."));
}

void ADormEscapePoster::ApplyCovered()
{
	Blocker->SetCollisionEnabled(bCovered ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
}

void ADormEscapePoster::OnRep_Covered()
{
	if (!HasActorBegunPlay())
	{
		return;
	}
	ApplyCovered();
	if (GetNetMode() != NM_DedicatedServer)
	{
		if (PaperSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, PaperSound, GetActorLocation() + FVector(0.f, 0.f, 110.f), 1.f, bCovered ? 0.8f : 0.95f, 0.f, SoundReach);
		}
		SetActorTickEnabled(true);
	}
}

void ADormEscapePoster::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Goal = bCovered ? 0.f : 1.f;
	Roll = FMath::FInterpConstantTo(Roll, Goal, DeltaSeconds, 1.f / FMath::Max(0.1f, RollSeconds));
	ShowRoll(Roll);
	if (Roll == Goal)
	{
		SetActorTickEnabled(false);
	}
}

bool ADormEscapePoster::IsHoleBusy() const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		// The wall reaches from here WallDepth back; whoever stands flat against it on either side is out of the way
		const FVector L = GetActorTransform().InverseTransformPosition(It->GetActorLocation());
		if (L.X > -(WallDepth + 28.f) && L.X < 30.f && FMath::Abs(L.Y) < 90.f && L.Z > 0.f && L.Z < 200.f)
		{
			return true;
		}
	}
	return false;
}

bool ADormEscapePoster::SetCovered(bool bNewCovered)
{
	if (!HasAuthority() || (bNewCovered && !bCovered && IsHoleBusy()))
	{
		return false;
	}
	if (bCovered != bNewCovered)
	{
		bCovered = bNewCovered;
		ForceNetUpdate();
		OnRep_Covered();
	}
	return true;
}

void ADormEscapePoster::Interact_Implementation(AController* Interactor)
{
	// Who: the server only, for the controller's own prisoner, on his feet. How far: the server's own trace found the poster and
	// the body must be near it. How often: once per UseCooldown.
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !Prisoner || Prisoner->IsTased() || Prisoner->IsGettingUp() || Prisoner->IsAdminSpectating() || Now < NextUseTime
		|| FVector::DistSquared(Prisoner->GetActorLocation(), InteractBox->GetComponentLocation()) > FMath::Square(UseRange))
	{
		return;
	}
	NextUseTime = Now + UseCooldown;
	if (!SetCovered(!bCovered))
	{
		PC->Client_ShowStatusMessage(GetBusyMessage());
	}
}

FText ADormEscapePoster::GetInteractPrompt_Implementation() const
{
	return FText::FromString(bCovered ? TEXT("[E] Posteri Kaldir") : TEXT("[E] Deligi Posterle Kapat"));
}

// ---------------------------------------------------------------------------------------------------------------------
// G-70: the sheets in front of the hole in the outer wall

ADormWallSheet::ADormWallSheet()
{
	WallDepth = 30.f;
	RollSeconds = 1.1f;
	UseCooldown = 1.0f;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SheetFinder(TEXT("/Game/Art/DormIsland/SM_Dorm_WallSheet.SM_Dorm_WallSheet"));
	Mesh->SetStaticMesh(SheetFinder.Succeeded() ? SheetFinder.Object : nullptr);
	Mesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	// [E] works on the sheets themselves too, also where they lean when the way is free
	Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	Mesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	InteractBox->SetRelativeLocation(FVector(4.f, 0.f, 70.f));
	InteractBox->SetBoxExtent(FVector(3.f, 66.f, 68.f));
	Blocker->SetRelativeLocation(FVector(-3.f, 0.f, 70.f));
	Blocker->SetBoxExtent(FVector(3.f, 66.f, 70.f));

	static ConstructorHelpers::FObjectFinder<USoundBase> MetalFinder(TEXT("/Game/Audio/Environment/SFX_Cell_DoorOpen_01.SFX_Cell_DoorOpen_01"));
	PaperSound = MetalFinder.Succeeded() ? MetalFinder.Object : nullptr;
}

FTransform ADormWallSheet::SpotOnWall()
{
	return FTransform(FRotator(0.f, 90.f, 0.f), FVector(-75.f, 15.f, 0.f));
}

void ADormWallSheet::ShowRoll(float InRoll)
{
	// Lifted a little, dragged along the wall and left leaning askew on one corner
	const float T = FMath::InterpEaseInOut(0.f, 1.f, InRoll, 1.6f);
	const float Tilt = FMath::DegreesToRadians(3.f * T + 2.5f * FMath::Sin(T * PI));
	const FQuat Turn = FQuat(FVector::ForwardVector, Tilt) * FQuat(FRotator(0.f, -90.f, 0.f));
	Mesh->SetRelativeLocationAndRotation(FVector(0.f, -SlideDistance * T, 81.f * FMath::Sin(Tilt)), Turn);
}

FText ADormWallSheet::GetBusyMessage() const
{
	return FText::FromString(TEXT("Delikte biri var, sac kapanmiyor."));
}

FText ADormWallSheet::GetInteractPrompt_Implementation() const
{
	return FText::FromString(IsCovered() ? TEXT("[E] Saci Kenara Cek") : TEXT("[E] Deligi Sacla Kapat"));
}

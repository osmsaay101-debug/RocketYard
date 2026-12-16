#include "Player/CashPickupActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"

ACashPickupActor::ACashPickupActor()
{
	bReplicates = true;
	SetReplicateMovement(true);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.25f;

	PickupCollision = CreateDefaultSubobject<USphereComponent>(TEXT("PickupCollision"));
	// Only the [E] trace hits the cash: players walk over it, and it must not push a lying body around
	PickupCollision->InitSphereRadius(40.f);
	PickupCollision->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	PickupCollision->SetCollisionResponseToAllChannels(ECR_Ignore);
	PickupCollision->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	RootComponent = PickupCollision;

	CashMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CashMesh"));
	CashMesh->SetupAttachment(RootComponent);
	CashMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CashMesh->SetRelativeLocation(FVector(0.f, 0.f, -12.f));
	CashMesh->SetRelativeScale3D(FVector(1.5f));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CashFinder(TEXT("/Game/Art/Props/Gameplay/SM_CashWad.SM_CashWad"));
	if (CashFinder.Succeeded())
	{
		CashMesh->SetStaticMesh(CashFinder.Object);
	}
}

void ACashPickupActor::BeginPlay()
{
	Super::BeginPlay();

	if (LifeSpanSeconds > 0.f)
	{
		SetLifeSpan(LifeSpanSeconds);
	}

	// Cash is dropped at chest height; let it land
	if (HasAuthority() && GetWorld())
	{
		const FVector Start = GetActorLocation() + FVector(0.f, 0.f, 20.f);
		FHitResult Ground;
		FCollisionQueryParams Params;
		Params.AddIgnoredActor(this);
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_WorldStatic);
		Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
		if (GetWorld()->LineTraceSingleByObjectType(Ground, Start, Start - FVector(0.f, 0.f, 1500.f), Objects, Params))
		{
			SetActorLocation(Ground.ImpactPoint + FVector(0.f, 0.f, 14.f));
		}
	}
}

void ACashPickupActor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	const float Remaining = GetLifeSpan();
	if (CashMesh && Remaining > 0.f && Remaining <= BlinkLeadSeconds)
	{
		bBlinkVisible = !bBlinkVisible;
		CashMesh->SetVisibility(bBlinkVisible);
	}
}

void ACashPickupActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ACashPickupActor, CashAmount);
}

void ACashPickupActor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn()))
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			Stash->AddPersonalCoins(CashAmount);
			Destroy();
		}
	}
}

FText ACashPickupActor::GetInteractPrompt_Implementation() const
{
	return FText::Format(FText::FromString(TEXT("[E] Parayı Al (${0})")), FText::AsNumber(CashAmount));
}

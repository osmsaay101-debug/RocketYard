#include "Activities/WashedBarrel.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYMatchStats.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UObject/ConstructorHelpers.h"

AWashedBarrel::AWashedBarrel()
{
	bReplicates = true;
	SetReplicateMovement(true);

	BarrelMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BarrelMesh"));
	BarrelMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = BarrelMesh;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BarrelFinder(TEXT("/Game/Art/Props/Gameplay/SM_WashedBarrel.SM_WashedBarrel"));
	if (BarrelFinder.Succeeded())
	{
		BarrelMesh->SetStaticMesh(BarrelFinder.Object);
	}
}

void AWashedBarrel::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority())
	{
		const FVector Location = GetActorLocation();
		FHitResult Ground;
		FCollisionQueryParams Params;
		Params.AddIgnoredActor(this);
		if (GetWorld()->LineTraceSingleByChannel(Ground, Location + FVector(0.f, 0.f, 250.f), Location - FVector(0.f, 0.f, 600.f), ECC_Visibility, Params))
		{
			SetActorLocation(Ground.ImpactPoint);
		}
	}
}

void AWashedBarrel::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner || IsActorBeingDestroyed())
	{
		return;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	FInventoryItemData Rum;
	Rum.ItemId = FName(TEXT("ContrabandRum"));
	Rum.DisplayName = FText::FromString(TEXT("Kaçak Rom"));
	Rum.Category = EItemCategory::Contraband;
	Rum.BaseValue = 90;
	Rum.QuotaValue = 2;
	Stash->AddContrabandItem(Rum);

	const int32 Cash = FMath::RandRange(3, 8) * 10;
	Stash->AddPersonalCoins(Cash);
	RYStats::Add(Prisoner, ERYStat::Earned, Cash); // G-173
	Player->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Fıçıdan kaçak rom ve ıslak $%d çıktı! Gardiyana gösterme."), Cash)), ENotifySeverity::Success);
	Destroy();
}

FText AWashedBarrel::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Kıyıya Vuran Fıçıyı Aç"));
}

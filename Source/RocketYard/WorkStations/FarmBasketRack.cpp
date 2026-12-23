// Rocket Yard - G-78: the bench in the farm shed with the piles of empty corn baskets
#include "WorkStations/FarmBasketRack.h"

#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Controller.h"
#include "Net/UnrealNetwork.h"
#include "Core/RYUseKeys.h"
#include "Player/CH_Prisoner.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/OddityLocal.h"

AFarmBasketRack::AFarmBasketRack()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = true;
	SetNetUpdateFrequency(2.f);

	Bench = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Bench"));
	SetRootComponent(Bench);
	Bench->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Bench->SetCullDistance(9000.f);

	Piles = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Piles"));
	Piles->SetupAttachment(Bench);
	Piles->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Piles->SetCanEverAffectNavigation(false);
	Piles->SetCullDistances(0, 6000);

	Block = CreateDefaultSubobject<UBoxComponent>(TEXT("Block"));
	Block->SetupAttachment(Bench);
	Block->SetBoxExtent(FVector(63.0, 28.0, 45.0));
	Block->SetRelativeLocation(FVector(0.0, 0.0, 45.0));
	Block->SetCollisionProfileName(TEXT("BlockAll"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> BenchFinder(TEXT("/Game/Art/Props/Goods/SM_Farm_BasketRack.SM_Farm_BasketRack"));
	Bench->SetStaticMesh(BenchFinder.Object);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BasketFinder(TEXT("/Game/Art/Props/Goods/SM_Goods_CornBasket.SM_Goods_CornBasket"));
	Piles->SetStaticMesh(BasketFinder.Object);
}

void AFarmBasketRack::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFarmBasketRack, Left);
}

void AFarmBasketRack::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ShowPiles();
}

void AFarmBasketRack::BeginPlay()
{
	Super::BeginPlay();
	ShowPiles();
	if (HasAuthority())
	{
		GetWorldTimerManager().SetTimer(CountTimer, this, &AFarmBasketRack::Count, 1.f, true);
	}
}

void AFarmBasketRack::OnRep_Left() { ShowPiles(); }

void AFarmBasketRack::Count()
{
	const uint8 Now = static_cast<uint8>(FMath::Clamp(Baskets - ACaveOddity::CountBaskets(GetWorld()), 0, 255));
	if (Now != Left)
	{
		Left = Now;
		ShowPiles();
		ForceNetUpdate();
	}
}

void AFarmBasketRack::ShowPiles()
{
	if (GetNetMode() == NM_DedicatedServer || Piles->GetInstanceCount() == Left)
	{
		return;
	}
	// Two piles, one basket in the other
	TArray<FTransform> At;
	for (int32 i = 0; i < Left; ++i)
	{
		const int32 Pile = i % 2, High = i / 2;
		At.Emplace(FRotator(0.0, 14.0 + 37.0 * Pile + (High % 3 - 1) * 9.0, 0.0), FVector(Pile ? 30.0 : -29.0, Pile ? -1.0 : 1.5, 39.6 + 13.5 * High));
	}
	Piles->ClearInstances();
	Piles->AddInstances(At, false);
}

void AFarmBasketRack::Interact_Implementation(AController* Interactor)
{
	// Who: the controller's own prisoner, on his feet. How far: the server's own trace found the rack, and he must stand near it.
	// How often: three times a second at most; there are never more baskets than Baskets.
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !Who || Who->IsTased() || Now < NextInteract || FVector::Dist(Who->GetActorLocation(), GetActorLocation()) > Reach)
	{
		return;
	}
	NextInteract = Now + 0.3;
	if (ACaveOddity* Held = ACaveOddity::CarriedBy(Who))
	{
		if (Held->IsBasket() && Held->GetCorn() == 0)
		{
			Held->Destroy(); // EndPlay frees the hands
		}
	}
	else if (ACaveOddity::GiveBasket(Who, Baskets))
	{
		OddLocal::Tell(Who, TEXT("Sepet elinde: tarlada kopardigin misir icine dolar."), ENotifySeverity::Success);
	}
	else if (OddLocal::HandsFree(Who))
	{
		OddLocal::Tell(Who, TEXT("Bos sepet kalmadi, hepsi kullanimda."), ENotifySeverity::Warning);
	}
	Count();
}

FText AFarmBasketRack::GetInteractPrompt_Implementation() const
{
	return RYUseKeys::Line(ERYUse::Hold, TEXT("MISIR SEPETI AL"));
}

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

	BasketFor = TEXT("Hay");
	PilePlaces = { FTransform(FRotator(0.0, 14.0, 0.0), FVector(-29.0, 1.5, 39.6)), FTransform(FRotator(0.0, 51.0, 0.0), FVector(30.0, -1.0, 39.6)) };
	TakenText = TEXT("Sepet elinde: tarlada kopardığın mısır içine dolar.");
	TakeLine = TEXT("MISIR SEPETİ AL");
}

AFishBasketRack::AFishBasketRack()
{
	// Made by Tools/Blender/build_fish_basket_g118.py: the bench is 1.72 m long and 0.62 m deep, its boards are 38 cm high, it is open towards +Y
	static ConstructorHelpers::FObjectFinder<UStaticMesh> StandFinder(TEXT("/Game/Art/Props/Goods/SM_Fish_BasketRack.SM_Fish_BasketRack"));
	Bench->SetStaticMesh(StandFinder.Object);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> FishBasketFinder(TEXT("/Game/Art/Props/Goods/SM_Goods_FishBasket.SM_Goods_FishBasket"));
	Piles->SetStaticMesh(FishBasketFinder.Object);
	Block->SetBoxExtent(FVector(88.0, 33.5, 54.0));
	Block->SetRelativeLocation(FVector(0.0, -2.5, 54.0));

	BasketFor = TEXT("Fish");
	PilePlaces = { FTransform(FRotator(0.0, 90.0, 0.0), FVector(-41.0, 4.0, 38.2)), FTransform(FRotator(0.0, 90.0, 0.0), FVector(41.0, 4.0, 38.2)) };
	PileStep = 12.f;
	PileTwist = 1.6f;
	TakenText = TEXT("Balık sepeti elinde: yakınına koy ya da elinde tut, tuttuğun balık içine girer.");
	TakeLine = TEXT("BALIK SEPETİ AL");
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
	const uint8 Now = static_cast<uint8>(FMath::Clamp(Baskets - ACaveOddity::CountBaskets(GetWorld(), BasketFor), 0, 255));
	if (Now != Left)
	{
		Left = Now;
		ShowPiles();
		ForceNetUpdate();
	}
}

void AFarmBasketRack::ShowPiles()
{
	if (GetNetMode() == NM_DedicatedServer || Piles->GetInstanceCount() == Left || PilePlaces.Num() == 0)
	{
		return;
	}
	// One basket in the other
	TArray<FTransform> At;
	for (int32 i = 0; i < Left; ++i)
	{
		const int32 High = i / PilePlaces.Num();
		FTransform One = PilePlaces[i % PilePlaces.Num()];
		One.ConcatenateRotation(FQuat(FVector::UpVector, FMath::DegreesToRadians((High % 3 - 1) * PileTwist)));
		One.AddToTranslation(FVector(0.0, 0.0, PileStep * High));
		At.Add(One);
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
		if (Held->GetBasketFor() == BasketFor && Held->GetInside() == 0)
		{
			Held->Destroy(); // EndPlay frees the hands
		}
	}
	else if (ACaveOddity::GiveBasket(Who, BasketFor, Baskets))
	{
		OddLocal::Tell(Who, TakenText, ENotifySeverity::Success);
	}
	else if (OddLocal::HandsFree(Who))
	{
		OddLocal::Tell(Who, TEXT("Boş sepet kalmadı, hepsi kullanımda."), ENotifySeverity::Warning);
	}
	Count();
}

FText AFarmBasketRack::GetInteractPrompt_Implementation() const
{
	return RYUseKeys::Line(ERYUse::Hold, TakeLine);
}

#include "WorkStations/ToolBench.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "UObject/ConstructorHelpers.h"

const FVector AToolBench::Spot(2960.f, -13930.f, 409.f); // north of the entry, where the quota crate stood; the entry, the road and the way out of the tuktuk's place stay free

AToolBench::AToolBench()
{
	bReplicates = true;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Shelter(TEXT("/Game/Art/Props/Gameplay/SM_ToolBenchShelter.SM_ToolBenchShelter"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Bench(TEXT("/Game/Art/DailyCave/SM_PickBench.SM_PickBench"));
	ShelterMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Shelter"));
	SetRootComponent(ShelterMesh);
	ShelterMesh->SetStaticMesh(Shelter.Object);
	ShelterMesh->SetCollisionProfileName(TEXT("BlockAll"));
	BenchMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Bench"));
	BenchMesh->SetupAttachment(ShelterMesh);
	BenchMesh->SetStaticMesh(Bench.Object);
	BenchMesh->SetRelativeLocation(FVector(-28.f, 0.f, 12.f)); // on the planks (SHELTER_DECK in build_quota_station_g105.py), against the wall
	BenchMesh->SetCollisionProfileName(TEXT("BlockAll"));

	BenchLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("Lantern"));
	BenchLight->SetupAttachment(BenchMesh);
	BenchLight->SetRelativeLocation(FVector(14.f, 66.5f, 156.f));
	BenchLight->SetIntensityUnits(ELightUnits::Candelas);
	BenchLight->SetIntensity(4.f);
	BenchLight->SetAttenuationRadius(360.f);
	BenchLight->SetLightColor(FLinearColor(1.f, 0.62f, 0.3f));
	BenchLight->SetCastShadows(false);
	BenchLight->MaxDrawDistance = 5000.f;
	BenchLight->MaxDistanceFadeRange = 1000.f;
}

bool AToolBench::IsNear(const AActor* Who) const
{
	return Who && BenchMesh->Bounds.GetBox().ComputeSquaredDistanceToPoint(Who->GetActorLocation()) < FMath::Square(BenchReach);
}

bool AToolBench::IsAtBench(const AActor* Who)
{
	if (const UWorld* World = Who ? Who->GetWorld() : nullptr)
	{
		for (TActorIterator<AToolBench> It(World); It; ++It)
		{
			if (It->IsNear(Who))
			{
				return true;
			}
		}
	}
	return false;
}

FText AToolBench::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Aletlerini Gelistir"));
}

void AToolBench::Interact_Implementation(AController* Interactor)
{
	// Who: the pawn's own controller (the interaction component's RPC). How far: the server measures. How often: LastUse.
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!HasAuthority() || !PC || !IsNear(PC->GetPawn()))
	{
		return;
	}
	const double Time = GetWorld()->GetTimeSeconds();
	double& Last = LastUse.FindOrAdd(Interactor, -100.0);
	if (Time - Last < 0.7)
	{
		return;
	}
	Last = Time;
	PC->Client_OpenPickBench(); // buying is the tool component's own server call, with the server's price
}

#include "WorkStations/ToolBench.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "UObject/ConstructorHelpers.h"

const FVector AToolBench::Spot(-1135.f, 6835.f, 120.f); // G-267: on the left when one comes in, its front to the way

AToolBench::AToolBench()
{
	bReplicates = true;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Bench(TEXT("/Game/Art/DailyCave/SM_PickBench.SM_PickBench"));
	BenchMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Bench"));
	SetRootComponent(BenchMesh);
	BenchMesh->SetStaticMesh(Bench.Object);
	BenchMesh->SetCollisionProfileName(TEXT("BlockAll"));

	BenchLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("Lantern"));
	BenchLight->SetupAttachment(BenchMesh);
	BenchLight->SetRelativeLocation(FVector(14.f, 66.5f, 156.f));
	BenchLight->SetIntensityUnits(ELightUnits::Candelas);
	BenchLight->SetIntensity(6.5f); // G-267: 4 under the mine's steady eye was too dark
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
	return FText::FromString(TEXT("[E] Aletlerini Geliştir"));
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

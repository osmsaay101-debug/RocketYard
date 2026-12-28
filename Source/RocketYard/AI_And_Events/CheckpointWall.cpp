#include "AI_And_Events/CheckpointWall.h"
#include "Components/BoxComponent.h"
#include "GameFramework/Actor.h"

namespace
{
	// The hall ends at x 3860, its outer walls lie at y -14828 and -13987 with the roof's edge; the cage's bars at y -14674 and -14126,
	// its beams 12 cm further out; the yard's gate stands at x 8780, its frame ends at z 764
	constexpr double HallWest = 2960.0, HallEast = 3885.0, HallSouth = -14850.0, HallNorth = -13965.0;
	constexpr double CageWest = 3840.0, CageEast = 8800.0, CageSouth = -14686.0, CageNorth = -14114.0;
	constexpr double WallThick = 30.0;    // outwards: nothing of it is felt between the bars
	constexpr double GateOver = 730.0; // the leaves below it swing up to 704
	// G-256: the table beside the detector: from its frame to the wall, from the floor up; whoever wants to pass goes through the detector
	constexpr double TableWest = 3420.0, TableEast = 3610.0, TableSouth = -14172.0, TableNorth = -14040.0;
}

TArray<FBox> RYCheckpointWall::GetBoxes()
{
	return {
		FBox(FVector(HallWest, HallSouth, Under), FVector(HallEast, HallNorth, Top)),
		FBox(FVector(CageWest, CageSouth - WallThick, 330.0), FVector(CageEast, CageSouth, Top)),
		FBox(FVector(CageWest, CageNorth, 330.0), FVector(CageEast, CageNorth + WallThick, Top)),
		FBox(FVector(CageEast - 45.0, CageSouth, GateOver), FVector(CageEast + 5.0, CageNorth, Top)),
		FBox(FVector(TableWest, TableSouth, 330.0), FVector(TableEast, TableNorth, Under)),
	};
}

UBoxComponent* RYCheckpointWall::Add(AActor* Owner, const FBox& Local)
{
	if (!Owner || !Owner->GetRootComponent())
	{
		return nullptr;
	}
	UBoxComponent* Box = NewObject<UBoxComponent>(Owner);
	Box->SetMobility(Owner->GetRootComponent()->Mobility);
	Box->InitBoxExtent(Local.GetExtent());
	Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Box->SetCollisionObjectType(ECC_Destructible); // nothing here looks for that kind
	Box->SetCollisionResponseToAllChannels(ECR_Ignore);
	Box->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Box->SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Block);
	Box->SetGenerateOverlapEvents(false);
	Box->SetCanEverAffectNavigation(false);
	Box->CanCharacterStepUpOn = ECB_No;
	Box->SetupAttachment(Owner->GetRootComponent());
	Box->SetRelativeLocation(Local.GetCenter());
	Box->RegisterComponent();
	return Box;
}

void RYCheckpointWall::Build(AActor* Owner)
{
	if (!Owner)
	{
		return;
	}
	for (const FBox& Box : GetBoxes())
	{
		if (UBoxComponent* Made = Add(Owner, Box))
		{
			Made->SetWorldLocationAndRotation(Box.GetCenter(), FQuat::Identity);
			Made->SetWorldScale3D(FVector::OneVector);
		}
	}
}

bool RYCheckpointWall::IsBetween(const FVector& A, const FVector& B)
{
	// over the table
	if (constexpr double Middle = (TableWest + TableEast) / 2.0; (A.X - Middle) * (B.X - Middle) < 0.0 && FMath::Min(A.Z, B.Z) > 330.0)
	{
		const double Y = FMath::Lerp(A.Y, B.Y, (Middle - A.X) / (B.X - A.X));
		if (Y > TableSouth && Y < TableNorth)
		{
			return true;
		}
	}
	const auto Crosses = [&](double Y, double West, double East)
	{
		if ((A.Y - Y) * (B.Y - Y) >= 0.0 || FMath::Min(A.Z, B.Z) < 250.0)
		{
			return false;
		}
		const double X = FMath::Lerp(A.X, B.X, (Y - A.Y) / (B.Y - A.Y));
		return X > West && X < East;
	};
	return Crosses(CageSouth, 3860.0, CageEast) || Crosses(CageNorth, 3860.0, CageEast) || Crosses(-14785.0, 3000.0, 3860.0) || Crosses(-14045.0, 3000.0, 3860.0);
}

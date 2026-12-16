#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"

namespace
{
	FVector Bezier(const FVector& A, const FVector& B, const FVector& C, float T)
	{
		const float U = 1.f - T;
		return U * U * A + 2.f * U * T * B + T * T * C;
	}

	FVector BezierTangent(const FVector& A, const FVector& B, const FVector& C, float T)
	{
		return 2.f * (1.f - T) * (B - A) + 2.f * T * (C - B);
	}
}

UCOMP_BoatVoyage::UCOMP_BoatVoyage()
{
	PrimaryComponentTick.bCanEverTick = true;
	SetIsReplicatedByDefault(true);
}

void UCOMP_BoatVoyage::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_BoatVoyage, VoyageState);
	DOREPLIFETIME(UCOMP_BoatVoyage, StateStartServerTime);
	DOREPLIFETIME(UCOMP_BoatVoyage, ArriveSeconds);
	DOREPLIFETIME(UCOMP_BoatVoyage, LeaveSeconds);
}

void UCOMP_BoatVoyage::SetBoatActors(const TArray<FName>& MeshNames, FName ActorTag, bool bSeaSideFromOwner)
{
	Boats.Reset();
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		bool bMatch = false;
		if (MeshNames.Num() > 0)
		{
			const AStaticMeshActor* SMA = Cast<AStaticMeshActor>(*It);
			const UStaticMesh* Mesh = SMA && SMA->GetStaticMeshComponent() ? SMA->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
			bMatch = Mesh && MeshNames.Contains(Mesh->GetFName());
		}
		else
		{
			bMatch = !ActorTag.IsNone() && It->ActorHasTag(ActorTag);
		}
		if (bMatch && It->GetRootComponent())
		{
			FBoatPiece& Piece = Boats.AddDefaulted_GetRef();
			Piece.Actor = *It;
		}
	}
	FinishBoatSetup(bSeaSideFromOwner);
}

void UCOMP_BoatVoyage::AddRidersOfClass(const TArray<UClass*>& Classes, float Radius)
{
	if (Boats.Num() == 0 || !GetWorld())
	{
		return;
	}
	const FVector Center = Moored.GetLocation();
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		const bool bClass = Classes.ContainsByPredicate([&It](const UClass* C) { return C && It->IsA(C); });
		if (bClass && It->GetRootComponent() && FVector::Dist2D(It->GetActorLocation(), Center) <= Radius
			&& !Boats.ContainsByPredicate([&It](const FBoatPiece& P) { return P.Actor.Get() == *It; }))
		{
			FBoatPiece& Piece = Boats.AddDefaulted_GetRef();
			Piece.Actor = *It;
		}
	}
	FinishBoatSetup(!SeaDir.IsNearlyZero());
}

void UCOMP_BoatVoyage::FinishBoatSetup(bool bSeaSideFromOwner)
{
	if (Boats.Num() == 0)
	{
		return;
	}
	// Measure from where the pieces stand on the map (a second call comes after they may have moved)
	for (FBoatPiece& Piece : Boats)
	{
		if (AActor* A = Piece.Actor.Get())
		{
			if (const FTransform* Original = MapPoses.Find(A))
			{
				A->SetActorTransform(*Original);
			}
			else
			{
				MapPoses.Add(A, A->GetActorTransform());
			}
		}
	}
	// The biggest piece leads (the hull); the rest keep their place relative to it
	Boats.Sort([](const FBoatPiece& A, const FBoatPiece& B)
	{
		return A.Actor->GetComponentsBoundingBox().GetVolume() > B.Actor->GetComponentsBoundingBox().GetVolume();
	});
	Moored = Boats[0].Actor->GetActorTransform();
	for (FBoatPiece& Piece : Boats)
	{
		Piece.RelToLead = Piece.Actor->GetActorTransform().GetRelativeTransform(Moored);
		Piece.Actor->GetRootComponent()->SetMobility(EComponentMobility::Movable);
	}
	const FVector SeaSide = (bSeaSideFromOwner && GetOwner()) ? Moored.GetLocation() - GetOwner()->GetActorLocation() : FVector::ZeroVector;
	SeaDir = FVector(SeaSide.X, SeaSide.Y, 0.f).GetSafeNormal();
	bShown = true;
	ApplyPose(ComputeLeadPose(GetStateAge()), VoyageState != EBoatVoyageState::Away);
}

double UCOMP_BoatVoyage::ServerNow() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return GS ? GS->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
}

float UCOMP_BoatVoyage::GetStateAge() const
{
	return FMath::Max(0.f, static_cast<float>(ServerNow() - StateStartServerTime));
}

void UCOMP_BoatVoyage::SetState(EBoatVoyageState NewState)
{
	VoyageState = NewState;
	StateStartServerTime = static_cast<float>(ServerNow());
	if (AActor* Owner = GetOwner())
	{
		Owner->ForceNetUpdate();
	}
	OnRep_Voyage();
}

void UCOMP_BoatVoyage::StartArrive()
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	if (VoyageState == EBoatVoyageState::Away || VoyageState == EBoatVoyageState::Leaving)
	{
		SetState(EBoatVoyageState::Arriving);
	}
}

void UCOMP_BoatVoyage::StartLeave()
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	if (VoyageState == EBoatVoyageState::Docked || VoyageState == EBoatVoyageState::Arriving)
	{
		SetState(EBoatVoyageState::Leaving);
	}
}

void UCOMP_BoatVoyage::OnRep_Voyage()
{
	if (LastBroadcast != VoyageState)
	{
		LastBroadcast = VoyageState;
		OnVoyageChanged.Broadcast(VoyageState);
	}
}

void UCOMP_BoatVoyage::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	const float Age = GetStateAge();
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		if (VoyageState == EBoatVoyageState::Arriving && Age >= ArriveSeconds)
		{
			SetState(EBoatVoyageState::Docked);
		}
		else if (VoyageState == EBoatVoyageState::Leaving && Age >= LeaveSeconds)
		{
			SetState(EBoatVoyageState::Away);
		}
	}
	if (Boats.Num() > 0)
	{
		ApplyPose(ComputeLeadPose(GetStateAge()), VoyageState != EBoatVoyageState::Away);
	}
}

FTransform UCOMP_BoatVoyage::ComputeLeadPose(float Age) const
{
	const FVector P = Moored.GetLocation();
	FVector Fwd = Moored.GetRotation().GetForwardVector();
	Fwd = FVector(Fwd.X, Fwd.Y, 0.f).GetSafeNormal();
	const FVector SeaEnd = P - Fwd * TravelLength + SeaDir * OutwardOffset;
	const float MooredYaw = Moored.Rotator().Yaw;

	FVector Pos = P;
	float Yaw = MooredYaw;
	if (VoyageState == EBoatVoyageState::Arriving)
	{
		// Slows down as it comes in, ends on the moored heading
		const float T = FMath::Clamp(Age / FMath::Max(1.f, ArriveSeconds), 0.f, 1.f);
		const float S = 1.f - FMath::Square(1.f - T);
		const FVector Ctrl = P - Fwd * TravelLength * 0.45f;
		Pos = Bezier(SeaEnd, Ctrl, P, S);
		const FVector Tan = BezierTangent(SeaEnd, Ctrl, P, FMath::Max(S, 0.001f));
		Yaw = Tan.IsNearlyZero() ? MooredYaw : Tan.Rotation().Yaw;
	}
	else if (VoyageState == EBoatVoyageState::Leaving)
	{
		// Pushes off to the sea side while turning around, then speeds away
		const float T = FMath::Clamp(Age / FMath::Max(1.f, LeaveSeconds), 0.f, 1.f);
		const float S = T * T;
		const FVector Ctrl = P + SeaDir * OutwardOffset * 0.8f - Fwd * TravelLength * 0.15f;
		Pos = Bezier(P, Ctrl, SeaEnd, S);
		const FVector Tan = BezierTangent(P, Ctrl, SeaEnd, FMath::Max(S, 0.001f));
		const float PathYaw = Tan.IsNearlyZero() ? MooredYaw : Tan.Rotation().Yaw;
		const float Blend = FMath::SmoothStep(0.f, 0.45f, T);
		Yaw = MooredYaw + FMath::FindDeltaAngleDegrees(MooredYaw, PathYaw) * Blend;
	}
	else if (VoyageState == EBoatVoyageState::Away)
	{
		Pos = SeaEnd;
	}

	FRotator Rot(Moored.Rotator().Pitch, Yaw, Moored.Rotator().Roll);
	// Light wave bob, visual only
	const UWorld* World = GetWorld();
	if (World && World->GetNetMode() != NM_DedicatedServer && BobPeriod > 0.f)
	{
		const float W = 2.f * PI * World->GetTimeSeconds() / BobPeriod;
		Pos.Z += FMath::Sin(W) * BobHeight;
		Rot.Roll += FMath::Sin(W * 0.83f + 1.1f) * BobRollDegrees;
		Rot.Pitch += FMath::Sin(W * 0.61f + 0.4f) * BobRollDegrees * 0.5f;
	}
	return FTransform(Rot, Pos, Moored.GetScale3D());
}

void UCOMP_BoatVoyage::ApplyPose(const FTransform& Lead, bool bShow)
{
	for (const FBoatPiece& Piece : Boats)
	{
		AActor* A = Piece.Actor.Get();
		if (!A)
		{
			continue;
		}
		if (bShow)
		{
			const FTransform World = Piece.RelToLead * Lead;
			A->SetActorLocationAndRotation(World.GetLocation(), World.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
		}
		if (bShow != bShown)
		{
			A->SetActorHiddenInGame(!bShow);
			A->SetActorEnableCollision(bShow);
		}
	}
	bShown = bShow;
}

FVector UCOMP_BoatVoyage::GetBoatLocation() const
{
	return Boats.Num() > 0 && Boats[0].Actor.IsValid() ? Boats[0].Actor->GetActorLocation() : FVector::ZeroVector;
}

bool UCOMP_BoatVoyage::IsBoatShown() const
{
	return Boats.Num() > 0 && Boats[0].Actor.IsValid() && !Boats[0].Actor->IsHidden();
}

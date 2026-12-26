#include "Environment/IslandSafety.h"

#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Cave/CaveEntrancePortalActor.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/OpenSeaShark.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/CH_Prisoner.h"
#include "UObject/UObjectIterator.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/DailyLabyrinthMine.h"
#include "WorkStations/TunnelMine.h"

DEFINE_LOG_CATEGORY_STATIC(LogIslandSafety, Log, All);

namespace IslandLocal
{
	/** Over the middle of a body: what is lower than this is not over his head but at his feet */
	constexpr double Chest = 20.0;

	bool Named(const UStaticMesh* Mesh, const TArray<FString>& Names)
	{
		const FString Name = Mesh ? Mesh->GetName() : FString();
		return Names.ContainsByPredicate([&Name](const FString& Start) { return !Start.IsEmpty() && Name.StartsWith(Start); });
	}

	/** How many surfaces of this ground the line goes through. It sees them from their front only, like a falling body */
	int32 Surfaces(UPrimitiveComponent& Ground, FVector From, const FVector& To)
	{
		const FVector Way = (To - From).GetSafeNormal();
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(IslandGround), true);
		FHitResult Hit;
		int32 Num = 0;
		while (Num < 16 && FVector::DotProduct(To - From, Way) > 0.0 && Ground.LineTraceComponent(Hit, From, To, Params))
		{
			++Num;
			From = Hit.ImpactPoint + Way * 1.5;
		}
		return Num;
	}

	bool IsAround(const AActor* Mine, const FVector& At)
	{
		return Mine && Mine->GetComponentsBoundingBox(true).ExpandBy(200.0).IsInside(At);
	}
}

const FIslandSafetyRow& FIslandSafetyRow::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	static bool bTried = false;
	if (!Kept.IsValid() && !bTried)
	{
		UDataTable* Loaded = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_IslandSafety.DT_IslandSafety"));
		bTried = Loaded == nullptr; // a missing table is not looked for again
		if (Loaded)
		{
			Loaded->AddToRoot();
		}
		Kept = Loaded;
	}
	const UDataTable* Table = Kept.Get();
	const FIslandSafetyRow* Found = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FIslandSafetyRow>(TEXT("Default"), TEXT("IslandSafety"), false) : nullptr;
	static const FIslandSafetyRow Built;
	return Found ? *Found : Built;
}

double FRYShore::Distance(const FVector2D& From, FVector2D* OutNearest) const
{
	const FVector2f At(From);
	float Best = TNumericLimits<float>::Max();
	const FVector2f* Nearest = nullptr;
	for (const FVector2f& Point : Points)
	{
		if (const float Square = FVector2f::DistSquared(Point, At); Square < Best)
		{
			Best = Square;
			Nearest = &Point;
		}
	}
	if (!Nearest)
	{
		return -1.0;
	}
	if (OutNearest)
	{
		*OutNearest = FVector2D(*Nearest);
	}
	return FMath::Max(0.0, static_cast<double>(FMath::Sqrt(Best)) - Step * 0.5); // a point stands for the ground round it
}

URYIslandSafety* URYIslandSafety::Get(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	return World ? World->GetSubsystem<URYIslandSafety>() : nullptr;
}

bool URYIslandSafety::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

void URYIslandSafety::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	LaySeabed(InWorld);
}

void URYIslandSafety::LaySeabed(UWorld& World)
{
	const FIslandSafetyRow& Rules = FIslandSafetyRow::Get();
	bool bIslands = false; // a trial map has no sea floor to finish
	for (TActorIterator<AStaticMeshActor> It(&World); It && !bIslands; ++It)
	{
		bIslands = It->GetStaticMeshComponent() && IslandLocal::Named(It->GetStaticMeshComponent()->GetStaticMesh(), Rules.Ground);
	}
	for (int32 i = 0; bIslands && i < Rules.Seabed.Num(); ++i)
	{
		UStaticMesh* Mesh = Rules.Seabed[i].LoadSynchronous();
		if (!Mesh)
		{
			UE_LOG(LogIslandSafety, Warning, TEXT("G-169: no sea floor %s"), *Rules.Seabed[i].ToString());
			continue;
		}
		FActorSpawnParameters Params;
		Params.Name = FName(TEXT("IslandSeabed"), i + 1);
		Params.NameMode = FActorSpawnParameters::ESpawnActorNameMode::Requested;
		Params.ObjectFlags |= RF_Transient;
		Params.CustomPreSpawnInitialization = [Mesh](AActor* Bed)
		{
			// The same name on every machine: the server tells a guest what he stands on
			UStaticMeshComponent* Body = CastChecked<AStaticMeshActor>(Bed)->GetStaticMeshComponent();
			Bed->SetNetAddressable();
			Body->SetNetAddressable();
			Body->SetStaticMesh(Mesh); // now, while it is not registered: it does not move
			Body->SetCastShadow(false);
		};
		World.SpawnActor<AStaticMeshActor>(Params);
	}
}

TStatId URYIslandSafety::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(URYIslandSafety, STATGROUP_Tickables);
}

void URYIslandSafety::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	Wait += DeltaTime;
	const FIslandSafetyRow& Rules = FIslandSafetyRow::Get();
	if (Wait < Rules.CheckEvery || GetWorld()->GetNetMode() == NM_Client || !GetWorld()->HasBegunPlay())
	{
		return;
	}
	Wait = 0.f;
	if (!bSurveyed)
	{
		bSurveyed = Survey();
	}
	else if (!Ground.IsEmpty())
	{
		Check();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The ground and the shore

bool URYIslandSafety::Survey()
{
	const FIslandSafetyRow& Rules = FIslandSafetyRow::Get();
	TArray<UStaticMeshComponent*> Shores;
	Ground.Reset();
	Rooms.Reset();
	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
	{
		UStaticMeshComponent* Body = It->GetStaticMeshComponent();
		const UStaticMesh* Mesh = Body ? Body->GetStaticMesh().Get() : nullptr;
		if (IslandLocal::Named(Mesh, Rules.Rooms))
		{
			Rooms.Add(Body);
			continue;
		}
		const bool bGround = IslandLocal::Named(Mesh, Rules.Ground);
		if (!bGround && !IslandLocal::Named(Mesh, Rules.Piers))
		{
			continue;
		}
#if WITH_EDITOR
		if (Mesh->IsCompiling())
		{
			return false; // in the editor a mesh may still be built: it has no collision until then
		}
#endif
		if (bGround)
		{
			Ground.Add(Body);
		}
		Shores.Add(Body);
	}

	Shore.Points.Reset();
	Shore.Step = FMath::Max(50.f, Rules.ShoreStep);
	const double Least = USeaWaterLibrary::GetSeaLevelZ(this) - Rules.StandingDepth;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(IslandShore), true);
	for (UStaticMeshComponent* Body : Shores)
	{
		const FBox Box = Body->Bounds.GetBox();
		const FVector Size = Box.GetSize();
		const int32 Long = FMath::Max(1, FMath::CeilToInt32(Size.X / Shore.Step)), Wide = FMath::Max(1, FMath::CeilToInt32(Size.Y / Shore.Step));
		for (int32 i = 0; i < Long * Wide && Box.Max.Z > Least; ++i)
		{
			const FVector At(Box.Min.X + Size.X * ((i % Long) + 0.5) / Long, Box.Min.Y + Size.Y * ((i / Long) + 0.5) / Wide, Box.Max.Z + 50.0);
			FHitResult Hit;
			if (Body->LineTraceComponent(Hit, At, FVector(At.X, At.Y, Least), Params))
			{
				Shore.Points.Add(FVector2f(At.X, At.Y));
			}
		}
	}
	if (!Ground.IsEmpty())
	{
		UE_LOG(LogIslandSafety, Log, TEXT("G-169: %d pieces of ground, %d points of shore"), Ground.Num(), Shore.Points.Num());
	}
	return true;
}

double URYIslandSafety::ShoreDistance(const FVector& At, FVector2D& OutNearest) const
{
	double Best = Shore.Distance(FVector2D(At), &OutNearest);
	if (Best <= 0.0)
	{
		return Best;
	}
	// A ship is as good as a shore: people swim round the moored ones, and one that sails past may be boarded
	for (TObjectIterator<UCOMP_BoatVoyage> It; It; ++It)
	{
		const AStaticMeshActor* Hull = !It->IsTemplate() && It->GetWorld() == GetWorld() && It->IsBoatShown() ? Cast<AStaticMeshActor>(It->GetLeadBoatActor()) : nullptr;
		const UStaticMesh* Mesh = Hull && Hull->GetStaticMeshComponent() ? Hull->GetStaticMeshComponent()->GetStaticMesh().Get() : nullptr;
		if (!Mesh)
		{
			continue;
		}
		const FTransform& Place = Hull->GetActorTransform();
		FVector On = Mesh->GetBoundingBox().GetClosestPointTo(Place.InverseTransformPosition(FVector(At.X, At.Y, Place.GetLocation().Z)));
		On = Place.TransformPosition(On);
		if (const double Far = FVector::Dist2D(On, At); Far < Best)
		{
			Best = Far;
			OutNearest = FVector2D(On);
		}
	}
	return Best;
}

float URYIslandSafety::GetShoreDistance(const FVector& At) const
{
	FVector2D Nearest;
	return static_cast<float>(ShoreDistance(At, Nearest));
}

// ---------------------------------------------------------------------------------------------------------------------
// Below the island

bool URYIslandSafety::IsGround(const UPrimitiveComponent* What) const
{
	return What && Ground.ContainsByPredicate([What](const TWeakObjectPtr<UPrimitiveComponent>& Kept) { return Kept.Get() == What; });
}

FIslandPlace URYIslandSafety::Look(const FVector& At) const
{
	FIslandPlace Place;
	Place.Z = At.Z;
	const FVector Chest = At + FVector(0.0, 0.0, IslandLocal::Chest);
	for (const TWeakObjectPtr<UPrimitiveComponent>& Kept : Ground)
	{
		UPrimitiveComponent* Shell = Kept.Get();
		if (!Shell)
		{
			continue;
		}
		const FBox Box = Shell->Bounds.GetBox();
		if (Chest.Z > Box.Max.Z || At.X < Box.Min.X || At.X > Box.Max.X || At.Y < Box.Min.Y || At.Y > Box.Max.Y)
		{
			continue;
		}
		const FVector Sky(At.X, At.Y, Box.Max.Z + 50.0);
		const int32 Up = IslandLocal::Surfaces(*Shell, Sky, Chest); // on open ground none: that one line is all it costs
		const int32 Down = Up > 0 ? IslandLocal::Surfaces(*Shell, Chest, Sky) : 0;
		if (Up - Down > Place.LooksUp - Place.LooksDown)
		{
			Place.LooksUp = Up;
			Place.LooksDown = Down;
		}
	}
	if (Place.LooksUp > Place.LooksDown)
	{
		const UWorld* World = GetWorld();
		const ADailyCave* Daily = ADailyCave::Get(World);
		Place.bInDailyMine = (Daily && Daily->IsInCave(At, false)) || IslandLocal::IsAround(ATunnelMine::Get(World), At)
			|| IslandLocal::IsAround(ADailyLabyrinthMine::Get(World), At);
		Place.bInRoom = Rooms.ContainsByPredicate([&At](const TWeakObjectPtr<UPrimitiveComponent>& Room) { return Room.IsValid() && Room->Bounds.GetBox().IsInside(At); });
		for (TActorIterator<ACaveEntrancePortalActor> It(World); It && !Place.bInPortalMine; ++It)
		{
			Place.bInPortalMine = It->IsInsideCaveZone(At);
		}
	}
	return Place;
}

bool URYIslandSafety::IsBelowIsland(const FVector& At) const
{
	return Look(At).IsBelow(FIslandSafetyRow::Get());
}

bool URYIslandSafety::MovesByHimself(const ACH_Prisoner& Who)
{
	return Who.GetController() && Who.GetCharacterMovement() && !Who.IsSeated() && !Who.IsAdminFlying() && !Who.GetAttachParentActor();
}

bool URYIslandSafety::GetLastPlace(const ACH_Prisoner* Who, FVector& OutFeet) const
{
	const FWatched* Watch = Watched.Find(const_cast<ACH_Prisoner*>(Who));
	if (!Watch || !Watch->bHasPlace)
	{
		return false;
	}
	OutFeet = Watch->Place;
	return true;
}

void URYIslandSafety::Check()
{
	const FIslandSafetyRow& Rules = FIslandSafetyRow::Get();
	for (auto It = Watched.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner& Who = **It;
		if (!MovesByHimself(Who))
		{
			continue; // in a seat, carried, or an admin who flies: he is where somebody else wants him
		}
		FWatched& Watch = Watched.FindOrAdd(&Who);
		const FVector At = Who.GetActorLocation();
		if (Look(At).IsBelow(Rules))
		{
			PutBack(Who, Watch);
			continue;
		}
		const UCharacterMovementComponent* Move = Who.GetCharacterMovement();
		if (Move->IsMovingOnGround())
		{
			const UPrimitiveComponent* Floor = Move->CurrentFloor.HitResult.GetComponent();
			const FVector Feet = At - FVector(0.0, 0.0, Who.GetSimpleCollisionHalfHeight());
			// Nothing that sails, drives or sinks away under him
			if (Floor && Floor->Mobility != EComponentMobility::Movable && !USeaWaterLibrary::IsPointInWater(this, Feet + FVector(0.0, 0.0, 6.0)))
			{
				Watch.Place = Feet;
				Watch.bHasPlace = true;
			}
		}
		else if (Move->IsSwimming())
		{
			FVector2D Nearest;
			AOpenSeaShark::ComeUp(Who, ShoreDistance(At, Nearest), Nearest);
		}
	}
}

EIslandWayBack URYIslandSafety::ChooseWayBack(const FIslandSafetyRow& Rules, int32 Falls, bool bHasPlace, double PlaceAway)
{
	if (Falls >= 3)
	{
		return EIslandWayBack::Dorm;
	}
	return Falls <= 1 && bHasPlace && PlaceAway <= Rules.BackRange ? EIslandWayBack::LastPlace : EIslandWayBack::NearestGround;
}

bool URYIslandSafety::HasRoom(const ACH_Prisoner& Who, const FVector& Feet) const
{
	const UCapsuleComponent* Body = Who.GetCapsuleComponent();
	const float Half = Body->GetScaledCapsuleHalfHeight();
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(IslandRoom), false, &Who);
	return !GetWorld()->OverlapBlockingTestByChannel(Feet + FVector(0.0, 0.0, Half + 2.0), FQuat::Identity, ECC_Pawn,
		FCollisionShape::MakeCapsule(Body->GetScaledCapsuleRadius() - 1.f, Half - 1.f), Params);
}

bool URYIslandSafety::FindGroundNear(const FVector& At, FVector& OutFeet, double From) const
{
	constexpr float Radius = 34.f, Half = 88.f;
	constexpr double Ring = 150.0;
	const FIslandSafetyRow& Rules = FIslandSafetyRow::Get();
	const double Sea = USeaWaterLibrary::GetSeaLevelZ(this);
	double Sky = Sea;
	for (const TWeakObjectPtr<UPrimitiveComponent>& Kept : Ground)
	{
		Sky = Kept.IsValid() ? FMath::Max(Sky, Kept->Bounds.GetBox().Max.Z) : Sky;
	}
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(IslandGroundNear), false);
	for (double Far = From; Far <= Rules.SearchRange; Far += Ring)
	{
		const int32 Num = FMath::Clamp(FMath::CeilToInt32(Far * UE_DOUBLE_TWO_PI / 250.0), 1, 48);
		for (int32 i = 0; i < Num; ++i)
		{
			const FVector2D Spot = FVector2D(At) + FVector2D(FMath::Cos(UE_DOUBLE_TWO_PI * i / Num), FMath::Sin(UE_DOUBLE_TWO_PI * i / Num)) * Far;
			FHitResult Hit;
			// Straight down from the sky: no roof, no tree and no rock over it, and nothing between him and the ground
			if (GetWorld()->SweepSingleByChannel(Hit, FVector(Spot, Sky + 400.0), FVector(Spot, Sea), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(Radius, Half), Params)
				&& !Hit.bStartPenetrating && Hit.ImpactNormal.Z > 0.78 && IsGround(Hit.GetComponent()))
			{
				OutFeet = Hit.Location - FVector(0.0, 0.0, Half - 2.0);
				return true;
			}
		}
	}
	return false;
}

void URYIslandSafety::PutBack(ACH_Prisoner& Who, FWatched& Watch)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector From = Who.GetActorLocation();
	Watch.Falls = Now - Watch.FellAt < FIslandSafetyRow::Get().AgainSeconds ? Watch.Falls + 1 : 1;
	Watch.FellAt = Now;
	++TimesPutBack;

	EIslandWayBack Way = ChooseWayBack(FIslandSafetyRow::Get(), Watch.Falls, Watch.bHasPlace && HasRoom(Who, Watch.Place), FVector::Dist(Watch.Place, From));
	FVector Feet = Watch.Place;
	if (Way == EIslandWayBack::NearestGround && !FindGroundNear(From, Feet))
	{
		Way = EIslandWayBack::Dorm;
	}
	if (Way == EIslandWayBack::Dorm)
	{
		Who.WakeUpInDorm();
	}
	else
	{
		Who.GetCharacterMovement()->StopMovementImmediately();
		Who.TeleportTo(Feet + FVector(0.0, 0.0, Who.GetSimpleCollisionHalfHeight() + 2.0), Who.GetActorRotation(), false, true);
	}
	UE_LOG(LogIslandSafety, Warning, TEXT("G-169: %s was below the island at %s, put back to %s (%s, %d. time)"), *Who.GetName(), *From.ToCompactString(),
		*Who.GetActorLocation().ToCompactString(), Way == EIslandWayBack::LastPlace ? TEXT("his last place") : Way == EIslandWayBack::Dorm ? TEXT("the dorm") : TEXT("the nearest ground"), Watch.Falls);
}

#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/RYLookTypes.h"
#include "Engine/DataTable.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Animation/SkeletalMeshActor.h"
#include "Engine/Light.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "AI_And_Events/BoatRouteActor.h"
#include "Components/CapsuleComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/CashPickupActor.h"
#include "Player/CH_Prisoner.h"
#include "Components/SplineComponent.h"
#include "Environment/SeaWaterVolume.h"
#include "WorkStations/CaveOddity.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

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

	static ConstructorHelpers::FObjectFinder<UStaticMesh> PlaneFinder(TEXT("/Engine/BasicShapes/Plane.Plane"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> FoamFinder(TEXT("/Game/Art/Ships/Shared/M_BoatFoam.M_BoatFoam"));
	WakeMesh = PlaneFinder.Object;
	WakeMaterial = FoamFinder.Object;
	static ConstructorHelpers::FObjectFinder<UDataTable> FitsFinder(TEXT("/Game/Data/DT_ShipFits.DT_ShipFits"));
	ShipFitsTable = FitsFinder.Object;
}

void UCOMP_BoatVoyage::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_BoatVoyage, VoyageState);
	DOREPLIFETIME(UCOMP_BoatVoyage, BerthIndex);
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

TMap<TWeakObjectPtr<AActor>, FTransform> UCOMP_BoatVoyage::MapPoses;

FVector UCOMP_BoatVoyage::MapLocation(const AActor* Actor)
{
	const FTransform* Pose = MapPoses.Find(const_cast<AActor*>(Actor));
	return Pose ? Pose->GetLocation() : Actor->GetActorLocation();
}

void UCOMP_BoatVoyage::RestoreMapPose(AActor* Actor)
{
	if (const FTransform* Pose = MapPoses.Find(Actor))
	{
		Actor->SetActorTransform(*Pose);
	}
	else
	{
		MapPoses.Add(Actor, Actor->GetActorTransform());
	}
}

void UCOMP_BoatVoyage::AddRidersOfClass(const TArray<UClass*>& Classes, float Radius)
{
	if (Boats.Num() == 0 || !GetWorld())
	{
		return;
	}
	const FVector Center = MapMooring.GetLocation();
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		const bool bClass = Classes.ContainsByPredicate([&It](const UClass* C) { return C && It->IsA(C); });
		if (bClass && It->GetRootComponent() && FVector::Dist2D(MapLocation(*It), Center) <= Radius
			&& !Boats.ContainsByPredicate([&It](const FBoatPiece& P) { return P.Actor.Get() == *It; }))
		{
			FBoatPiece& Piece = Boats.AddDefaulted_GetRef();
			Piece.Actor = *It;
		}
	}
	FinishBoatSetup(!SeaDir.IsNearlyZero());
}

void UCOMP_BoatVoyage::AddDeckRiders()
{
	// F5-12: what stands on the hull (deck lanterns, the club's dancer, bartender and lights) sails with it. Every
	// machine finds the same map actors: small static meshes, skeletal meshes and lights whose place is over the
	// lead hull's mesh box.
	const AStaticMeshActor* Lead = Cast<AStaticMeshActor>(Boats[0].Actor.Get());
	const UStaticMesh* LeadMesh = Lead && Lead->GetStaticMeshComponent() ? Lead->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
	if (!LeadMesh || !GetWorld())
	{
		return;
	}
	const FBox Local = LeadMesh->GetBoundingBox();
	const FVector HullExtent = Local.GetExtent() * Moored.GetScale3D().GetAbs();
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		AActor* A = *It;
		if (!A->GetRootComponent() || !(A->IsA<AStaticMeshActor>() || A->IsA<ASkeletalMeshActor>() || A->IsA<ALight>()))
		{
			continue;
		}
		if (Boats.ContainsByPredicate([A](const FBoatPiece& P) { return P.Actor.Get() == A; }))
		{
			continue;
		}
		const FVector L = Moored.InverseTransformPosition(MapLocation(A));
		const bool bOver = L.X >= Local.Min.X - 60.f && L.X <= Local.Max.X + 60.f && L.Y >= Local.Min.Y - 60.f && L.Y <= Local.Max.Y + 60.f
			&& L.Z >= Local.Min.Z - 100.f && L.Z <= Local.Max.Z + 800.f;
		if (!bOver)
		{
			continue;
		}
		// only things smaller than the hull (never a pier or the sea under it)
		const FVector Ext = A->GetComponentsBoundingBox(true).GetExtent();
		if (!A->IsA<ALight>() && (Ext.X > HullExtent.GetMax() || Ext.Y > HullExtent.GetMax()))
		{
			continue;
		}
		FBoatPiece& Piece = Boats.AddDefaulted_GetRef();
		Piece.Actor = A;
		RestoreMapPose(A);
	}
}

void UCOMP_BoatVoyage::FinishBoatSetup(bool bSeaSideFromOwner)
{
	if (Boats.Num() == 0)
	{
		return;
	}
	for (auto It = MapPoses.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent(); // from a map that is gone
		}
	}
	// Measure from where the pieces stand on the map (a second call comes after they may have moved)
	for (FBoatPiece& Piece : Boats)
	{
		if (AActor* A = Piece.Actor.Get())
		{
			RestoreMapPose(A);
		}
	}
	// The biggest piece leads (the hull); the rest keep their place relative to it
	Boats.Sort([](const FBoatPiece& A, const FBoatPiece& B)
	{
		// F5-12: non-colliding parts count too (the club's hull has no collision, its gangplank has)
		return A.Actor->GetComponentsBoundingBox(true).GetVolume() > B.Actor->GetComponentsBoundingBox(true).GetVolume();
	});
	MapMooring = Boats[0].Actor->GetActorTransform();
	Moored = MapMooring;
	AddDeckRiders();
	for (FBoatPiece& Piece : Boats)
	{
		Piece.RelToLead = Piece.Actor->GetActorTransform().GetRelativeTransform(Moored);
		Piece.Actor->GetRootComponent()->SetMobility(EComponentMobility::Movable);
	}
	const FVector SeaSide = (bSeaSideFromOwner && GetOwner()) ? Moored.GetLocation() - GetOwner()->GetActorLocation() : FVector::ZeroVector;
	SeaDir = FVector(SeaSide.X, SeaSide.Y, 0.f).GetSafeNormal();

	const AStaticMeshActor* LeadSMA = Cast<AStaticMeshActor>(Boats[0].Actor.Get());
	const UStaticMesh* LeadMesh = LeadSMA && LeadSMA->GetStaticMeshComponent() ? LeadSMA->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
	if (LeadMesh)
	{
		const FVector Ext = LeadMesh->GetBoundingBox().GetExtent() * Moored.GetScale3D().GetAbs();
		HullHalfLength = FMath::Max(Ext.X, Ext.Y);
		HullHalfWidth = FMath::Min(Ext.X, Ext.Y);
	}
	WaterZ = USeaWaterLibrary::GetSeaLevelZ(this);
	ResolveMooring();
	const bool bShow = VoyageState != EBoatVoyageState::Away;
	bShown = !bShow; // so that every piece, new or not, gets the right visibility now
	bSettled = false;
	ApplyPose(ComputeLeadPose(GetStateAge()), bShow);
	UpdateGangplank();
}

void UCOMP_BoatVoyage::ResolveMooring()
{
	if (Boats.Num() == 0)
	{
		return;
	}
	Moored = MapMooring;
	if (const ABoatRouteActor* Berth = ABoatRouteActor::FindBerth(GetWorld(), BerthIndex))
	{
		Route = const_cast<ABoatRouteActor*>(Berth);
		SeaDir = Berth->GetSeaSide();
		FVector At = Berth->GetActorLocation() + SeaDir * BerthGap;
		At.Z = MapMooring.GetLocation().Z;
		Moored.SetLocation(At);
		Moored.SetRotation(FRotator(MapMooring.Rotator().Pitch, Berth->GetActorRotation().Yaw, MapMooring.Rotator().Roll).Quaternion());
		return;
	}
	// F5-12: a route placed on the map for this hull
	const AStaticMeshActor* Lead = Cast<AStaticMeshActor>(Boats[0].Actor.Get());
	const UStaticMesh* LeadMesh = Lead && Lead->GetStaticMeshComponent() ? Lead->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
	Route = ABoatRouteActor::FindFor(GetWorld(), LeadMesh ? LeadMesh->GetFName() : NAME_None, Moored.GetLocation(), 600.f);
}

void UCOMP_BoatVoyage::SetBerth(int32 NewBerth)
{
	if (GetOwner() && GetOwner()->HasAuthority() && BerthIndex != NewBerth)
	{
		BerthIndex = NewBerth;
		GetOwner()->ForceNetUpdate();
		OnRep_Berth();
	}
}

void UCOMP_BoatVoyage::OnRep_Berth()
{
	ResolveMooring();
	bSettled = false;
	UpdateGangplank();
}

void UCOMP_BoatVoyage::AddPassenger(AActor* Passenger, const FTransform& PlaceOnHull)
{
	if (!Passenger || Boats.Num() == 0)
	{
		return;
	}
	FPassenger* Entry = Passengers.FindByPredicate([Passenger](const FPassenger& P) { return P.Actor.Get() == Passenger; });
	if (!Entry)
	{
		Entry = &Passengers.AddDefaulted_GetRef();
		Entry->Actor = Passenger;
	}
	Entry->OnHull = PlaceOnHull;
	const bool bShow = VoyageState != EBoatVoyageState::Away;
	bShown = !bShow;
	ApplyPose(ComputeLeadPose(GetStateAge()), bShow);
}

void UCOMP_BoatVoyage::SetBoarding(UStaticMesh* Mesh, UStaticMesh* LeftMesh)
{
	AActor* Hull = GetLeadBoatActor();
	if (!Mesh || !Hull || !Hull->GetRootComponent())
	{
		return;
	}
	if (Gangplank && Gangplank->GetOwner() != Hull)
	{
		Gangplank->DestroyComponent();
		Gangplank = nullptr;
	}
	if (!Gangplank)
	{
		// It belongs to the hull (an [E] trace that hits it must not find the trader) and has the same name on every machine,
		// so a prisoner who walks on it keeps his footing over the network
		Gangplank = NewObject<UStaticMeshComponent>(Hull, TEXT("G09_Gangplank"));
		Gangplank->SetNetAddressable();
		Gangplank->SetMobility(EComponentMobility::Movable);
		Gangplank->SetupAttachment(Hull->GetRootComponent());
		Gangplank->SetCollisionProfileName(TEXT("BlockAll"));
		Gangplank->SetCullDistance(15000.f);
		Gangplank->RegisterComponent();
	}
	BoardingRight = Mesh;
	BoardingLeft = LeftMesh;
	Gangplank->SetStaticMesh(Mesh);
	UpdateGangplank();
}

const FRYShipFitRow* UCOMP_BoatVoyage::FitOut(FName Ship)
{
	const FRYShipFitRow* Fit = ShipFitsTable ? ShipFitsTable->FindRow<FRYShipFitRow>(Ship, TEXT("FitOut"), false) : nullptr;
	AStaticMeshActor* Hull = Cast<AStaticMeshActor>(GetLeadBoatActor());
	if (!Fit || !Hull || !Hull->GetStaticMeshComponent())
	{
		return nullptr;
	}
	ShoreSpot = Fit->ShoreSpot;
	if (!Fit->MooringShift.IsZero())
	{
		MapMooring.SetLocation(MapLocation(Hull) + MapMooring.GetRotation().RotateVector(Fit->MooringShift));
		Moored.SetLocation(MapMooring.GetLocation());
		bSettled = false;
	}
	UStaticMeshComponent* HullMesh = Hull->GetStaticMeshComponent();
	for (const FBoatPiece& Piece : Boats)
	{
		const AStaticMeshActor* Own = Cast<AStaticMeshActor>(Piece.Actor.Get());
		UStaticMeshComponent* C = Own && !IsPlankPiece(Own) ? Own->GetStaticMeshComponent() : nullptr;
		if (C && C->GetStaticMesh() && C->GetStaticMesh()->GetName().StartsWith(TEXT("SM_Boat_")))
		{
			C->EmptyOverrideMaterials(); // the map's were for the old model's slots
			C->SetCollisionProfileName(TEXT("BlockAll")); // the club's old hull had none on the map
			C->SetCastShadow(true);
			C->bCastShadowAsTwoSided = true; // G-169: walls and roofs are thin shells, the light came in from behind
			C->MarkRenderStateDirty();
		}
	}

	for (int32 i = 0; i < Fit->Parts.Num(); ++i)
	{
		const FRYShipPart& Part = Fit->Parts[i];
		const FName Name(*FString::Printf(TEXT("G50_Part%d"), i));
		if (!Part.Mesh || FindObjectFast<UStaticMeshComponent>(Hull, Name))
		{
			continue; // already fitted out
		}
		// Like the gangplank: it belongs to the hull and has the same name on every machine, so whoever walks on it keeps
		// his footing over the network, and it is hidden with the hull
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Hull, Name);
		C->SetNetAddressable();
		C->SetMobility(EComponentMobility::Movable);
		C->SetupAttachment(HullMesh);
		C->SetStaticMesh(Part.Mesh);
		C->SetCollisionProfileName(Part.bCollision ? TEXT("BlockAll") : TEXT("NoCollision"));
		C->SetCanEverAffectNavigation(false);
		C->SetCullDistance(Part.CullDistance);
		C->bCastShadowAsTwoSided = true;
		C->RegisterComponent();
	}
	if (GetNetMode() != NM_DedicatedServer)
	{
		for (int32 i = 0; i < Fit->Lights.Num(); ++i)
		{
			const FRYShipLight& Lamp = Fit->Lights[i];
			const FName Name(*FString::Printf(TEXT("G50_Lamp%d"), i));
			if (FindObjectFast<UPointLightComponent>(Hull, Name))
			{
				continue;
			}
			USpotLightComponent* Spot = Lamp.Cone > 0.f ? NewObject<USpotLightComponent>(Hull, Name) : nullptr;
			UPointLightComponent* L = Spot ? Spot : NewObject<UPointLightComponent>(Hull, Name);
			L->SetMobility(EComponentMobility::Movable);
			L->SetupAttachment(HullMesh);
			L->SetRelativeLocation(Lamp.At);
			if (Spot)
			{
				Spot->SetRelativeRotation(Lamp.Aim);
				Spot->SetOuterConeAngle(Lamp.Cone);
				Spot->SetInnerConeAngle(Lamp.Cone * 0.85f);
			}
			L->SetIntensityUnits(ELightUnits::Lumens);
			L->SetIntensity(Lamp.Lumens);
			L->SetAttenuationRadius(Lamp.Radius);
			L->SetLightColor(Lamp.Color);
			L->SetSpecularScale(Lamp.SpecularScale);
			L->SetCastShadows(false); // CheckShadowLamps turns it on for whoever is near
			L->MaxDrawDistance = FMath::Clamp(Lamp.Radius * 12.f, 3000.f, 7000.f); // a small lamp is seen less far
			L->MaxDistanceFadeRange = 1200.f;
			L->RegisterComponent();
			if (Lamp.bCastShadows)
			{
				ShadowLamps.Add(L);
			}
		}
		if (ShadowLamps.Num() > 0 && GetWorld() && !ShadowLampTimer.IsValid())
		{
			GetWorld()->GetTimerManager().SetTimer(ShadowLampTimer, this, &UCOMP_BoatVoyage::CheckShadowLamps, 0.5f, true);
		}
	}

	// what the map had on the old deck
	for (const FBoatPiece& Piece : Boats)
	{
		AActor* A = Piece.Actor.Get();
		if (!A || A == Hull)
		{
			continue;
		}
		const AStaticMeshActor* Static = Cast<AStaticMeshActor>(A);
		const ASkeletalMeshActor* Skeletal = Cast<ASkeletalMeshActor>(A);
		const UObject* Mesh = Static && Static->GetStaticMeshComponent() ? static_cast<const UObject*>(Static->GetStaticMeshComponent()->GetStaticMesh())
			: Skeletal && Skeletal->GetSkeletalMeshComponent() ? static_cast<const UObject*>(Skeletal->GetSkeletalMeshComponent()->GetSkeletalMeshAsset()) : nullptr;
		const FName Key = A->IsA<ALight>() ? FName(TEXT("Light")) : Mesh ? Mesh->GetFName() : FName();
		if (!Key.IsNone() && Fit->HiddenRiders.Contains(Key))
		{
			// on the component: the actor itself is shown and hidden with the ship
			A->GetRootComponent()->SetVisibility(false, true);
			if (UPrimitiveComponent* Prim = Cast<UPrimitiveComponent>(A->GetRootComponent()))
			{
				Prim->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			}
		}
	}
	return Fit;
}

bool UCOMP_BoatVoyage::WantsLampShadow(bool bHasShadow, double Distance)
{
	return Distance < (bHasShadow ? 1800.0 : 1500.0); // a little more on the way out, so it does not flicker at the border
}

void UCOMP_BoatVoyage::CheckShadowLamps()
{
	const APlayerController* PC = GEngine ? GEngine->GetFirstLocalPlayerController(GetWorld()) : nullptr;
	if (!PC || !PC->PlayerCameraManager)
	{
		return;
	}
	const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
	for (const TWeakObjectPtr<UPointLightComponent>& Entry : ShadowLamps)
	{
		if (UPointLightComponent* L = Entry.Get())
		{
			const bool bHasShadow = L->CastShadows;
			const bool bWanted = WantsLampShadow(bHasShadow, FVector::Dist(Eye, L->GetComponentLocation()));
			if (bWanted != bHasShadow)
			{
				L->SetCastShadows(bWanted);
			}
		}
	}
}

bool UCOMP_BoatVoyage::IsPlankPiece(const AActor* Piece)
{
	const AStaticMeshActor* A = Cast<AStaticMeshActor>(Piece);
	const UStaticMesh* Mesh = A && A->GetStaticMeshComponent() ? A->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
	return Mesh && Mesh->GetName().Contains(TEXT("Gangplank"));
}

void UCOMP_BoatVoyage::UpdateGangplank()
{
	const bool bOut = VoyageState == EBoatVoyageState::Docked;
	// the club and the casino ship bring their plank as a map actor of their own: pulled in under way too
	for (const FBoatPiece& Piece : Boats)
	{
		AActor* A = Piece.Actor.Get();
		if (IsPlankPiece(A))
		{
			A->SetActorHiddenInGame(!(bOut && bShown));
			A->SetActorEnableCollision(bOut && bShown);
		}
	}
	if (!Gangplank)
	{
		return;
	}
	if (const ABoatRouteActor* Berth = ABoatRouteActor::FindBerth(GetWorld(), BerthIndex))
	{
		const bool bPierOnRight = Moored.InverseTransformPosition(Berth->GetActorLocation()).Y >= 0.0;
		Gangplank->SetStaticMesh(!bPierOnRight && BoardingLeft ? BoardingLeft : BoardingRight);
		Gangplank->SetRelativeScale3D(FVector(1.f, bPierOnRight || BoardingLeft ? 1.f : -1.f, 1.f));
	}
	else
	{
		Gangplank->SetStaticMesh(BoardingRight); // no pier: the guard ship's ladder into the water
	}
	Gangplank->SetVisibility(bOut);
	Gangplank->SetCollisionEnabled(bOut ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
}

bool UCOMP_BoatVoyage::IsAboard(const AActor* Who) const
{
	const AStaticMeshActor* Hull = Cast<AStaticMeshActor>(GetLeadBoatActor());
	const UStaticMesh* Mesh = Hull && Hull->GetStaticMeshComponent() ? Hull->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
	if (!Mesh)
	{
		return true;
	}
	if (!Who || !bShown)
	{
		return false;
	}
	const FBox Box = Mesh->GetBoundingBox();
	const FVector L = Hull->GetActorTransform().InverseTransformPosition(Who->GetActorLocation());
	return L.X >= Box.Min.X && L.X <= Box.Max.X && L.Y >= Box.Min.Y && L.Y <= Box.Max.Y && L.Z >= Box.Min.Z && L.Z <= Box.Max.Z + 300.f;
}

FVector UCOMP_BoatVoyage::ShoreGround(const FVector& Offset) const
{
	FVector At = ShoreSpot + Offset;
	FHitResult Hit;
	if (GetWorld() && GetWorld()->LineTraceSingleByObjectType(Hit, At + FVector(0.f, 0.f, 400.f), At - FVector(0.f, 0.f, 400.f), FCollisionObjectQueryParams(ECC_WorldStatic)))
	{
		At.Z = Hit.ImpactPoint.Z;
	}
	return At;
}

bool UCOMP_BoatVoyage::IsStuckInHull(const ACH_Prisoner* Prisoner) const
{
	const AStaticMeshActor* Hull = Cast<AStaticMeshActor>(GetLeadBoatActor());
	const UStaticMeshComponent* Mesh = Hull ? Hull->GetStaticMeshComponent() : nullptr;
	const UCapsuleComponent* Body = Prisoner ? Prisoner->GetCapsuleComponent() : nullptr;
	if (!Mesh || !Body)
	{
		return false;
	}
	// the middle of his body: whoever only touches the side swims on, whoever stands on deck is not in it
	const FCollisionShape Middle = FCollisionShape::MakeCapsule(Body->GetScaledCapsuleRadius() * 0.3f, Body->GetScaledCapsuleHalfHeight() * 0.5f);
	return Mesh->OverlapComponent(Body->GetComponentLocation(), Body->GetComponentQuat(), Middle);
}

void UCOMP_BoatVoyage::EvacuateToPier(bool bOnlyStuck)
{
	const ABoatRouteActor* Berth = ABoatRouteActor::FindBerth(GetWorld(), BerthIndex);
	if ((!Berth && ShoreSpot.IsZero()) || Boats.Num() == 0)
	{
		return;
	}
	int32 Row = 0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* Prisoner = *It;
		if (Prisoner->IsAdminSpectating())
		{
			continue;
		}
		// on the plank, or on any piece that sails with the boat
		const UActorComponent* Floor = Cast<UActorComponent>(Prisoner->GetMovementBaseObject());
		const bool bOnPlank = Floor && (Floor == Gangplank || Boats.ContainsByPredicate([Floor](const FBoatPiece& Piece) { return Piece.Actor.Get() == Floor->GetOwner(); }));
		if (bOnlyStuck ? !IsStuckInHull(Prisoner) : !bOnPlank && !IsAboard(Prisoner))
		{
			continue;
		}
		// along the middle of the pier beside the boat, one step apart
		const float Along = ((Row % 2) ? 1.f : -1.f) * 110.f * ((Row + 1) / 2);
		++Row;
		// both boats leave at once: each one's people stand on its own half of the pier
		FVector At = Berth ? Berth->GetActorLocation() + Berth->GetActorForwardVector() * Along + Berth->GetSeaSide() * 60.f
			: ShoreGround(FVector(0.f, Along, 0.f));
		At.Z = (Berth ? Berth->StallPoint->GetComponentLocation().Z : At.Z) + Prisoner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 4.f;
		if (Prisoner->GetCharacterMovement())
		{
			Prisoner->GetCharacterMovement()->StopMovementImmediately();
		}
		const FRotator Facing(0.f, Prisoner->GetActorRotation().Yaw, 0.f);
		if (!Prisoner->TeleportTo(At, Facing))
		{
			Prisoner->SetActorLocation(At, false, nullptr, ETeleportType::TeleportPhysics);
		}
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(bOnlyStuck ? TEXT("Gemi üstüne yanaştı, sudan çıkarıldın.")
				: Berth ? TEXT("Gemi halatı çözdü, iskeleye indirildin.") : TEXT("Gemi kalkıyor, sahile bırakıldın.")), ENotifySeverity::Info);
		}
	}
}

bool UCOMP_BoatVoyage::IsTimeToLeave(float SecondsBeforeDawn)
{
	const AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	if (!IslandState || IslandState->CurrentPhase != EDayPhase::Night)
	{
		return false;
	}
	const float Left = IslandState->GetPhaseTimeRemaining() - (LeaveSeconds + SecondsBeforeDawn);
	if (Left <= 15.f && !bWarnedAboard && IsDocked())
	{
		bWarnedAboard = true;
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->GetController());
			if (PC && IsAboard(*It))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gemi birazdan kalkıyor, ışını bitir!")), ENotifySeverity::Warning);
			}
		}
	}
	return Left <= 0.f;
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
		bWarnedAboard = false;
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
		EvacuateToPier();
		// cash dropped aboard would hang over the water
		const ABoatRouteActor* Berth = ABoatRouteActor::FindBerth(GetWorld(), BerthIndex);
		if (Berth || !ShoreSpot.IsZero())
		{
			int32 Wad = 0;
			for (TActorIterator<ACashPickupActor> It(GetWorld()); It; ++It)
			{
				if (IsAboard(*It))
				{
					const float Step = 55.f + 45.f * (Wad++ % 8);
					FVector At = Berth ? Berth->GetActorLocation() + Berth->GetSeaSide() * 60.f + Berth->GetActorForwardVector() * Step
						: ShoreGround(FVector(0.f, Step, 0.f));
					At.Z = (Berth ? Berth->StallPoint->GetComponentLocation().Z : At.Z) + 14.f;
					It->SetActorLocation(At, false, nullptr, ETeleportType::TeleportPhysics);
				}
			}
			// G-103: so would tools and goods, and their safe place would be up there for good
			for (TActorIterator<ACaveOddity> It(GetWorld()); It; ++It)
			{
				if (It->LiesFree() && IsAboard(*It))
				{
					const float Step = 55.f + 45.f * (Wad++ % 8);
					FVector At = Berth ? Berth->GetActorLocation() + Berth->GetSeaSide() * 60.f + Berth->GetActorForwardVector() * Step
						: ShoreGround(FVector(0.f, Step, 0.f));
					At.Z = (Berth ? Berth->StallPoint->GetComponentLocation().Z : At.Z) + It->GetHalfSize().Z + 14.f;
					It->NewSafeSpot(At, true);
				}
			}
		}
		SetState(EBoatVoyageState::Leaving);
	}
}

void UCOMP_BoatVoyage::OnRep_Voyage()
{
	bSettled = false;
	UpdateGangplank();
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
			EvacuateToPier(true); // G-169: the hull is solid now
		}
		else if (VoyageState == EBoatVoyageState::Leaving)
		{
			const double Now = GetWorld()->GetTimeSeconds();
			if (Now >= NextEvacuation)
			{
				NextEvacuation = Now + 0.25; // G-09: somebody jumped back on
				EvacuateToPier();
			}
			if (Age >= LeaveSeconds)
			{
				SetState(EBoatVoyageState::Away);
			}
		}
	}
	if (Boats.Num() > 0 && !bSettled)
	{
		ApplyPose(ComputeLeadPose(GetStateAge()), VoyageState != EBoatVoyageState::Away);
		bSettled = VoyageState == EBoatVoyageState::Docked || VoyageState == EBoatVoyageState::Away;
	}
	if (GetNetMode() != NM_DedicatedServer)
	{
		TickWake(DeltaTime);
	}
}

bool UCOMP_BoatVoyage::HasPlacedRoute() const
{
	const ABoatRouteActor* R = Route.Get();
	return R && R->ArrivalPath && R->DeparturePath && R->ArrivalPath->GetNumberOfSplinePoints() >= 2 && R->DeparturePath->GetNumberOfSplinePoints() >= 2;
}

void UCOMP_BoatVoyage::PathPoseNoBob(EBoatVoyageState State, float S, FVector& OutPos, float& OutYaw) const
{
	const FVector P = Moored.GetLocation();
	const float MooredYaw = Moored.Rotator().Yaw;
	OutPos = P;
	OutYaw = MooredYaw;

	if (HasPlacedRoute())
	{
		// F5-12: follow the placed splines (flat, at the moored height)
		const ABoatRouteActor* R = Route.Get();
		if (State == EBoatVoyageState::Arriving || State == EBoatVoyageState::Away)
		{
			const USplineComponent* Sp = (State == EBoatVoyageState::Arriving) ? R->ArrivalPath.Get() : R->DeparturePath.Get();
			const float Len = Sp->GetSplineLength();
			const float D = (State == EBoatVoyageState::Away) ? Len : S * Len;
			FVector Loc = Sp->GetLocationAtDistanceAlongSpline(D, ESplineCoordinateSpace::World);
			const FVector Tan = Sp->GetTangentAtDistanceAlongSpline(D, ESplineCoordinateSpace::World);
			float PathYaw = Tan.IsNearlyZero() ? MooredYaw : Tan.Rotation().Yaw;
			if (State == EBoatVoyageState::Arriving)
			{
				// the last stretch settles exactly on the mooring and its heading
				const float Settle = FMath::SmoothStep(0.9f, 1.f, S);
				Loc = FMath::Lerp(Loc, P, Settle);
				PathYaw = PathYaw + FMath::FindDeltaAngleDegrees(PathYaw, MooredYaw) * FMath::SmoothStep(0.8f, 1.f, S);
			}
			OutPos = FVector(Loc.X, Loc.Y, P.Z);
			OutYaw = PathYaw;
		}
		else if (State == EBoatVoyageState::Leaving)
		{
			const USplineComponent* Sp = R->DeparturePath.Get();
			const float D = S * Sp->GetSplineLength();
			// G-28: boats of different widths share a berth's route, so the first stretch leads from the boat's own mooring onto it
			const FVector Loc = FMath::Lerp(P, Sp->GetLocationAtDistanceAlongSpline(D, ESplineCoordinateSpace::World), FMath::SmoothStep(0.f, 0.1f, S));
			const FVector Tan = Sp->GetTangentAtDistanceAlongSpline(D, ESplineCoordinateSpace::World);
			const float PathYaw = Tan.IsNearlyZero() ? MooredYaw : Tan.Rotation().Yaw;
			OutPos = FVector(Loc.X, Loc.Y, P.Z);
			OutYaw = MooredYaw + FMath::FindDeltaAngleDegrees(MooredYaw, PathYaw) * FMath::SmoothStep(0.f, 0.2f, S);
		}
		return;
	}

	FVector Fwd = Moored.GetRotation().GetForwardVector();
	Fwd = FVector(Fwd.X, Fwd.Y, 0.f).GetSafeNormal();
	const FVector SeaEnd = P - Fwd * TravelLength + SeaDir * OutwardOffset;
	if (State == EBoatVoyageState::Arriving)
	{
		// Slows down as it comes in, ends on the moored heading
		const FVector Ctrl = P - Fwd * TravelLength * 0.45f;
		OutPos = Bezier(SeaEnd, Ctrl, P, S);
		const FVector Tan = BezierTangent(SeaEnd, Ctrl, P, FMath::Max(S, 0.001f));
		OutYaw = Tan.IsNearlyZero() ? MooredYaw : Tan.Rotation().Yaw;
	}
	else if (State == EBoatVoyageState::Leaving)
	{
		// Pushes off to the sea side while turning around, then speeds away
		const FVector Ctrl = P + SeaDir * OutwardOffset * 0.8f - Fwd * TravelLength * 0.15f;
		OutPos = Bezier(P, Ctrl, SeaEnd, S);
		const FVector Tan = BezierTangent(P, Ctrl, SeaEnd, FMath::Max(S, 0.001f));
		const float PathYaw = Tan.IsNearlyZero() ? MooredYaw : Tan.Rotation().Yaw;
		// S = T^2 here, so T = sqrt(S)
		const float Blend = FMath::SmoothStep(0.f, 0.45f, FMath::Sqrt(FMath::Max(S, 0.f)));
		OutYaw = MooredYaw + FMath::FindDeltaAngleDegrees(MooredYaw, PathYaw) * Blend;
	}
	else if (State == EBoatVoyageState::Away)
	{
		OutPos = SeaEnd;
	}
}

FTransform UCOMP_BoatVoyage::GetPathPose(bool bArriving, float Alpha) const
{
	const float T = FMath::Clamp(Alpha, 0.f, 1.f);
	const float S = bArriving ? 1.f - FMath::Square(1.f - T) : T * T;
	FVector Pos;
	float Yaw;
	PathPoseNoBob(bArriving ? EBoatVoyageState::Arriving : EBoatVoyageState::Leaving, S, Pos, Yaw);
	return FTransform(FRotator(Moored.Rotator().Pitch, Yaw, Moored.Rotator().Roll), Pos, Moored.GetScale3D());
}

FTransform UCOMP_BoatVoyage::ComputeLeadPose(float Age) const
{
	float S = 1.f;
	if (VoyageState == EBoatVoyageState::Arriving)
	{
		const float T = FMath::Clamp(Age / FMath::Max(1.f, ArriveSeconds), 0.f, 1.f);
		S = 1.f - FMath::Square(1.f - T);
	}
	else if (VoyageState == EBoatVoyageState::Leaving)
	{
		const float T = FMath::Clamp(Age / FMath::Max(1.f, LeaveSeconds), 0.f, 1.f);
		S = T * T;
	}
	FVector Pos;
	float Yaw;
	PathPoseNoBob(VoyageState, S, Pos, Yaw);

	FRotator Rot(Moored.Rotator().Pitch, Yaw, Moored.Rotator().Roll);
	// Light wave bob, visual only
	const UWorld* World = GetWorld();
	// G-09: none while moored, so that the deck and the gangplank stand still and line up with the pier
	float Bob = 0.f;
	if (VoyageState == EBoatVoyageState::Arriving)
	{
		Bob = 1.f - FMath::SmoothStep(0.75f, 1.f, Age / FMath::Max(1.f, ArriveSeconds));
	}
	else if (VoyageState == EBoatVoyageState::Leaving)
	{
		Bob = FMath::SmoothStep(0.f, 0.25f, Age / FMath::Max(1.f, LeaveSeconds));
	}
	if (World && World->GetNetMode() != NM_DedicatedServer && BobPeriod > 0.f && Bob > 0.f)
	{
		const float W = 2.f * PI * World->GetTimeSeconds() / BobPeriod;
		Pos.Z += FMath::Sin(W) * BobHeight * Bob;
		Rot.Roll += FMath::Sin(W * 0.83f + 1.1f) * BobRollDegrees * Bob;
		Rot.Pitch += FMath::Sin(W * 0.61f + 0.4f) * BobRollDegrees * 0.5f * Bob;
	}
	return FTransform(Rot, Pos, Moored.GetScale3D());
}

int32 UCOMP_BoatVoyage::GetActiveWakePuffs() const
{
	int32 N = 0;
	for (const FWakePuff& P : WakePuffs)
	{
		N += P.bActive ? 1 : 0;
	}
	return N;
}

void UCOMP_BoatVoyage::SpawnWakePuff(const FVector& At, float StartSize, float EndSize, float Opacity, float Life)
{
	if (!WakeMesh || !WakeMaterial || !GetOwner())
	{
		return;
	}
	FWakePuff* Slot = WakePuffs.FindByPredicate([](const FWakePuff& P) { return !P.bActive; });
	if (!Slot && WakePuffs.Num() < 48)
	{
		FWakePuff& NewPuff = WakePuffs.AddDefaulted_GetRef();
		UStaticMeshComponent* M = NewObject<UStaticMeshComponent>(GetOwner());
		M->SetStaticMesh(WakeMesh);
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		M->SetCastShadow(false);
		M->SetMobility(EComponentMobility::Movable);
		M->SetUsingAbsoluteLocation(true);
		M->SetUsingAbsoluteRotation(true);
		M->SetUsingAbsoluteScale(true);
		M->RegisterComponent();
		NewPuff.Mesh = M;
		NewPuff.MID = UMaterialInstanceDynamic::Create(WakeMaterial, M);
		M->SetMaterial(0, NewPuff.MID);
		Slot = &NewPuff;
	}
	if (!Slot)
	{
		// all busy: reuse the oldest
		Slot = &WakePuffs[0];
		for (FWakePuff& P : WakePuffs)
		{
			if (P.Age / FMath::Max(0.01f, P.Life) > Slot->Age / FMath::Max(0.01f, Slot->Life))
			{
				Slot = &P;
			}
		}
	}
	Slot->bActive = true;
	Slot->Age = 0.f;
	Slot->Life = Life;
	Slot->StartSize = StartSize;
	Slot->EndSize = EndSize;
	Slot->StartOpacity = Opacity;
	Slot->Mesh->SetVisibility(true);
	Slot->Mesh->SetWorldLocationAndRotation(FVector(At.X, At.Y, WaterZ + 3.f), FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f));
	Slot->Mesh->SetWorldScale3D(FVector(StartSize / 100.f, StartSize / 100.f, 1.f));
	if (Slot->MID)
	{
		Slot->MID->SetScalarParameterValue(TEXT("Opacity"), Opacity);
	}
}

void UCOMP_BoatVoyage::TickWake(float DeltaTime)
{
	// age the puffs: they spread out and fade
	for (FWakePuff& P : WakePuffs)
	{
		if (!P.bActive || !P.Mesh)
		{
			continue;
		}
		P.Age += DeltaTime;
		const float A = P.Age / FMath::Max(0.01f, P.Life);
		if (A >= 1.f)
		{
			P.bActive = false;
			P.Mesh->SetVisibility(false);
			continue;
		}
		const float Size = FMath::Lerp(P.StartSize, P.EndSize, FMath::Sqrt(A));
		P.Mesh->SetWorldScale3D(FVector(Size / 100.f, Size / 100.f, 1.f));
		if (P.MID)
		{
			P.MID->SetScalarParameterValue(TEXT("Opacity"), P.StartOpacity * FMath::Pow(1.f - A, 1.5f));
		}
	}

	const bool bSailing = bShown && (VoyageState == EBoatVoyageState::Arriving || VoyageState == EBoatVoyageState::Leaving);
	const AActor* Lead = Boats.Num() > 0 ? Boats[0].Actor.Get() : nullptr;
	if (!bSailing || !Lead)
	{
		bWakeStarted = false;
		return;
	}
	const FVector Fwd = FVector(Lead->GetActorForwardVector().X, Lead->GetActorForwardVector().Y, 0.f).GetSafeNormal();
	const FVector Side = FVector::CrossProduct(FVector::UpVector, Fwd);
	const FVector Stern = Lead->GetActorLocation() - Fwd * HullHalfLength * 0.95f;
	const FVector Bow = Lead->GetActorLocation() + Fwd * HullHalfLength * 0.8f;
	if (!bWakeStarted)
	{
		bWakeStarted = true;
		LastWakeStern = Stern;
		LastWakeBow = Bow;
		return;
	}
	// churned water behind the stern, every WakeSpacing of travel
	if (FVector::Dist2D(Stern, LastWakeStern) >= WakeSpacing)
	{
		LastWakeStern = Stern;
		SpawnWakePuff(Stern + Side * FMath::FRandRange(-0.3f, 0.3f) * HullHalfWidth, HullHalfWidth * 1.4f, HullHalfWidth * 4.5f, 0.75f, WakeLife);
	}
	// the bow wave: foam pushed off to both sides
	if (FVector::Dist2D(Bow, LastWakeBow) >= WakeSpacing * 1.6f)
	{
		LastWakeBow = Bow;
		for (const float S : { -1.f, 1.f })
		{
			SpawnWakePuff(Bow + Side * S * HullHalfWidth * 1.05f, HullHalfWidth * 0.8f, HullHalfWidth * 2.4f, 0.55f, WakeLife * 0.6f);
		}
	}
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
	for (const FPassenger& P : Passengers)
	{
		AActor* A = P.Actor.Get();
		if (!A)
		{
			continue;
		}
		if (bShow)
		{
			A->SetActorLocationAndRotation(Lead.TransformPosition(P.OnHull.GetLocation()), Lead.GetRotation() * P.OnHull.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
		}
		if (bShow != bShown)
		{
			A->SetActorHiddenInGame(!bShow);
			A->SetActorEnableCollision(bShow);
		}
	}
	const bool bChanged = bShow != bShown;
	bShown = bShow;
	if (bChanged)
	{
		UpdateGangplank(); // the loop above has just shown the plank pieces as well
	}
	if (bChanged)
	{
		SyncAttachedVisibility();
	}
}

void UCOMP_BoatVoyage::SyncAttachedVisibility()
{
	for (const FBoatPiece& Piece : Boats)
	{
		const AActor* A = Piece.Actor.Get();
		const USceneComponent* Root = A ? A->GetRootComponent() : nullptr;
		if (!Root)
		{
			continue;
		}
		TArray<USceneComponent*> Children;
		Root->GetChildrenComponents(true, Children);
		for (USceneComponent* C : Children)
		{
			if (C && C->GetOwner() != A)
			{
				C->SetHiddenInGame(!bShown);
			}
		}
	}
}

FVector UCOMP_BoatVoyage::GetBoatLocation() const
{
	return Boats.Num() > 0 && Boats[0].Actor.IsValid() ? Boats[0].Actor->GetActorLocation() : FVector::ZeroVector;
}

bool UCOMP_BoatVoyage::IsBoatShown() const
{
	return Boats.Num() > 0 && Boats[0].Actor.IsValid() && !Boats[0].Actor->IsHidden();
}

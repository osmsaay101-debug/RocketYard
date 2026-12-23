#include "WorkStations/TreeDebris.h"

#include "WorkStations/ChoppableTree.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Tactile/RYTactileFX.h"

namespace
{
	constexpr int32 MaxDebrisActors = 10;
	TArray<TWeakObjectPtr<ARYTreeDebris>> LiveDebris;

	const TCHAR* const DustMaterialPath = TEXT("/Game/Art/MainIsland/Nature/Chop/M_Chop_Dust.M_Chop_Dust");
	const TCHAR* const DebrisMeshPaths[] = {
		TEXT("/Game/Art/MainIsland/Nature/Chop/SM_Chop_ChipA.SM_Chop_ChipA"),
		TEXT("/Game/Art/MainIsland/Nature/Chop/SM_Chop_ChipB.SM_Chop_ChipB"),
		TEXT("/Game/Art/MainIsland/Nature/Chop/SM_Chop_ChipC.SM_Chop_ChipC"),
		TEXT("/Game/Art/MainIsland/Nature/Chop/SM_Chop_Bark.SM_Chop_Bark"),
		TEXT("/Game/Art/MainIsland/Nature/Chop/SM_Chop_Leaf.SM_Chop_Leaf"),
		TEXT("/Engine/BasicShapes/Plane.Plane"),
	};
}

ARYTreeDebris::ARYTreeDebris()
{
	PrimaryActorTick.bCanEverTick = true;
	SetReplicates(false);
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ARYTreeDebris::LoadArt(TArray<TObjectPtr<UObject>>& Out)
{
	for (const TCHAR* Path : DebrisMeshPaths)
	{
		Out.Add(LoadObject<UObject>(nullptr, Path));
	}
	Out.Add(LoadObject<UObject>(nullptr, DustMaterialPath));
}

bool ARYTreeDebris::FindGround(const UWorld* World, const FVector& At, float Up, float Down, FHitResult& OutHit, const AActor* Ignore)
{
	if (!World)
	{
		return false;
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TreeGround), false);
	if (Ignore)
	{
		Params.AddIgnoredActor(Ignore);
	}
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	TArray<FHitResult> Hits;
	World->LineTraceMultiByObjectType(Hits, At + FVector(0.f, 0.f, Up), At - FVector(0.f, 0.f, Down), Objects, Params);
	for (const FHitResult& Hit : Hits)
	{
		const UPrimitiveComponent* Comp = Hit.GetComponent();
		const AActor* Owner = Hit.GetActor();
		// the sea box covers the whole island: only what a prisoner can stand on is ground
		if (!Comp || Hit.bStartPenetrating || Comp->GetCollisionResponseToChannel(ECC_Pawn) != ECR_Block
			|| Cast<AChoppableTree>(Owner) || Cast<AFallenLogPickup>(Owner) || Cast<APawn>(Owner))
		{
			continue;
		}
		OutHit = Hit;
		return true;
	}
	return false;
}

void ARYTreeDebris::Throw(const UObject* WorldContext, const FRYTreeDebrisThrow& What)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World || !URYTactileFX::ShowsCosmetics(WorldContext))
	{
		return;
	}
	LiveDebris.RemoveAll([](const TWeakObjectPtr<ARYTreeDebris>& D) { return !D.IsValid(); });
	while (LiveDebris.Num() >= MaxDebrisActors)
	{
		if (ARYTreeDebris* Old = LiveDebris[0].Get())
		{
			Old->Destroy();
		}
		LiveDebris.RemoveAt(0);
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	if (ARYTreeDebris* D = World->SpawnActor<ARYTreeDebris>(StaticClass(), What.Loc, FRotator::ZeroRotator, Params))
	{
		LiveDebris.Add(D);
		D->Begin(What);
	}
}

void ARYTreeDebris::Begin(const FRYTreeDebrisThrow& What)
{
	const FVector Dir = What.Dir.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	FHitResult Hit;
	const FVector Under = What.Chips + What.Bark > 0 ? What.Loc + FVector(Dir.X, Dir.Y, 0.f) * 60.f : What.LeafAt;
	if (FindGround(GetWorld(), Under, 80.f, 1200.f, Hit))
	{
		Ground = FPlane(Hit.ImpactPoint, Hit.ImpactNormal.Z > 0.35f ? FVector(Hit.ImpactNormal) : FVector::UpVector);
		bHasGround = true;
	}

	Meshes.SetNum(NumKinds);
	const int32 Want[NumKinds] = { What.Chips, What.Chips, What.Chips, What.Bark, What.Leaves, What.Dust };
	for (int32 K = 0; K < NumKinds; ++K)
	{
		UStaticMesh* Mesh = Want[K] > 0 ? LoadObject<UStaticMesh>(nullptr, DebrisMeshPaths[K]) : nullptr;
		if (!Mesh)
		{
			continue;
		}
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		C->SetReceivesDecals(false);
		C->SetCanEverAffectNavigation(false);
		if (K == DustPuff)
		{
			C->SetNumCustomDataFloats(2);
			if (UMaterialInterface* DustMat = LoadObject<UMaterialInterface>(nullptr, DustMaterialPath))
			{
				UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(DustMat, this);
				Mid->SetVectorParameterValue(TEXT("Color"), What.DustColor);
				C->SetMaterial(0, Mid);
			}
			else
			{
				continue; // a bare engine plane is no dust
			}
		}
		C->SetupAttachment(RootComponent);
		C->RegisterComponent();
		Meshes[K] = C;
	}

	auto Scatter = [&What]() { return What.Loc + FVector(FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f)) * What.Spread; };
	for (int32 i = 0; i < What.Chips; ++i)
	{
		// most fly in a fan off the blade, a few big ones just drop out of the cut
		const bool bBig = i % 5 == 0;
		const FVector V = FMath::VRandCone(Dir, FMath::DegreesToRadians(bBig ? 25.f : 48.f)) * What.Speed * (bBig ? FMath::FRandRange(0.3f, 0.5f) : FMath::FRandRange(0.55f, 1.35f));
		AddBit(static_cast<uint8>(ChipA + i % 3), Scatter(), V + FVector(0.f, 0.f, bBig ? 40.f : 90.f), bBig ? FMath::FRandRange(1.15f, 1.5f) : FMath::FRandRange(0.4f, 1.f), FMath::FRandRange(9.f, 14.f));
	}
	for (int32 i = 0; i < What.Bark; ++i)
	{
		AddBit(BarkBit, Scatter(), FMath::VRandCone(Dir, 0.9f) * What.Speed * FMath::FRandRange(0.35f, 0.9f) + FVector(0.f, 0.f, 60.f), FMath::FRandRange(0.6f, 1.2f), FMath::FRandRange(9.f, 14.f));
	}
	for (int32 i = 0; i < What.Leaves; ++i)
	{
		const FVector At = What.LeafAt + FVector(FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f)) * What.LeafSpread;
		AddBit(LeafBit, At, FVector(FMath::FRandRange(-40.f, 40.f), FMath::FRandRange(-40.f, 40.f), FMath::FRandRange(-60.f, 40.f)), FMath::FRandRange(0.75f, 1.35f), FMath::FRandRange(8.f, 13.f));
	}
	for (int32 i = 0; i < What.Dust; ++i)
	{
		AddBit(DustPuff, Scatter(), FMath::VRandCone(Dir, 1.1f) * What.Speed * FMath::FRandRange(0.12f, 0.42f), What.DustSize * FMath::FRandRange(0.6f, 1.3f), FMath::FRandRange(0.7f, 1.5f));
	}
	Tick(0.f);
}

void ARYTreeDebris::AddBit(uint8 Kind, const FVector& Pos, const FVector& Vel, float Size, float Life)
{
	UInstancedStaticMeshComponent* C = Meshes.IsValidIndex(Kind) ? Meshes[Kind].Get() : nullptr;
	if (!C)
	{
		return;
	}
	FBit Bit;
	Bit.Kind = Kind;
	Bit.Pos = Pos;
	Bit.Vel = Vel;
	Bit.Rot = FRotator(FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f)).Quaternion();
	Bit.SpinAxis = FMath::VRand();
	Bit.Spin = FMath::FRandRange(8.f, 24.f);
	Bit.Size = Size;
	Bit.Life = Life;
	Bit.Phase = FMath::FRandRange(0.f, UE_TWO_PI);
	Bit.Instance = C->AddInstance(FTransform(Bit.Rot, Pos, FVector(KINDA_SMALL_NUMBER)), true);
	if (Kind == DustPuff)
	{
		C->SetCustomDataValue(Bit.Instance, 0, 0.f);
		C->SetCustomDataValue(Bit.Instance, 1, FMath::FRand());
	}
	Bits.Add(Bit);
}

float ARYTreeDebris::GroundZ(const FVector& At) const
{
	return bHasGround ? static_cast<float>((Ground.W - Ground.X * At.X - Ground.Y * At.Y) / Ground.Z) : -1.e9f;
}

void ARYTreeDebris::LayDown(FBit& Bit)
{
	Bit.bResting = true;
	Bit.Pos.Z = GroundZ(Bit.Pos) + 0.7f;
	const FQuat Yaw(FVector::UpVector, Bit.Phase);
	const FQuat Lie = FQuat::FindBetweenNormals(FVector::UpVector, Ground.GetSafeNormal());
	Bit.Rot = Lie * Yaw * FQuat(FVector::ForwardVector, FMath::FRandRange(-0.25f, 0.25f));
}

bool ARYTreeDebris::Step(FBit& Bit, float Dt)
{
	const bool bWasResting = Bit.bResting;
	Bit.Age += Dt;
	if (Bit.Age >= Bit.Life)
	{
		Bit.bGone = true;
		return true;
	}
	if (Bit.bResting)
	{
		return Bit.Age > Bit.Life - 0.7f; // it lies still until it shrinks away
	}
	if (Bit.Kind == DustPuff)
	{
		Bit.Vel *= FMath::Exp(-3.2f * Dt);
		Bit.Vel.Z += 14.f * Dt;
		Bit.Pos += Bit.Vel * Dt;
		return true;
	}
	if (Bit.Kind == LeafBit)
	{
		const float W = Bit.Age * 3.1f + Bit.Phase;
		const FVector Side(FMath::Cos(Bit.Phase), FMath::Sin(Bit.Phase), 0.f);
		Bit.Vel = FMath::Lerp(Bit.Vel, Side * FMath::Cos(W) * 85.f + FVector(18.f, 10.f, -95.f - 45.f * FMath::Abs(FMath::Sin(W))), FMath::Clamp(Dt * 4.f, 0.f, 1.f));
		Bit.Rot = FQuat(FVector::CrossProduct(FVector::UpVector, Side), FMath::Sin(W) * 0.8f) * FQuat(FVector::UpVector, Bit.Phase + Bit.Age * 1.3f);
		Bit.Pos += Bit.Vel * Dt;
	}
	else
	{
		Bit.Vel.Z -= 980.f * Dt;
		Bit.Vel *= FMath::Exp(-0.5f * Dt);
		Bit.Pos += Bit.Vel * Dt;
		Bit.Rot = FQuat(Bit.SpinAxis, Bit.Spin * Dt) * Bit.Rot;
	}
	if (bHasGround && Bit.Pos.Z < GroundZ(Bit.Pos) + 0.7f)
	{
		if (Bit.Kind != LeafBit && Bit.Bounces < 2 && Bit.Vel.Z < -110.f)
		{
			++Bit.Bounces;
			Bit.Pos.Z = GroundZ(Bit.Pos) + 0.8f;
			Bit.Vel = FVector::PointPlaneProject(Bit.Vel, FVector::ZeroVector, Ground.GetSafeNormal()) * 0.45f - Ground.GetSafeNormal() * FVector::DotProduct(Bit.Vel, Ground.GetSafeNormal()) * 0.3f;
			Bit.Spin *= 0.6f;
		}
		else
		{
			LayDown(Bit);
		}
	}
	return !bWasResting;
}

void ARYTreeDebris::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Dt = FMath::Min(DeltaSeconds, 0.05f);
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const FVector Cam = PC && PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : GetActorLocation() + FVector(300.f, 0.f, 0.f);

	bool bTouched[NumKinds] = {};
	bool bAnyLeft = false;
	for (FBit& Bit : Bits)
	{
		if (Bit.bGone)
		{
			continue;
		}
		bAnyLeft = true;
		UInstancedStaticMeshComponent* C = Meshes[Bit.Kind];
		if (!C || !Step(Bit, Dt))
		{
			continue;
		}
		FTransform Xf(Bit.Rot, Bit.Pos, FVector(Bit.Size));
		if (Bit.bGone)
		{
			Xf.SetScale3D(FVector(KINDA_SMALL_NUMBER));
		}
		else if (Bit.Kind == DustPuff)
		{
			const float A = Bit.Age / Bit.Life;
			const FVector ToCam = (Cam - Bit.Pos).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
			const FQuat Face = FRotationMatrix::MakeFromZX(ToCam, FVector::UpVector).ToQuat() * FQuat(FVector::UpVector, Bit.Phase + A * 0.7f);
			Xf = FTransform(Face, Bit.Pos, FVector(Bit.Size * (0.55f + 1.5f * FMath::Sqrt(A)) / 100.f));
			C->SetCustomDataValue(Bit.Instance, 0, FMath::Min(1.f, A * 9.f) * FMath::Pow(1.f - A, 1.4f) * 0.75f);
		}
		else if (Bit.Age > Bit.Life - 0.7f)
		{
			Xf.SetScale3D(FVector(Bit.Size * FMath::Max(0.01f, (Bit.Life - Bit.Age) / 0.7f)));
		}
		C->UpdateInstanceTransform(Bit.Instance, Xf, true, false, true);
		bTouched[Bit.Kind] = true;
	}
	for (int32 K = 0; K < NumKinds; ++K)
	{
		if (bTouched[K] && Meshes[K])
		{
			Meshes[K]->MarkRenderInstancesDirty();
		}
	}
	if (!bAnyLeft)
	{
		Destroy();
	}
}

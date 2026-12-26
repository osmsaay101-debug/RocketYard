#include "Player/RYSmokeField.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"

namespace SmokeLocal
{
	/** M_SmokePuff: opacity, which of the pictures, age, colour */
	constexpr int32 NumData = 6;
	/** The quad of SM_SmokePuff is so wide (cm) */
	constexpr double QuadSize = 100.0;
}

ARYSmokeField::ARYSmokeField()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork; // the camera has moved
	SetCanBeDamaged(false);

	Quads = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Quads"));
	SetRootComponent(Quads);
	Quads->SetMobility(EComponentMobility::Movable);
	Quads->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Quads->SetCastShadow(false);
	Quads->SetCanEverAffectNavigation(false);
	Quads->SetGenerateOverlapEvents(false);
	Quads->SetReceivesDecals(false);
	Quads->SetNumCustomDataFloats(SmokeLocal::NumData);
	Quads->bDisableCollision = true;
	const TCHAR* Path = TEXT("/Game/Art/VFX/Smoke/SM_SmokePuff.SM_SmokePuff");
	if (FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(FString(Path))))
	{
		Quads->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path));
	}
}

ARYSmokeField* ARYSmokeField::Get(const UObject* WorldContext)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World || World->bIsTearingDown || !URYTactileFX::ShowsCosmetics(WorldContext))
	{
		return nullptr;
	}
	for (TActorIterator<ARYSmokeField> It(World); It; ++It)
	{
		return *It;
	}
	FActorSpawnParameters Params;
	Params.ObjectFlags |= RF_Transient;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return World->SpawnActor<ARYSmokeField>(Params);
}

void ARYSmokeField::Add(const FRYSmokePuff& Puff)
{
	if (Puff.At.ContainsNaN() || Puff.Speed.ContainsNaN() || Puff.Life <= 0.f)
	{
		return;
	}
	if (Puffs.Num() >= MaxPuffs)
	{
		int32 Oldest = 0;
		for (int32 i = 1; i < Puffs.Num(); ++i)
		{
			if (Puffs[i].Age / Puffs[i].Life > Puffs[Oldest].Age / Puffs[Oldest].Life)
			{
				Oldest = i;
			}
		}
		Puffs.RemoveAtSwap(Oldest, EAllowShrinking::No);
	}
	FRYSmokePuff& New = Puffs.Add_GetRef(Puff);
	New.Age = 0.f;
	New.Look = FMath::RandRange(Puff.LookFrom, Puff.LookTo);
	New.Roll = FMath::FRandRange(0.f, UE_TWO_PI);
	New.Spin = FMath::FRandRange(-0.7f, 0.7f);
	New.Phase = Puff.Phase < 0.f ? FMath::FRandRange(0.f, UE_TWO_PI) : Puff.Phase;
	SetActorTickEnabled(true);
}

void ARYSmokeField::ThrowButt(UStaticMesh* Mesh, const FVector& From, const FVector& Speed, USoundBase* Lands, USoundAttenuation* Close)
{
	FRYThrown Butt;
	Butt.Mesh = Mesh;
	Butt.From = From;
	Butt.Speed = Speed;
	Butt.Lands = Lands;
	Butt.Close = Close;
	Throw(Butt);
}

void ARYSmokeField::Throw(const FRYThrown& What)
{
	if (!What.Mesh || What.From.ContainsNaN() || What.Speed.ContainsNaN())
	{
		return;
	}
	FButt& New = NewButt(What.Mesh, FTransform(FRotator(FMath::FRandRange(-90.f, 90.f), FMath::FRandRange(0.f, 360.f), 0.f), What.From, What.Scale));
	New.Lands = What.Lands;
	New.Close = What.Close;
	New.Speed = What.Speed;
	New.bGlows = What.bGlows;
	New.TipAt = What.TipAt;
	New.OnItsBack = What.OnItsBack;
	if (What.bGlows)
	{
		UStaticMeshComponent* C = New.Mesh.Get();
		C->SetCustomPrimitiveDataFloat(0, What.Left);
		C->SetCustomPrimitiveDataFloat(1, 1.f);
		C->SetCustomPrimitiveDataFloat(3, 1.f); // it stays burnt when it is out
	}
}

void ARYSmokeField::LayStub(UStaticMesh* Mesh, const FTransform& At, float Left)
{
	if (!Mesh || At.ContainsNaN())
	{
		return;
	}
	FButt& New = NewButt(Mesh, At);
	New.bLies = true;
	New.bGlows = false;
	UStaticMeshComponent* C = New.Mesh.Get();
	C->SetCustomPrimitiveDataFloat(0, Left);
	C->SetCustomPrimitiveDataFloat(1, 0.f);
	C->SetCustomPrimitiveDataFloat(3, 1.f);
}

ARYSmokeField::FButt& ARYSmokeField::NewButt(UStaticMesh* Mesh, const FTransform& At)
{
	if (Butts.Num() >= MaxButts)
	{
		if (UStaticMeshComponent* Old = Butts[0].Mesh.Get())
		{
			Old->DestroyComponent();
		}
		Butts.RemoveAt(0);
	}
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetStaticMesh(Mesh);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(false);
	C->SetCanEverAffectNavigation(false);
	C->SetCullDistance(1500.f);
	C->SetWorldTransform(At);
	C->RegisterComponent();
	FButt& New = Butts.AddDefaulted_GetRef();
	New.Mesh = C;
	New.Scale = At.GetScale3D();
	SetActorTickEnabled(true);
	return New;
}

void ARYSmokeField::SmokeOf(FButt& Butt, const UStaticMeshComponent& Mesh, float DeltaSeconds)
{
	Butt.PuffWait -= DeltaSeconds;
	if (Butt.PuffWait > 0.f)
	{
		return;
	}
	const FVector Tip = Mesh.GetComponentTransform().TransformPosition(FVector(0.0, 0.0, Butt.TipAt));
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const FVector Eye = PC && PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : Tip;
	Butt.PuffWait = Butt.bLies ? 0.24f : 0.035f;
	if (FVector::DistSquared(Eye, Tip) > FMath::Square(Butt.bLies ? 500.0 : 1200.0))
	{
		return; // nobody would see it
	}
	FRYSmokePuff Puff;
	Puff.At = Tip;
	if (Butt.bLies)
	{
		Puff.LookFrom = 12;
		Puff.LookTo = 15;
		Puff.Speed = FVector(0.0, 0.0, 14.0);
		Puff.Phase = FMath::Fmod(GetWorld()->GetTimeSeconds(), 1000.0) * ThreadWave;
		Puff.Drag = 0.35f;
		Puff.Rise = 4.f;
		Puff.Waver = 2.4f;
		Puff.Size = 1.8f;
		Puff.EndSize = 6.f;
		Puff.Stretch = 2.1f;
		Puff.Life = 1.7f;
		Puff.Opacity = 0.5f * FMath::Clamp(1.2f - Butt.Age / ButtGlowSeconds, 0.f, 1.f);
	}
	else
	{
		Puff.Speed = Butt.Speed * 0.12;
		Puff.Size = 1.f;
		Puff.EndSize = 5.f;
		Puff.Life = 0.55f;
		Puff.Opacity = 0.3f;
	}
	Add(Puff);
}

void ARYSmokeField::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Dt = FMath::Min(DeltaSeconds, 0.1f);
	for (int32 i = Puffs.Num() - 1; i >= 0; --i)
	{
		FRYSmokePuff& P = Puffs[i];
		P.Age += Dt;
		if (P.Age >= P.Life)
		{
			Puffs.RemoveAtSwap(i, EAllowShrinking::No);
			continue;
		}
		P.Speed *= FMath::Exp(-P.Drag * Dt);
		P.Speed.Z += P.Rise * Dt;
		P.At += P.Speed * Dt;
	}
	MoveButts(Dt);

	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const APlayerCameraManager* Camera = PC ? PC->PlayerCameraManager.Get() : nullptr;
	if (Camera)
	{
		ShowPuffs(Camera->GetCameraLocation(), FRotationMatrix(Camera->GetCameraRotation()).GetUnitAxis(EAxis::Z));
	}
	if (Puffs.Num() == 0)
	{
		if (Quads->GetInstanceCount() > 0)
		{
			Quads->ClearInstances();
		}
		if (Butts.Num() == 0)
		{
			SetActorTickEnabled(false);
		}
	}
}

void ARYSmokeField::Debug_Step(float DeltaSeconds, const FVector& Eye)
{
	if (!GetWorld()->IsGameWorld())
	{
		Tick(DeltaSeconds);
		ShowPuffs(Eye, FVector::UpVector);
	}
}

void ARYSmokeField::ShowPuffs(const FVector& Eye, const FVector& EyeUp)
{
	if (Puffs.Num() == 0 || !Quads->GetStaticMesh())
	{
		return;
	}
	// The far ones first, so that the near ones lie over them
	Order.SetNumUninitialized(Puffs.Num(), EAllowShrinking::No);
	for (int32 i = 0; i < Order.Num(); ++i)
	{
		Order[i] = i;
	}
	Order.Sort([this, &Eye](int32 A, int32 B) { return FVector::DistSquared(Puffs[A].At, Eye) > FVector::DistSquared(Puffs[B].At, Eye); });

	const int32 Shown = FMath::Max(Quads->GetInstanceCount(), Puffs.Num());
	Places.SetNumUninitialized(Shown, EAllowShrinking::No);
	Data.SetNumZeroed(Shown * SmokeLocal::NumData, EAllowShrinking::No);
	for (int32 i = 0; i < Shown; ++i)
	{
		float* Its = &Data[i * SmokeLocal::NumData];
		// Quads without a puff wait for the next ones, too small to be seen
		if (i >= Order.Num())
		{
			Places[i] = FTransform(FQuat::Identity, Puffs[Order[0]].At, FVector::ZeroVector);
			FMemory::Memzero(Its, sizeof(float) * SmokeLocal::NumData);
			continue;
		}
		const FRYSmokePuff& P = Puffs[Order[i]];
		const float Old = P.Age / P.Life;
		const double Size = FMath::Lerp(P.Size, P.EndSize, 1.f - FMath::Square(1.f - Old)) / SmokeLocal::QuadSize;
		constexpr float WaveSpeed = 2.6f;
		const float Wave = P.Phase + P.Age * WaveSpeed;
		FVector At = P.At;
		double Long = P.Stretch;
		const bool bRing = !P.Along.IsZero();
		if (bRing)
		{
			// It turns inside out: its pieces run round its core
			const float Turned = P.RollStart - UE_TWO_PI * 0.55f * P.Age;
			At += (P.Out * FMath::Cos(Turned) + P.Way * FMath::Sin(Turned)) * (1.35 * (0.4 + Old));
		}
		const FVector To = (Eye - At).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
		FVector Up;
		if (bRing)
		{
			Up = P.Along;
			Long = FMath::Lerp(1.0, Long, FMath::Max(FVector::CrossProduct(P.Along, To).Size(), 0.35)); // shorter where one looks along it
		}
		else if (P.Stretch > 1.f)
		{
			// The thread's own slope at this place
			const float Lean = P.Waver * (FMath::Sin(Wave) / P.Life + Old * FMath::Cos(Wave) * (WaveSpeed - ThreadWave)) / FMath::Max(static_cast<float>(P.Speed.Z), 5.f);
			Up = FVector::UpVector + FRotationMatrix::MakeFromXZ(To, FVector::UpVector).GetUnitAxis(EAxis::Y) * Lean;
		}
		else
		{
			Up = FQuat(To, P.Roll + P.Spin * P.Age).RotateVector(EyeUp);
		}
		const FMatrix Facing = FRotationMatrix::MakeFromXZ(To, Up);
		At += Facing.GetUnitAxis(EAxis::Y) * (P.Waver * Old * FMath::Sin(Wave));
		Places[i] = FTransform(Facing.ToQuat(), At, FVector(1.0, Size, Size * Long));
		Its[0] = P.Opacity * FMath::Min(1.f, Old / 0.06f) * FMath::Pow(1.f - Old, 0.8f);
		Its[1] = static_cast<float>(P.Look);
		Its[2] = Old;
		Its[3] = P.Tint.R;
		Its[4] = P.Tint.G;
		Its[5] = P.Tint.B;
	}
	if (const int32 Missing = Shown - Quads->GetInstanceCount(); Missing > 0)
	{
		TArray<FTransform> New;
		New.Init(FTransform(FQuat::Identity, Puffs[0].At, FVector::ZeroVector), Missing);
		Quads->AddInstances(New, false, true, false);
	}
	Quads->SetCustomData(0, Shown - 1, Data, false);
	Quads->BatchUpdateInstancesTransforms(0, Places, true, true, true);
}

void ARYSmokeField::MoveButts(float DeltaSeconds)
{
	for (int32 i = Butts.Num() - 1; i >= 0; --i)
	{
		FButt& B = Butts[i];
		UStaticMeshComponent* Mesh = B.Mesh.Get();
		const float Before = B.Age;
		B.Age += DeltaSeconds;
		if (!Mesh || B.Age >= ButtSeconds)
		{
			if (Mesh)
			{
				Mesh->DestroyComponent();
			}
			Butts.RemoveAt(i);
			continue;
		}
		if (B.bGlows && B.Age - 0.2f < ButtGlowSeconds)
		{
			Mesh->SetCustomPrimitiveDataFloat(1, FMath::Clamp(1.f - B.Age / ButtGlowSeconds, 0.f, 1.f));
			Mesh->SetCustomPrimitiveDataFloat(2, B.bLies ? 0.f : 0.8f); // the wind of the flight fans it
			SmokeOf(B, *Mesh, DeltaSeconds);
		}
		if (B.Age > ButtSeconds - 1.f)
		{
			Mesh->SetWorldScale3D(B.Scale * FMath::Max(0.01f, ButtSeconds - B.Age)); // G-174: it does not just blink away
		}
		if (B.bLies)
		{
			continue;
		}
		B.Speed.Z -= 980.f * DeltaSeconds;
		const FVector From = Mesh->GetComponentLocation(), To = From + B.Speed * DeltaSeconds;
		FHitResult Hit;
		if (GetWorld()->LineTraceSingleByObjectType(Hit, From, To, FCollisionObjectQueryParams(ECC_TO_BITFIELD(ECC_WorldStatic) | ECC_TO_BITFIELD(ECC_WorldDynamic)), FCollisionQueryParams(SCENE_QUERY_STAT(ButtFalls), false)))
		{
			if (Hit.ImpactNormal.Z < 0.5 && Before < 3.f)
			{
				B.Speed = FMath::GetReflectionVector(B.Speed, Hit.ImpactNormal) * 0.3; // off a wall
				Mesh->SetWorldLocation(Hit.ImpactPoint + Hit.ImpactNormal * 1.0);
				continue;
			}
			B.bLies = true;
			const FVector Along = FQuat(Hit.ImpactNormal, FMath::FRandRange(0.f, UE_TWO_PI)).RotateVector(FVector::CrossProduct(Hit.ImpactNormal, FMath::Abs(Hit.ImpactNormal.X) < 0.9 ? FVector::ForwardVector : FVector::RightVector));
			const bool bBack = B.OnItsBack >= 0.f;
			Mesh->SetWorldLocationAndRotation(Hit.ImpactPoint + Hit.ImpactNormal * FMath::Max(0.f, B.OnItsBack),
				(bBack ? FRotationMatrix::MakeFromZX(Along, Hit.ImpactNormal) : FRotationMatrix::MakeFromZX(Hit.ImpactNormal, Along)).ToQuat());
			if (B.bGlows)
			{
				FRYBurstParams Sparks = FRYBurstParams::Embers(5);
				Sparks.Speed = 55.f;
				Sparks.ConeDegrees = 65.f;
				Sparks.Gravity = 260.f;
				Sparks.Life = 0.45f;
				Sparks.SizeCm = 0.35f;
				URYTactileFX::Burst(this, Hit.ImpactPoint + Hit.ImpactNormal * 0.5, Hit.ImpactNormal, Sparks);
			}
			if (USoundBase* Sound = B.Lands.Get())
			{
				UGameplayStatics::PlaySoundAtLocation(this, Sound, Hit.ImpactPoint, FRotator::ZeroRotator, 0.7f, 1.f, 0.f, B.Close.Get());
			}
			continue;
		}
		Mesh->SetWorldLocation(To);
		Mesh->AddLocalRotation(FRotator(900.f * DeltaSeconds, 0.f, 0.f));
		if (To.Z < -5000.0)
		{
			B.Age = ButtSeconds;
		}
	}
}

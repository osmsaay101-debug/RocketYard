#include "Cave/CaveRubbleBlocker.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/RYRockChips.h"

namespace CaveRubble
{
	/** The stones of the mine (Tools/Blender/build_break_rocks_g43.py): how far apart two of them lie, how high the next one lies on it, blows */
	struct FKind
	{
		const TCHAR* Name;
		float Radius;
		float Top;
		uint8 Blows;
	};
	const FKind Kinds[] = {
		{ TEXT("L1"), 104.f, 196.f, 3 }, { TEXT("L2"), 104.f, 196.f, 3 }, { TEXT("M1"), 58.f, 92.f, 2 }, { TEXT("M2"), 58.f, 92.f, 2 }, { TEXT("S1"), 33.f, 44.f, 1 },
	};
	enum { L1, L2, M1, M2, S1 };

	/** The heap, from the floor up: each stone lies on those before it in the list that are under it. Tools/UE5/place_workshop_g267.py reads this table for its pictures */
	struct FStone
	{
		uint8 Kind;
		float X, Y, Yaw, Tilt, Scale;
	};
	const FStone Stones[] = {
		// RUBBLE BEGIN
		{ L1, 120.f, -112.f, 84.f, 0.f, 1.02f },
		{ L2, 128.f, 108.f, 262.f, 0.f, 1.04f },
		{ M1, 20.f, 2.f, 35.f, 4.f, 1.00f },
		{ M2, 236.f, -4.f, 150.f, 0.f, 1.25f },
		{ M1, 205.f, 6.f, 200.f, 0.f, 1.25f },
		{ S1, 8.f, 62.f, 300.f, 0.f, 1.25f },
		{ S1, -48.f, -118.f, 10.f, 0.f, 1.15f },
		{ S1, -62.f, 92.f, 200.f, 0.f, 1.30f },
		{ M2, 112.f, -158.f, 20.f, -7.f, 1.10f },
		{ M1, 118.f, -38.f, 110.f, 6.f, 1.22f },
		{ M2, 124.f, 78.f, 250.f, -5.f, 1.12f },
		{ M1, 128.f, 172.f, 310.f, 8.f, 1.05f },
		{ S1, 66.f, 24.f, 75.f, 12.f, 1.25f },
		{ S1, 60.f, -98.f, 140.f, -10.f, 1.20f },
		{ S1, 74.f, 128.f, 15.f, 9.f, 1.10f },
		{ M2, 250.f, 112.f, 90.f, 0.f, 1.10f },
		// RUBBLE END
	};
	constexpr int32 Num = UE_ARRAY_COUNT(Stones);

	/** The floor of the tunnel goes down by this much for every cm */
	constexpr float FloorFall = 0.14f;
	const FLinearColor Dust(0.62f, 0.55f, 0.43f);

	uint8 BlowsOf(int32 Stone)
	{
		return Kinds[Stones[Stone].Kind].Blows;
	}
}

const FVector ACaveRubbleBlocker::Spot(-1800.f, 5270.f, 208.f); // behind the timber frame of the tunnel's upper part

ACaveRubbleBlocker::ACaveRubbleBlocker()
{
	bReplicates = true;
	bAlwaysRelevant = true; // a few bytes that change only while somebody breaks stones
	SetNetUpdateFrequency(10.f);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	auto Stones = [this](const TCHAR* Name)
	{
		UInstancedStaticMeshComponent* C = CreateDefaultSubobject<UInstancedStaticMeshComponent>(*FString::Printf(TEXT("Stones_%s"), Name));
		C->SetupAttachment(RootComponent);
		const FString Path = FString::Printf(TEXT("/Game/Art/DailyCave/SM_BreakRock_%s.SM_BreakRock_%s"), Name, Name);
		C->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(*Path).Object);
		C->SetMobility(EComponentMobility::Movable);
		C->SetCanEverAffectNavigation(false);
		return C;
	};
	for (const CaveRubble::FKind& Kind : CaveRubble::Kinds)
	{
		UInstancedStaticMeshComponent* C = Stones(Kind.Name);
		C->SetCollisionProfileName(TEXT("BlockAll"));
		C->CanCharacterStepUpOn = ECB_No;
		StoneMeshes.Add(C);
	}
	ShardMesh = Stones(TEXT("Shards"));
	ShardMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ShardMesh->SetCastShadow(false);

	static ConstructorHelpers::FObjectFinder<USoundBase> Pick(TEXT("/Game/Audio/Environment/SC_Mine_PickHit.SC_Mine_PickHit"));
	static ConstructorHelpers::FObjectFinder<USoundBase> Break(TEXT("/Game/Audio/Environment/SC_Mine_RockBreak.SC_Mine_RockBreak"));
	PickSound = Pick.Object;
	BreakSound = Break.Object;
}

void ACaveRubbleBlocker::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveRubbleBlocker, BlowsLeft);
}

void ACaveRubbleBlocker::PostInitializeComponents()
{
	Super::PostInitializeComponents();
	if (HasAuthority() && BlowsLeft.Num() != CaveRubble::Num) // a saved game may be loaded before BeginPlay
	{
		BlowsLeft.SetNumUninitialized(CaveRubble::Num);
		for (int32 i = 0; i < CaveRubble::Num; ++i)
		{
			BlowsLeft[i] = CaveRubble::BlowsOf(i);
		}
	}
}

void ACaveRubbleBlocker::BeginPlay()
{
	Super::BeginPlay();
	ShowStones(false);
}

int32 ACaveRubbleBlocker::GetStonesLeft() const
{
	int32 Left = 0;
	for (const uint8 Blows : BlowsLeft)
	{
		Left += Blows > 0 ? 1 : 0;
	}
	return Left;
}

FVector ACaveRubbleBlocker::GetNextStonePlace() const
{
	int32 Best = INDEX_NONE;
	for (int32 i = 0; i < FMath::Min(BlowsLeft.Num(), CaveRubble::Num); ++i)
	{
		if (BlowsLeft[i] > 0 && (Best == INDEX_NONE || CaveRubble::BlowsOf(i) > CaveRubble::BlowsOf(Best)))
		{
			Best = i;
		}
	}
	if (Best == INDEX_NONE)
	{
		return GetActorLocation();
	}
	return (StoneTransform(Best) * GetActorTransform()).TransformPosition(FVector(0.0, 0.0, 0.5 * CaveRubble::Kinds[CaveRubble::Stones[Best].Kind].Top));
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void ACaveRubbleBlocker::HandlePickaxeHit(ACH_Prisoner* Miner, UPrimitiveComponent* HitComp, int32 HitItem, const FVector& HitLocation)
{
	if (!HasAuthority() || !IsValid(Miner) || Miner->IsTased())
	{
		return;
	}
	const int32 Kind = StoneMeshes.IndexOfByPredicate([HitComp](const TObjectPtr<UInstancedStaticMeshComponent>& C) { return C.Get() == HitComp; });
	if (Kind == INDEX_NONE || !StoneOfInstance.IsValidIndex(Kind) || !StoneOfInstance[Kind].IsValidIndex(HitItem))
	{
		return;
	}
	const int32 Stone = StoneOfInstance[Kind][HitItem];
	if (!BlowsLeft.IsValidIndex(Stone) || BlowsLeft[Stone] == 0)
	{
		return;
	}
	--BlowsLeft[Stone];
	const uint8 Left = BlowsLeft[Stone];
	Multicast_Blow(HitLocation, Left);
	Changed(true);
	if (!IsBlocking())
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Yol açıldı!")), ENotifySeverity::Success);
		}
	}
}

void ACaveRubbleBlocker::SetCollapsed(bool bCollapsed)
{
	if (!HasAuthority())
	{
		return;
	}
	BlowsLeft.SetNumZeroed(CaveRubble::Num);
	for (int32 i = 0; i < CaveRubble::Num; ++i)
	{
		BlowsLeft[i] = bCollapsed ? CaveRubble::BlowsOf(i) : 0;
	}
	Changed(false);
}

void ACaveRubbleBlocker::LoadBlowsLeft(const TArray<uint8>& Saved)
{
	if (!HasAuthority() || Saved.Num() == 0)
	{
		return;
	}
	BlowsLeft.SetNumZeroed(CaveRubble::Num);
	for (int32 i = 0; i < CaveRubble::Num; ++i)
	{
		BlowsLeft[i] = Saved.IsValidIndex(i) ? FMath::Min(Saved[i], CaveRubble::BlowsOf(i)) : 0;
	}
	Changed(false);
}

void ACaveRubbleBlocker::Changed(bool bFall)
{
	ForceNetUpdate();
	if (HasActorBegunPlay())
	{
		ShowStones(bFall);
	}
}

// =====================================================================================================================
// Every machine
// =====================================================================================================================

void ACaveRubbleBlocker::OnRep_BlowsLeft()
{
	if (HasActorBegunPlay())
	{
		ShowStones(true);
	}
}

TArray<float> ACaveRubbleBlocker::Settle() const
{
	TArray<float> Z;
	Z.SetNumZeroed(CaveRubble::Num);
	for (int32 i = 0; i < CaveRubble::Num; ++i)
	{
		const CaveRubble::FStone& Me = CaveRubble::Stones[i];
		Z[i] = -CaveRubble::FloorFall * Me.X;
		for (int32 j = 0; j < i; ++j)
		{
			if (!BlowsLeft.IsValidIndex(j) || BlowsLeft[j] == 0)
			{
				continue;
			}
			const CaveRubble::FStone& Under = CaveRubble::Stones[j];
			const float Reach = CaveRubble::Kinds[Me.Kind].Radius * Me.Scale * 0.55f + CaveRubble::Kinds[Under.Kind].Radius * Under.Scale;
			const float Away = FMath::Sqrt(FMath::Square(Me.X - Under.X) + FMath::Square(Me.Y - Under.Y)) / Reach;
			if (Away < 0.92f)
			{
				Z[i] = FMath::Max(Z[i], Z[j] + CaveRubble::Kinds[Under.Kind].Top * Under.Scale * FMath::Sqrt(1.f - FMath::Square(Away)));
			}
		}
	}
	return Z;
}

FTransform ACaveRubbleBlocker::StoneTransform(int32 Stone) const
{
	const CaveRubble::FStone& S = CaveRubble::Stones[Stone];
	const float Z = ShownZ.IsValidIndex(Stone) ? ShownZ[Stone] : 0.f;
	// Every blow has taken something off it
	const float Whole = BlowsLeft.IsValidIndex(Stone) ? static_cast<float>(BlowsLeft[Stone]) / CaveRubble::BlowsOf(Stone) : 1.f;
	return FTransform(FRotator(S.Tilt, S.Yaw, S.Tilt * 0.6f), FVector(S.X, S.Y, Z), FVector(S.Scale * FMath::Lerp(0.72f, 1.f, Whole)));
}

void ACaveRubbleBlocker::ShowStones(bool bFall)
{
	if (BlowsLeft.Num() != CaveRubble::Num)
	{
		return; // a client that has not heard from the server yet
	}
	WantedZ = Settle();
	if (ShownZ.Num() != CaveRubble::Num || !bFall)
	{
		ShownZ = WantedZ;
		FallSpeed.Init(0.f, CaveRubble::Num);
	}
	StoneOfInstance.SetNum(StoneMeshes.Num());
	for (int32 k = 0; k < StoneMeshes.Num(); ++k)
	{
		StoneMeshes[k]->ClearInstances();
		StoneOfInstance[k].Reset();
	}
	ShardMesh->ClearInstances();
	bool bAnyFalls = false;
	for (int32 i = 0; i < CaveRubble::Num; ++i)
	{
		const CaveRubble::FStone& S = CaveRubble::Stones[i];
		if (BlowsLeft[i] > 0)
		{
			StoneMeshes[S.Kind]->AddInstance(StoneTransform(i));
			StoneOfInstance[S.Kind].Add(i);
			bAnyFalls |= ShownZ[i] > WantedZ[i] + 0.5f;
		}
		else if (S.Kind != CaveRubble::S1)
		{
			const float Size = S.Kind <= CaveRubble::L2 ? 1.25f : 0.8f;
			// To the side, so that the way in the middle is easy to see
			const float Y = S.Y + FMath::Sign(S.Y) * 45.f;
			ShardMesh->AddInstance(FTransform(FRotator(-FMath::RadiansToDegrees(FMath::Atan(CaveRubble::FloorFall)), 0.f, 0.f).Quaternion() * FRotator(0.f, S.Yaw, 0.f).Quaternion(),
				FVector(S.X, Y, -CaveRubble::FloorFall * S.X), FVector(Size, Size, Size * 0.8f)));
		}
	}
	if (bAnyFalls)
	{
		SetActorTickEnabled(true);
	}
}

void ACaveRubbleBlocker::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const bool bShows = URYTactileFX::ShowsCosmetics(this);
	bool bAnyFalls = false;
	for (int32 k = 0; k < StoneOfInstance.Num(); ++k)
	{
		for (int32 n = 0; n < StoneOfInstance[k].Num(); ++n)
		{
			const int32 i = StoneOfInstance[k][n];
			if (ShownZ[i] == WantedZ[i])
			{
				continue;
			}
			if (ShownZ[i] > WantedZ[i])
			{
				FallSpeed[i] += 980.f * DeltaSeconds;
				ShownZ[i] -= FallSpeed[i] * DeltaSeconds;
			}
			if (ShownZ[i] <= WantedZ[i])
			{
				ShownZ[i] = WantedZ[i];
				if (bShows && FallSpeed[i] > 90.f)
				{
					const FVector At = GetActorTransform().TransformPosition(FVector(CaveRubble::Stones[i].X, CaveRubble::Stones[i].Y, ShownZ[i]));
					URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, At, 0.9f, k <= CaveRubble::L2 ? 0.5f : 0.7f);
					URYTactileFX::Puff(this, At, FVector::UpVector, CaveRubble::Dust, k <= CaveRubble::L2 ? 1.2f : 0.8f);
					URYTactileFX::ShakeNearby(this, At, 500.f, 0.18f);
				}
				FallSpeed[i] = 0.f;
			}
			else
			{
				bAnyFalls = true;
			}
			StoneMeshes[k]->UpdateInstanceTransform(n, StoneTransform(i), false, true, true);
		}
	}
	if (!bAnyFalls)
	{
		SetActorTickEnabled(false);
	}
}

void ACaveRubbleBlocker::Multicast_Blow_Implementation(FVector_NetQuantize Loc, uint8 Left)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	UMaterialInterface* Look = StoneMeshes[0]->GetMaterial(0);
	ARYRockChips::Spawn(this, Loc, Look, Left > 0 ? 8 : 12);
	URYTactileFX::Puff(this, Loc, FVector::UpVector, CaveRubble::Dust, Left > 0 ? 0.7f : 1.3f);
	UGameplayStatics::PlaySoundAtLocation(this, PickSound, Loc, 1.f, FMath::FRandRange(0.9f, 1.1f));
	if (Left == 0)
	{
		UGameplayStatics::PlaySoundAtLocation(this, BreakSound, Loc, 1.f, FMath::FRandRange(0.9f, 1.f));
		URYTactileFX::Burst(this, Loc, FVector::UpVector, FRYBurstParams::Dust(CaveRubble::Dust, 8));
	}
}

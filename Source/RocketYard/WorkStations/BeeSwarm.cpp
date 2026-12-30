// Rocket Yard - G-342: the wild beehive on some trees and its bees
#include "WorkStations/BeeSwarm.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/ChoppableTree.h"
#include "WorkStations/OddityLocal.h"

namespace BeeLocal
{
	const FName HiveRow(TEXT("Wild_Beehive"));
	constexpr int32 NestBees = 7;
	constexpr int32 SwarmBees = 34;
	constexpr double SeeNest = 3500.0;     // from further off (cm) nobody sees the few bees of a hive
	constexpr float NestHeight = 182.f;    // the underside of a hive above the foot of its tree (cm)
	constexpr float BarkGap = 14.5f;       // its middle in front of the bark; the stub of its branch reaches 26 cm back
	constexpr float LeaveSeconds = 2.2f;
	const TCHAR* const SwarmSound = TEXT("/Game/Audio/Environment/SFX_Bee_Swarm_Loop.SFX_Bee_Swarm_Loop");
	const TCHAR* const HumSound = TEXT("/Game/Audio/Environment/SFX_Bee_Hum.SFX_Bee_Hum");
	const TCHAR* const Attenuation = TEXT("/Game/Audio/Environment/ATT_LoudEvents.ATT_LoudEvents");

	/** For checks: which part of the trees carries a hive; below 0 = as DT_Bees says */
	TAutoConsoleVariable<float> CVarNests(TEXT("ry.BeeNests"), -1.f, TEXT("G-342: this part of the trees carries a beehive (0..1); -1 = as in DT_Bees"));

	bool EyesNear(const UObject* Context, const FVector& At, double Reach)
	{
		const APlayerCameraManager* Eyes = UGameplayStatics::GetPlayerCameraManager(Context, 0);
		return Eyes && FVector::DistSquared(Eyes->GetCameraLocation(), At) < FMath::Square(Reach);
	}

	/** Where bee number i of Num flies at this moment, around zero, 0..1 out */
	FVector Orbit(int32 i, int32 Num, double Time, double Haste)
	{
		const double Seed = 2.39996 * i, Pace = (2.1 + 0.9 * FMath::Frac(0.618 * i)) * Haste * (i % 2 ? 1.0 : -1.0);
		const double Turn = Seed + Pace * Time, Tilt = 1.3 * Seed;
		const double Out = 0.55 + 0.45 * FMath::Sin(1.7 * Seed + 1.3 * Haste * Time);
		const FVector Flat(FMath::Cos(Turn), FMath::Sin(Turn), 0.35 * FMath::Sin(2.0 * Turn + Seed));
		return FRotator(38.0 * FMath::Sin(Tilt), 57.3 * Seed, 38.0 * FMath::Cos(Tilt)).RotateVector(Flat) * Out;
	}

	void SetUp(UInstancedStaticMeshComponent* Bees, USceneComponent* Parent)
	{
		Bees->SetupAttachment(Parent);
		Bees->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Bees->SetCanEverAffectNavigation(false);
		Bees->SetCastShadow(false);
		Bees->SetUsingAbsoluteLocation(true);
		Bees->SetUsingAbsoluteRotation(true);
		Bees->SetUsingAbsoluteScale(true);
	}

	/** Puts the bees where they fly now, each looking the way it goes. At: in the world */
	void Place(UInstancedStaticMeshComponent* Bees, const TArray<FVector>& At, TArray<FVector>& Last, double Size)
	{
		if (At.Num() == 0)
		{
			return;
		}
		if (Bees->GetInstanceCount() != At.Num())
		{
			Bees->ClearInstances();
			TArray<FTransform> New;
			New.Init(FTransform(At[0]), At.Num());
			Bees->AddInstances(New, false, true);
		}
		const bool bKnown = Last.Num() == At.Num();
		const FVector Base = At[0];
		Bees->SetWorldLocation(Base);
		TArray<FTransform> All;
		All.Reserve(At.Num());
		for (int32 i = 0; i < At.Num(); ++i)
		{
			const FVector Way = bKnown ? At[i] - Last[i] : FVector::ForwardVector;
			const FRotator Turn(Way.IsNearlyZero(0.01) ? 0.0 : FMath::Clamp(Way.Rotation().Pitch, -35.0, 35.0), Way.IsNearlyZero(0.01) ? 90.0 * i : Way.Rotation().Yaw, 0.0);
			All.Emplace(Turn, At[i] - Base, FVector(Size * (0.85 + 0.3 * FMath::Frac(0.37 * i))));
		}
		Bees->BatchUpdateInstancesTransforms(0, All, false, true, true);
		Last = At;
	}
}

const FRYBeeRulesRow& FRYBeeRulesRow::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	if (!Kept.IsValid())
	{
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_Bees.DT_Bees"));
	}
	const UDataTable* Table = Kept.Get();
	const FRYBeeRulesRow* Row = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FRYBeeRulesRow>(TEXT("Default"), TEXT("BeeRules"), false) : nullptr;
	static const FRYBeeRulesRow Built;
	return Row ? *Row : Built;
}

// =====================================================================================================================
// The hive on the tree
// =====================================================================================================================

ABeeNest::ABeeNest()
{
	bReplicates = true;
	SetNetUpdateFrequency(5.f);
	PrimaryActorTick.bCanEverTick = true;
	Hook = CreateDefaultSubobject<USceneComponent>(TEXT("Hook"));
	RootComponent = Hook;
	Hive = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Hive"));
	Hive->SetupAttachment(Hook);
	Hive->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Hive->SetCanEverAffectNavigation(false);
	Hive->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Game/Art/Props/Wild/SM_Wild_Beehive.SM_Wild_Beehive")).Object);
	Hive->SetCullDistance(9000.f);
	Bees = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Bees"));
	BeeLocal::SetUp(Bees, Hook);
	Bees->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Game/Art/Props/Wild/SM_Wild_Bee.SM_Wild_Bee")).Object);
}

void ABeeNest::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ABeeNest, Anger);
	DOREPLIFETIME(ABeeNest, AngerSince);
}

ABeeNest* ABeeNest::Hang(AChoppableTree* Tree, bool bSurely)
{
	UWorld* World = Tree ? Tree->GetWorld() : nullptr;
	if (!World || !Tree->HasAuthority() || !Tree->TreeMesh)
	{
		return nullptr;
	}
	const float Wanted = BeeLocal::CVarNests.GetValueOnGameThread();
	if (!bSurely && FMath::FRand() >= (Wanted >= 0.f ? Wanted : FRYBeeRulesRow::Get().NestChance))
	{
		return nullptr;
	}
	const float First = FMath::FRandRange(0.f, 360.f);
	for (int32 i = 0; i < 8; ++i)
	{
		const float Yaw = First + 45.f * i;
		FVector Bark;
		if (!Tree->FindBark(BeeLocal::NestHeight + 41.f, Yaw, Bark))
		{
			continue;
		}
		const FRotator Out(0.f, Yaw, 0.f);
		const FTransform At(Out, Bark + Out.Vector() * BeeLocal::BarkGap - FVector(0.0, 0.0, 41.0));
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		ABeeNest* Nest = World->SpawnActor<ABeeNest>(StaticClass(), At, Params);
		if (Nest)
		{
			Nest->AttachToComponent(Tree->TreeMesh, FAttachmentTransformRules::KeepWorldTransform); // it trembles with the trunk; the others get the same from the engine
		}
		return Nest;
	}
	return nullptr;
}

void ABeeNest::BeginPlay()
{
	Super::BeginPlay();
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		SetActorTickEnabled(false);
	}
	NextHum = GetWorld()->GetTimeSeconds() + FMath::FRandRange(0.0, 3.0);
}

double ABeeNest::ServerNow() const
{
	const AGameStateBase* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	return GS ? GS->GetServerWorldTimeSeconds() : GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
}

float ABeeNest::GetAnger() const
{
	const FRYBeeRulesRow& Rules = FRYBeeRulesRow::Get();
	return FMath::Clamp(FRYHiveMood{ Anger, AngerSince }.At(ServerNow(), Rules.Calm) / FMath::Max(0.1f, Rules.Limit), 0.f, 1.f);
}

void ABeeNest::OnRep_Anger()
{
	SwingSpeed += 120.f;
	NextHum = 0.0;
}

void ABeeNest::Annoy(ACH_Prisoner* Who, float More, const TCHAR* Hint)
{
	const FRYBeeRulesRow& Rules = FRYBeeRulesRow::Get();
	const double Now = ServerNow();
	FRYHiveMood Mood{ Anger, AngerSince };
	Mood.Add(Now, More, Rules.Calm);
	Anger = Mood.Anger;
	AngerSince = static_cast<float>(Mood.Since);
	OnRep_Anger(); // the host gets none
	if (Anger >= Rules.Limit)
	{
		OddLocal::Tell(Who, TEXT("ARILAR ÇIKTI! Denize koş!"), ENotifySeverity::Danger);
		ABeeSwarm::After(GetWorld(), GetActorLocation() + FVector(0.0, 0.0, 15.0), Who);
		Destroy();
		return;
	}
	if (!Told.Contains(Who))
	{
		Told.Add(Who);
		OddLocal::Tell(Who, Hint);
	}
	else if (Anger >= Rules.Limit - 1.05f * Rules.BlowAnger)
	{
		if (!bWarned)
		{
			bWarned = true;
			OddLocal::Tell(Who, TEXT("Arılar kızıyor! Biraz bekle."), ENotifySeverity::Warning);
		}
	}
	else
	{
		bWarned = false;
	}
}

void ABeeNest::OnBlow(ACH_Prisoner* Chopper, bool bOnSparkle)
{
	Annoy(Chopper, bOnSparkle ? 0.f : FRYBeeRulesRow::Get().BlowAnger, TEXT("Ağaçta arı kovanı var! Parlayan noktaya vur, arılar kızmasın."));
}

void ABeeNest::OnSaw(ACH_Prisoner* Sawyer, float Seconds)
{
	Annoy(Sawyer, FRYBeeRulesRow::Get().SawAnger * FMath::Max(0.f, Seconds), TEXT("Ağaçta arı kovanı var! Ara vererek kes, arılar kızmasın."));
}

void ABeeNest::OnFell(ACH_Prisoner* Chopper)
{
	const FVector From = GetActorLocation();
	const FVector To = Chopper ? (Chopper->GetActorLocation() - From).GetSafeNormal2D() : GetActorForwardVector();
	if (ACaveOddity::Pop(GetWorld(), BeeLocal::HiveRow, From + GetActorForwardVector() * 12.0, To * 110.0 + FVector(0.0, 0.0, 60.0)))
	{
		OddLocal::Tell(Chopper, TEXT("Kovan sağlam düştü. Al ve birine fırlat!"), ENotifySeverity::Success);
	}
	Destroy();
}

void ABeeNest::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const FVector At = Hook->GetComponentLocation() + FVector(0.0, 0.0, 20.0);
	const bool bSeen = BeeLocal::EyesNear(this, At, BeeLocal::SeeNest);
	if (bSeen != bNear)
	{
		bNear = bSeen;
		Bees->SetVisibility(bSeen);
	}
	SetActorTickInterval(bSeen ? 0.f : 0.5f);
	if (!bSeen)
	{
		return;
	}
	const float Mood = GetAnger();
	const double Now = GetWorld()->GetTimeSeconds();
	// it hangs on its branch and swings a little after a blow; the angrier they are, the more it trembles
	SwingSpeed += (-420.f * Swing - 7.f * SwingSpeed) * FMath::Min(DeltaSeconds, 0.04f);
	Swing += SwingSpeed * FMath::Min(DeltaSeconds, 0.04f);
	const double Tremble = 1.6 * Mood * FMath::Sin(47.0 * Now);
	const FRotator Lean(0.35 * Swing, 0.0, 0.8 * Swing + Tremble);
	const FVector Hang(0.0, 0.0, 41.0); // the branch
	Hive->SetRelativeLocationAndRotation(Hang - Lean.RotateVector(Hang), Lean);

	static TArray<FVector> Places;
	static TArray<FVector> Before;
	Places.Reset();
	Before.Reset();
	const double Haste = 1.0 + 1.6 * Mood, Wide = 34.0 + 22.0 * Mood;
	for (int32 i = 0; i < BeeLocal::NestBees; ++i)
	{
		Places.Add(At + GetActorForwardVector() * 9.0 + BeeLocal::Orbit(i, BeeLocal::NestBees, Now, Haste) * Wide);
		Before.Add(At + GetActorForwardVector() * 9.0 + BeeLocal::Orbit(i, BeeLocal::NestBees, Now - 0.02, Haste) * Wide);
	}
	BeeLocal::Place(Bees, Places, Before, 1.15);

	if (Now >= NextHum && BeeLocal::EyesNear(this, At, 1400.0))
	{
		NextHum = Now + FMath::Lerp(3.4, 0.9, static_cast<double>(Mood)) * FMath::FRandRange(0.85, 1.2);
		if (USoundBase* Sound = URYTactileFX::FindSound(BeeLocal::HumSound))
		{
			URYTactileFX::Sound(this, Sound, ERYProcSfx::None, At, 0.35f + 0.65f * Mood, 0.95f + 0.35f * Mood);
		}
	}
}

// =====================================================================================================================
// The swarm
// =====================================================================================================================

ABeeSwarm::ABeeSwarm()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(15.f);
	PrimaryActorTick.bCanEverTick = true;
	Middle = CreateDefaultSubobject<USceneComponent>(TEXT("Middle"));
	RootComponent = Middle;
	Bees = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Bees"));
	BeeLocal::SetUp(Bees, Middle);
	Bees->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Game/Art/Props/Wild/SM_Wild_Bee.SM_Wild_Bee")).Object);
}

void ABeeSwarm::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ABeeSwarm, Where);
	DOREPLIFETIME(ABeeSwarm, Target);
	DOREPLIFETIME(ABeeSwarm, bLeaving);
}

ABeeSwarm* ABeeSwarm::Make(UWorld* World, const FVector& InWhere, float Seconds)
{
	if (!World || World->GetNetMode() == NM_Client)
	{
		return nullptr;
	}
	const FTransform At(InWhere);
	ABeeSwarm* Swarm = World->SpawnActorDeferred<ABeeSwarm>(StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Swarm)
	{
		Swarm->Where = InWhere;
		Swarm->Lasts = Seconds;
		Swarm->FinishSpawning(At);
	}
	return Swarm;
}

ABeeSwarm* ABeeSwarm::After(UWorld* World, const FVector& InWhere, APawn* Who)
{
	ABeeSwarm* Swarm = Make(World, InWhere, FRYBeeRulesRow::Get().ChaseSeconds);
	if (Swarm)
	{
		Swarm->Target = Who;
		Swarm->SwitchAt = FRYBeeRulesRow::Get().SwitchRest;
	}
	return Swarm;
}

ABeeSwarm* ABeeSwarm::Burst(UWorld* World, const FVector& InWhere, const ACH_Prisoner* By)
{
	ABeeSwarm* Swarm = Make(World, InWhere + FVector(0.0, 0.0, 40.0), FRYBeeRulesRow::Get().ThrownSeconds);
	if (Swarm)
	{
		Swarm->Thrower = By;
		Swarm->Follow(Swarm->FindSomebody(FRYBeeRulesRow::Get().FindReach, By));
		if (!Swarm->Target && By && FVector::Dist(By->GetActorLocation(), InWhere) < FRYBeeRulesRow::Get().FindReach)
		{
			Swarm->Follow(const_cast<ACH_Prisoner*>(By)); // nobody else there: his own bees
		}
	}
	return Swarm;
}

void ABeeSwarm::BeginPlay()
{
	Super::BeginPlay();
	Shown = Behind = GetActorLocation();
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	// the hive breaks: scraps of its paper, drops of honey
	URYTactileFX::Burst(this, Shown, FVector::UpVector, FRYBurstParams::Chips(FLinearColor(0.62f, 0.36f, 0.12f), 16));
	URYTactileFX::Burst(this, Shown, FVector::UpVector, FRYBurstParams::Chips(FLinearColor(0.85f, 0.42f, 0.03f), 8));
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Shown, 0.8f, 1.25f);
	if (USoundBase* Loop = URYTactileFX::FindSound(BeeLocal::SwarmSound))
	{
		static TWeakObjectPtr<USoundAttenuation> Far;
		if (!Far.IsValid())
		{
			Far = LoadObject<USoundAttenuation>(nullptr, BeeLocal::Attenuation);
		}
		Hum = UGameplayStatics::SpawnSoundAttached(Loop, Middle, NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset, true, 1.f, 1.f, 0.f, Far.Get());
	}
}

void ABeeSwarm::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority())
	{
		ServerTick(DeltaSeconds);
	}
	if (!IsActorBeingDestroyed() && URYTactileFX::ShowsCosmetics(this))
	{
		Draw(DeltaSeconds);
	}
}

bool ABeeSwarm::CanFollow(const APawn* Who) const
{
	if (!IsValid(Who))
	{
		return false;
	}
	if (const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Who))
	{
		return !Prisoner->IsAdminFlying() && !IsWet(Prisoner);
	}
	return Who->IsA<AAI_GuardPatrol>();
}

bool ABeeSwarm::IsWet(const APawn* Who) const
{
	const UCharacterMovementComponent* Move = Who ? Cast<UCharacterMovementComponent>(Who->GetMovementComponent()) : nullptr;
	return Who && ((Move && Move->IsSwimming()) || USeaWaterLibrary::IsPointInWater(this, Who->GetActorLocation() - FVector(0.0, 0.0, 40.0))); // up to the thighs
}

APawn* ABeeSwarm::FindSomebody(float Reach, const APawn* Except) const
{
	APawn* Best = nullptr;
	double BestFar = FMath::Square(Reach);
	auto Look = [&](APawn* Who)
	{
		const double Far = FVector::DistSquared(Who->GetActorLocation(), Where);
		if (Who != Except && Far < BestFar && CanFollow(Who))
		{
			Best = Who;
			BestFar = Far;
		}
	};
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		Look(*It);
	}
	for (TActorIterator<AAI_GuardPatrol> It(GetWorld()); It; ++It)
	{
		Look(*It);
	}
	return Best;
}

void ABeeSwarm::Follow(APawn* Who)
{
	if (Who == Target)
	{
		return;
	}
	Target = Who;
	Trail.Reset();
	WetFor = 0.f;
	SwitchAt = Age + FRYBeeRulesRow::Get().SwitchRest;
	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Who))
	{
		OddLocal::Tell(Prisoner, TEXT("Arılar peşinde! Denize koş!"), ENotifySeverity::Danger);
	}
	ForceNetUpdate();
}

void ABeeSwarm::Leave()
{
	if (!bLeaving)
	{
		bLeaving = true;
		SetLifeSpan(BeeLocal::LeaveSeconds);
		ForceNetUpdate();
	}
}

void ABeeSwarm::ServerTick(float DeltaSeconds)
{
	const FRYBeeRulesRow& Rules = FRYBeeRulesRow::Get();
	Age += DeltaSeconds;
	if (bLeaving)
	{
		return;
	}
	if (Age > Lasts)
	{
		Leave();
		return;
	}
	if (Target && !CanFollow(Target))
	{
		WetFor += DeltaSeconds;
		if (!IsWet(Target) || WetFor > 0.5f)
		{
			if (IsWet(Target))
			{
				OddLocal::Tell(Target, TEXT("Arılar suya giremiyor, vazgeçtiler."), ENotifySeverity::Success);
			}
			Leave();
			return;
		}
	}
	else
	{
		WetFor = 0.f;
	}
	if (Age < Rules.GatherSeconds)
	{
		return; // they come out and see who it was
	}
	if (Age >= NextLook)
	{
		NextLook = Age + 0.2f;
		if (!Target)
		{
			Follow(FindSomebody(0.6f * Rules.FindReach, nullptr)); // they hang about where the hive broke; whoever comes near has them
		}
		else if (Age >= SwitchAt)
		{
			APawn* Other = FindSomebody(Rules.SwitchReach, Target);
			if (Other && FVector::Dist(Other->GetActorLocation(), Where) < FVector::Dist(Target->GetActorLocation(), Where) + 70.0) // whoever is as near as he is
			{
				Follow(Other);
			}
		}
	}
	Fly(DeltaSeconds);
	if (Target && Age >= NextSting && FVector::Dist(Target->GetActorLocation() + FVector(0.0, 0.0, 30.0), Where) < Rules.StingReach)
	{
		NextSting = Age + Rules.StingEvery;
		Sting();
	}
}

void ABeeSwarm::Fly(float DeltaSeconds)
{
	if (!Target)
	{
		return;
	}
	const FVector Head = Target->GetActorLocation() + FVector(0.0, 0.0, 45.0);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(BeesSee), false, this);
	Params.AddIgnoredActor(Target);
	auto IsOpen = [&](const FVector& To)
	{
		return !GetWorld()->LineTraceTestByObjectType(Where, To, FCollisionObjectQueryParams(ECC_WorldStatic), Params);
	};
	bSeesHim = IsOpen(Head);
	if (bSeesHim)
	{
		Trail.Reset();
	}
	if (Trail.Num() == 0 || FVector::DistSquared(Trail.Last(), Head) > FMath::Square(120.0))
	{
		Trail.Add(Head);
	}
	if (Trail.Num() > 1 && FVector::DistSquared(Trail[0], Where) < FMath::Square(60.0))
	{
		Trail.RemoveAt(0);
	}
	const FVector Way = (bSeesHim ? Head : Trail[0]) - Where;
	const double Far = Way.Size(), Step = FRYBeeRulesRow::Get().Speed * DeltaSeconds;
	if (Far > 25.0)
	{
		Where = Where + Way / Far * FMath::Min(Step, Far - 20.0);
	}
}

void ABeeSwarm::Sting()
{
	const FRYBeeRulesRow& Rules = FRYBeeRulesRow::Get();
	++Stings;
	if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(Target))
	{
		Guard->RunFromBees(Where, Rules.GuardSeconds, Rules.GuardSpeed);
	}
	else if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Target))
	{
		if (!Prisoner->IsSeated() && !Prisoner->IsTased())
		{
			// he hops away from them: it costs him his way, never his feet
			const FVector Away = (Prisoner->GetActorLocation() - Where).GetSafeNormal2D(UE_SMALL_NUMBER, Prisoner->GetActorForwardVector());
			Prisoner->LaunchCharacter(Away.RotateAngleAxis(FMath::FRandRange(-75.0, 75.0), FVector::UpVector) * Rules.HopSide + FVector(0.0, 0.0, Rules.HopUp), false, true);
		}
	}
	Multicast_Sting(Target);
}

void ABeeSwarm::Multicast_Sting_Implementation(APawn* Who)
{
	if (!Who || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, Who->GetActorLocation() + FVector(0.0, 0.0, 60.0), 0.6f, FMath::FRandRange(0.72f, 0.85f));
	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Who); Prisoner && Prisoner->IsLocallyControlled())
	{
		URYTactileFX::CameraKick(Prisoner, FVector(0.0, 0.0, 2.0), FRotator(FMath::FRandRange(2.0, 4.0), FMath::FRandRange(-4.0, 4.0), FMath::FRandRange(-5.0, 5.0)));
		URYTactileFX::ScreenFlash(Prisoner, FLinearColor(1.f, 0.62f, 0.12f), 0.22f, 0.25f);
	}
}

void ABeeSwarm::Draw(float DeltaSeconds)
{
	ShownFor += DeltaSeconds;
	Shown = FMath::VInterpTo(Shown, Where, DeltaSeconds, 9.f);
	Behind = FMath::VInterpTo(Behind, Shown, DeltaSeconds, 3.2f);
	Middle->SetWorldLocation(Shown);
	Gone = bLeaving ? Gone + DeltaSeconds : 0.f;
	const double Out = FMath::Clamp(ShownFor / 0.7, 0.05, 1.0), Off = FMath::Clamp(Gone / BeeLocal::LeaveSeconds, 0.0, 1.0);
	TArray<FVector> Places;
	Places.Reserve(BeeLocal::SwarmBees);
	for (int32 i = 0; i < BeeLocal::SwarmBees; ++i)
	{
		// a cloud with a tail: some of them lag behind. None flies through his eyes: they keep some distance to their middle
		const FVector Ring = BeeLocal::Orbit(i, BeeLocal::SwarmBees, ShownFor, 2.4);
		const FVector Round = Ring.GetSafeNormal() * (38.0 + 46.0 * Ring.Size());
		const FVector Centre = FMath::Lerp(Shown, Behind, FMath::Square(FMath::Frac(0.618 * i)));
		Places.Add(Centre + Round * Out * (1.0 + 5.0 * Off) + FVector(0.0, 0.0, 520.0 * Off * Off * (0.6 + 0.8 * FMath::Frac(0.27 * i))));
	}
	BeeLocal::Place(Bees, Places, LastAt, 1.5 * (1.0 - FMath::Square(Off)));
	if (Hum)
	{
		const bool bAtHim = Target && FVector::DistSquared(Target->GetActorLocation(), Shown) < FMath::Square(220.0);
		Hum->SetPitchMultiplier(bAtHim ? 1.12f : 0.96f);
		Hum->SetVolumeMultiplier(static_cast<float>(1.0 - Off));
	}
}

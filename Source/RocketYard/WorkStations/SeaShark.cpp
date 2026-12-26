#include "WorkStations/SeaShark.h"

#include "AI_And_Events/AI_GuardPatrol.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_SeaJunk.h"
#include "Player/COMP_PrisonerWatch.h"
#include "ProceduralMeshComponent.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/FishSurgery.h"
#include "WorkStations/SeaCatch.h"

namespace SeaSharkLocal
{
	constexpr int32 MostStars = 5;
	/** After its time in the water it stays this long, so that every machine has seen and heard the splash */
	constexpr double AfterSplash = 0.8;

	void Tell(const ACH_Prisoner* Who, const FString& Line, ENotifySeverity Severity)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Line), Severity);
		}
	}

	float Part(double T, double Whole)
	{
		return Whole > 0.0 ? static_cast<float>(FMath::Clamp(T / Whole, 0.0, 1.0)) : 1.f;
	}

	float Smooth(float A) { return A * A * (3.f - 2.f * A); }

	/** Where the tail is T seconds after the wind-up began: 1 drawn back .. -1 all the way round. OutTakes: how much of the body the blow has */
	float TailOf(const FSeaSharkRow& R, double T, float& OutTakes)
	{
		constexpr double Calm = 0.5;
		OutTakes = 0.f;
		if (T < 0.0 || T > R.WindUpSeconds + R.SweepSeconds + Calm)
		{
			return 0.f;
		}
		if (T < R.WindUpSeconds)
		{
			const float A = Part(T, R.WindUpSeconds);
			OutTakes = FMath::Min(1.f, A * 5.f);
			return 1.f - FMath::Cube(1.f - A) + 0.05f * A * static_cast<float>(FMath::Sin(T * 55.0)); // it trembles before it lets go
		}
		if (T < R.WindUpSeconds + R.SweepSeconds)
		{
			OutTakes = 1.f;
			return FMath::Lerp(1.f, -1.f, Smooth(Part(T - R.WindUpSeconds, R.SweepSeconds)));
		}
		const float A = Part(T - R.WindUpSeconds - R.SweepSeconds, Calm);
		OutTakes = 1.f - A;
		return -FMath::Square(1.f - A) * FMath::Cos(A * 8.f);
	}

	USoundBase* SplashSound() { return URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SC_Fish_Splash.SC_Fish_Splash")); }
	USoundBase* WhackSound() { return URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SC_Mole_Whack.SC_Mole_Whack")); }
}

const FSeaSharkRow& FSeaSharkRow::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	static bool bTried = false;
	if (!Kept.IsValid() && !bTried)
	{
		UDataTable* Loaded = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_SeaShark.DT_SeaShark"));
		bTried = Loaded == nullptr; // asked for every frame: a missing table is not looked for again
		if (Loaded)
		{
			Loaded->AddToRoot();
		}
		Kept = Loaded;
	}
	const UDataTable* Table = Kept.Get();
	const FSeaSharkRow* Found = Table && Table->GetRowStruct() == StaticStruct() ? Table->FindRow<FSeaSharkRow>(TEXT("Default"), TEXT("SeaShark"), false) : nullptr;
	static const FSeaSharkRow Built;
	return Found ? *Found : Built;
}

ASeaShark::ASeaShark()
{
	bReplicates = true;
	SetReplicateMovement(false); // every machine moves it by State and the server's clock
	SetNetUpdateFrequency(20.f);
	PrimaryActorTick.bCanEverTick = true;

	Base = CreateDefaultSubobject<USceneComponent>(TEXT("Base"));
	SetRootComponent(Base);
	Base->SetMobility(EComponentMobility::Movable);

	const FSeaSharkRow Usual;
	Core = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Core"));
	Core->SetupAttachment(Base);
	Core->InitCapsuleSize(Usual.BodyRadius, Usual.HalfLength);
	Core->SetRelativeLocationAndRotation(FVector(0.0, 0.0, Usual.BodyRadius), FRotator(90.f, 0.f, 0.f));
	Core->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Core->SetCollisionObjectType(ECC_WorldDynamic);
	Core->SetCollisionResponseToAllChannels(ECR_Ignore);
	Core->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Core->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Core->CanCharacterStepUpOn = ECB_No;
	Core->SetWalkableSlopeOverride(FWalkableSlopeOverride(WalkableSlope_Unwalkable, 0.f));
	Core->SetCanEverAffectNavigation(false);
	Core->SetGenerateOverlapEvents(false);

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Base);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetGenerateOverlapEvents(false);
	Body->SetCanEverAffectNavigation(false);
	Body->SetBoundsScale(1.6f); // the material bends the tail out of the mesh's own bounds

	Stars = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Stars"));
	Stars->SetupAttachment(Base);
	Stars->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Stars->SetGenerateOverlapEvents(false);
	Stars->SetCanEverAffectNavigation(false);
	Stars->SetCastShadow(false);
	Stars->SetVisibility(false);
}

void ASeaShark::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASeaShark, State);
	DOREPLIFETIME(ASeaShark, TailSwing);
	DOREPLIFETIME(ASeaShark, WeightKg);
}

void ASeaShark::BeginPlay()
{
	Super::BeginPlay();
	if (!HasAuthority())
	{
		ApplyPhase();
	}
}

void ASeaShark::OnRep_State()
{
	ApplyPhase();
}

double ASeaShark::ServerNow() const
{
	const AGameStateBase* GS = GetWorld()->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

float ASeaShark::BodySize() const
{
	return FRYSeaCatch::SizeOf(ESeaCatchType::Shark, WeightKg);
}

float ASeaShark::GetStrength() const
{
	return 1.f - 0.65f * FMath::Min(1.f, static_cast<float>(State.Hits) / FMath::Max<int32>(1, State.Needed));
}

FTransform ASeaShark::OnItsBack() const
{
	const float Size = BodySize();
	return FTransform(FRotator(0.f, 0.f, 180.f), FVector(0.0, 0.0, FSeaSharkRow::Get().BackHeight * Size), FVector(Size))
		* FTransform(FRotator(State.Pitch, State.Yaw, 0.f), State.Spot);
}

// ---------------------------------------------------------------------------------------------------------------------
// The ground

bool ASeaShark::DryGround(const FVector& At, FVector& OutGround) const
{
	OutGround = At;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SharkGround), false, this);
	FHitResult Hit;
	for (int32 i = 0; i < 4; ++i)
	{
		if (!GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0.0, 0.0, 90.0), At - FVector(0.0, 0.0, 200.0), ECC_Visibility, Params))
		{
			return false;
		}
		if (!Hit.GetActor() || !Hit.GetActor()->IsA<APawn>())
		{
			OutGround = Hit.ImpactPoint;
			return !USeaWaterLibrary::IsPointInWater(this, Hit.ImpactPoint - FVector(0.0, 0.0, 8.0));
		}
		Params.AddIgnoredActor(Hit.GetActor());
	}
	return false;
}

void ASeaShark::LieOn(const FVector& Near, float Yaw, float& OutZ, float& OutPitch) const
{
	const double Half = FSeaSharkRow::Get().HalfLength * BodySize() * 0.7;
	const FVector Along = FRotator(0.f, Yaw, 0.f).Vector();
	FVector Middle, Nose, Tail;
	const bool bMiddle = DryGround(Near, Middle);
	const double Under = bMiddle ? Middle.Z : Near.Z;
	const bool bNose = DryGround(FVector(Near.X, Near.Y, Under) + Along * Half, Nose);
	const bool bTail = DryGround(FVector(Near.X, Near.Y, Under) - Along * Half, Tail);
	const double NoseZ = bNose ? Nose.Z : Under; // over the edge of a pier it sticks out straight
	const double TailZ = bTail ? Tail.Z : Under;
	OutZ = static_cast<float>(FMath::Max(Under, (NoseZ + TailZ) * 0.5));
	OutPitch = FMath::Clamp(static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(NoseZ - TailZ, Half * 2.0))), -35.f, 35.f);
}

bool ASeaShark::FitsAt(const FVector& Middle, float Yaw) const
{
	const double Half = FSeaSharkRow::Get().HalfLength * BodySize() * 0.9;
	const FVector Along = FRotator(0.f, Yaw, 0.f).Vector();
	const FVector Across = FRotator(0.f, Yaw + 90.f, 0.f).Vector() * 38.0;
	FVector Nose, Tail, Left, Right;
	if (!DryGround(Middle + Along * Half, Nose) || !DryGround(Middle - Along * Half, Tail) || !DryGround(Middle + Across, Right) || !DryGround(Middle - Across, Left)
		|| FMath::Abs(Nose.Z - Middle.Z) > 70.0 || FMath::Abs(Tail.Z - Middle.Z) > 70.0 || FMath::Abs((Nose.Z + Tail.Z) * 0.5 - Middle.Z) > 30.0
		|| FMath::Abs(Left.Z - Right.Z) > 40.0)
	{
		return false;
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SharkFits), false, this);
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		Params.AddIgnoredActor(*It); // people are pushed aside
	}
	const float Slope = static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(Nose.Z - Tail.Z, Half * 2.0)));
	return !GetWorld()->OverlapBlockingTestByChannel(Middle + FVector(0.0, 0.0, 48.0), FRotator(Slope, Yaw, 0.f).Quaternion(), ECC_WorldStatic,
		FCollisionShape::MakeBox(FVector(Half, 26.0, 16.0)), Params);
}

void ASeaShark::FindSpot(const ACH_Prisoner& Angler, const FVector& Ashore)
{
	const FVector Feet = Angler.GetActorLocation() - FVector(0.0, 0.0, Angler.GetSimpleCollisionHalfHeight());
	FVector Front = (SeaSpot - Feet).GetSafeNormal2D();
	if (Front.IsNearlyZero())
	{
		Front = Angler.GetActorForwardVector().GetSafeNormal2D();
	}
	const float Near = FSeaSharkRow::Get().LandNear;
	// Before him first, then further and further round him. It lies across his view if it can, else with the head to him and not the tail
	const float Turns[] = { 0.f, 30.f, -30.f, 60.f, -60.f, 90.f, -90.f, 120.f, -120.f, 150.f, -150.f, 180.f };
	const float Lies[] = { 90.f, 120.f, 240.f, 150.f, 210.f, 180.f };
	const float Fars[] = { 1.f, 0.92f, 1.09f, 0.78f, 1.25f };
	const float Flip = FMath::RandBool() ? 1.f : -1.f;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SharkInSight), false, this);
	Params.AddIgnoredActor(&Angler);
	FVector Middle;
	for (const float Far : Fars)
	{
		for (const float Turn : Turns)
		{
			const FVector Way = Front.RotateAngleAxis(Turn * Flip, FVector::UpVector);
			if (!DryGround(Feet + Way * (Near * Far), Middle) || FMath::Abs(Middle.Z - Feet.Z) > 130.0
				|| GetWorld()->LineTraceTestByChannel(Angler.GetActorLocation(), Middle + FVector(0.0, 0.0, 70.0), ECC_Visibility, Params))
			{
				continue;
			}
			for (const float Lie : Lies)
			{
				const float Yaw = static_cast<float>(FRotator::NormalizeAxis(Way.Rotation().Yaw + Lie * Flip));
				if (FitsAt(Middle, Yaw))
				{
					State.Yaw = Yaw;
					float Z = 0.f;
					LieOn(Middle, Yaw, Z, State.Pitch);
					State.Spot = FVector(Middle.X, Middle.Y, Z);
					return;
				}
			}
		}
	}
	// No room for all of it: before his feet, along whatever ground there is
	DryGround(Ashore, Middle);
	const double Half = FSeaSharkRow::Get().HalfLength * BodySize() * 0.8;
	int32 Best = -1;
	for (int32 i = 0; i < 6; ++i)
	{
		const float Yaw = static_cast<float>(Front.Rotation().Yaw) + 90.f + i * 30.f;
		const FVector Along = FRotator(0.f, Yaw, 0.f).Vector();
		FVector End;
		int32 Dry = 0;
		for (const double Off : { -Half, -Half * 0.5, Half * 0.5, Half })
		{
			Dry += DryGround(Middle + Along * Off, End) && FMath::Abs(End.Z - Middle.Z) < 60.0 ? 1 : 0;
		}
		if (Dry > Best)
		{
			Best = Dry;
			State.Yaw = static_cast<float>(FRotator::NormalizeAxis(Yaw));
		}
	}
	float Z = 0.f;
	LieOn(Middle, State.Yaw, Z, State.Pitch);
	State.Spot = FVector(Middle.X, Middle.Y, Z);
}

double ASeaShark::FindWay()
{
	FVector At = State.Spot;
	FVector Way = (SeaSpot - At).GetSafeNormal2D();
	if (Way.IsNearlyZero())
	{
		Way = GetActorForwardVector().GetSafeNormal2D();
	}
	constexpr double Step = 40.0;
	const double Most = FVector::Dist2D(SeaSpot, At) + 600.0;
	FVector Next;
	for (double Gone = 0.0; Gone < Most && DryGround(At + Way * Step, Next); Gone += Step)
	{
		At = Next;
	}
	State.Edge = At;
	State.Dive = At + Way * (FSeaSharkRow::Get().HalfLength * BodySize() + 110.0);
	State.Dive.Z = FMath::Min(At.Z, static_cast<double>(SurfaceZ)) - 100.0;
	State.ToYaw = static_cast<float>(Way.Rotation().Yaw);
	return FVector::Dist2D(State.Spot, State.Edge);
}

// ---------------------------------------------------------------------------------------------------------------------
// The server

ASeaShark* ASeaShark::Land(ACH_Prisoner& Angler, const FVector& From, const FVector& Ashore, const FVector& Sea, float WaterZ, float Kg)
{
	UWorld* World = Angler.GetWorld();
	if (!World || !Angler.HasAuthority())
	{
		return nullptr;
	}
	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ASeaShark* Shark = World->SpawnActor<ASeaShark>(ASeaShark::StaticClass(), From, FRotator::ZeroRotator, SpawnParams);
	if (!Shark)
	{
		return nullptr;
	}
	Shark->Catcher = &Angler;
	Shark->SeaSpot = Sea;
	Shark->SurfaceZ = WaterZ;
	Shark->WeightKg = Kg;
	Shark->State.From = From;
	Shark->FindSpot(Angler, Ashore);
	Shark->SetPhase(ESeaSharkPhase::Leaping, FSeaSharkRow::Get().LeapSeconds);
	return Shark;
}

void ASeaShark::SetPhase(ESeaSharkPhase Phase, float Seconds, bool bKeepClock)
{
	const double Now = ServerNow();
	State.Phase = Phase;
	State.Seconds = Seconds;
	State.Since = bKeepClock ? State.Since : Now;
	ApplyPhase();
	Place(Now);
	ForceNetUpdate();
}

void ASeaShark::TickRules(double Now)
{
	const FSeaSharkRow& R = FSeaSharkRow::Get();
	const double T = Now - State.Since;
	switch (State.Phase)
	{
	case ESeaSharkPhase::Leaping:
		if (T >= State.Seconds)
		{
			Crash();
		}
		return;

	case ESeaSharkPhase::Thrashing:
	{
		if (T >= State.Seconds)
		{
			const double Far = FindWay(); // from Spot; the turn it had made is part of the way
			State.Yaw = static_cast<float>(GetActorRotation().Yaw);
			SetPhase(ESeaSharkPhase::Fleeing, FMath::Max(R.FleeSeconds, static_cast<float>(Far) / FMath::Max(50.f, R.FleeSpeed) + R.DiveSeconds));
			TellNear(TEXT("Köpekbalığı kaçıyor! Suya varmadan bir tane daha patlat!"), ENotifySeverity::Danger);
			return;
		}
		if (Now >= NextPushAt)
		{
			NextPushAt = Now + 0.2;
			PushOut(false);
		}
		const double Blow = Now - TailSwing.At;
		if (bBlowDue && Blow >= R.WindUpSeconds + R.SweepSeconds * 0.5)
		{
			bBlowDue = false;
			TailHits();
		}
		if (Now >= NextSwingAt && T < State.Seconds - R.WindUpSeconds - R.SweepSeconds - 0.1)
		{
			TailSwing.Serial = static_cast<uint8>(TailSwing.Serial % 250 + 1); // never 0: that is "none yet"
			TailSwing.Side = static_cast<int8>(FMath::RandBool() ? 1 : -1);
			TailSwing.At = Now;
			bBlowDue = true;
			NextSwingAt = Now + FMath::FRandRange(R.SwingEveryMin, FMath::Max(R.SwingEveryMin, R.SwingEveryMax));
			ForceNetUpdate(); // the warning must not come late
		}
		else if (Now >= NextSnapAt && Blow > R.WindUpSeconds + R.SweepSeconds + 0.2)
		{
			NextSnapAt = Now + R.SnapEvery;
			Snap();
		}
		return;
	}

	case ESeaSharkPhase::Fleeing:
		if (T < State.Seconds - R.DiveSeconds)
		{
			if (Now >= NextPushAt)
			{
				NextPushAt = Now + 0.1;
				PushOut(false);
			}
		}
		else if (T >= State.Seconds && !bGone)
		{
			bGone = true;
			TellNear(TEXT("Köpekbalığı denize döndü. Giderken sana güldü."), ENotifySeverity::Warning);
		}
		if (T >= State.Seconds + SeaSharkLocal::AfterSplash)
		{
			Destroy();
		}
		return;

	case ESeaSharkPhase::Surgery:
		if (!Operation.IsValid())
		{
			SurgeryOver(false); // the surgeon is gone and nobody said so
		}
		return;

	case ESeaSharkPhase::Out:
	case ESeaSharkPhase::Opened:
		if (Now >= LiesUntil)
		{
			FindWay();
			SetPhase(ESeaSharkPhase::Sliding, R.SlideSeconds);
		}
		return;

	case ESeaSharkPhase::Sliding:
		if (T >= State.Seconds + SeaSharkLocal::AfterSplash)
		{
			Destroy();
		}
		return;
	}
}

void ASeaShark::Crash()
{
	const FSeaSharkRow& R = FSeaSharkRow::Get();
	int32 People = 0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		People += It->GetController() && !It->IsAdminSpectating() && FVector::Dist(It->GetActorLocation(), State.Spot) < R.MateRange ? 1 : 0;
	}
	State.Hits = 0;
	State.Needed = static_cast<uint8>(FMath::Clamp(R.Punches + FMath::Max(0, People - 1) * R.PunchesPerMate, 1, FMath::Clamp(R.MostPunches, 1, 200)));
	const double Now = ServerNow();
	NextSwingAt = Now + 1.4; // a moment to see what it is
	NextSnapAt = Now + 0.8;
	SetPhase(ESeaSharkPhase::Thrashing, R.ThrashSeconds);
	PushOut(true);
	UCOMP_PrisonerWatch::MakeNoise(this, Catcher.Get(), State.Spot, ERYNoise::LineSnap, R.Noise);
	TellNear(FString::Printf(TEXT("KÖPEKBALIĞI! %s ile yumrukla, yoksa denize kaçar. Kuyruğundan uzak dur!"), *RYUseKeys::Tag(ERYUse::Hold)), ENotifySeverity::Danger);
}

void ASeaShark::TailHits()
{
	const FSeaSharkRow& R = FSeaSharkRow::Get();
	const float Size = BodySize();
	const FVector Tail(-R.HalfLength * Size * 0.5, 0.0, 0.0);
	const FTransform Here = GetActorTransform();
	const FVector Sweep = GetActorRightVector().GetSafeNormal2D() * -static_cast<double>(TailSwing.Side);
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		// Only behind the middle of the body: the half circle the tail goes through
		const FVector Off = Here.InverseTransformPositionNoScale(It->GetActorLocation());
		if (Off.X > -10.0 || FMath::Abs(Off.Z) > 160.0 || FVector::Dist2D(Off, Tail) > R.TailReach * Size)
		{
			continue;
		}
		const FVector Away = Here.TransformVectorNoScale(Off - Tail).GetSafeNormal2D();
		const FVector Fly = (Sweep * 0.75 + Away * 0.65).GetSafeNormal2D() * R.TailThrow + FVector(0.0, 0.0, R.TailLift);
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(*It))
		{
			// Fling: on a guest's own machine the fall would stop his flight otherwise
			UCOMP_SeaJunk* Flight = Prisoner->GetSeaJunk();
			if (!Flight || !Flight->Fling(Fly, R.KnockSeconds, TEXT("Kuyruğu yedin! Kafasından ya da yanından yanaş.")))
			{
				continue;
			}
			Multicast_Whacked(Prisoner, Prisoner->GetActorLocation());
		}
		else if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(*It); Guard && Guard->GetDownPhase() == 0)
		{
			Guard->Multicast_PlayTripAndFall();
			Guard->LaunchCharacter(Fly * 0.8, true, true);
			Multicast_Whacked(nullptr, Guard->GetActorLocation());
		}
	}
}

void ASeaShark::Snap()
{
	const FSeaSharkRow& R = FSeaSharkRow::Get();
	const double Nose = R.HalfLength * BodySize();
	const FTransform Here = GetActorTransform();
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(*It);
		const FVector Off = Here.InverseTransformPositionNoScale(It->GetActorLocation());
		if (Off.X < Nose - 10.0 || Off.X > Nose + R.SnapReach + It->GetSimpleCollisionRadius() || FMath::Abs(Off.Y) > 60.0 || FMath::Abs(Off.Z) > 160.0
			|| (Prisoner && (Prisoner->IsTased() || Prisoner->IsSeated() || Prisoner->IsAdminFlying())))
		{
			continue;
		}
		const FVector Away = (GetActorForwardVector().GetSafeNormal2D() + GetActorRightVector().GetSafeNormal2D() * (Off.Y < 0.0 ? -0.35 : 0.35)).GetSafeNormal2D();
		It->LaunchCharacter(Away * R.SnapThrow + FVector(0.0, 0.0, 120.0), true, true);
		SeaSharkLocal::Tell(Prisoner, TEXT("HAART! Ağzının önünde durma."), ENotifySeverity::Warning);
	}
	Multicast_Snapped();
}

void ASeaShark::PushOut(bool bCrash)
{
	const FSeaSharkRow& R = FSeaSharkRow::Get();
	const float Size = BodySize();
	const FTransform Here = GetActorTransform();
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(*It);
		if (Prisoner && (Prisoner->IsSeated() || Prisoner->IsAdminFlying()))
		{
			continue;
		}
		const FVector Off = Here.InverseTransformPositionNoScale(It->GetActorLocation());
		const double Feet = Off.Z - It->GetSimpleCollisionHalfHeight();
		const double Wide = R.BodyRadius * Size + It->GetSimpleCollisionRadius();
		const double Long = R.HalfLength * Size + It->GetSimpleCollisionRadius() + (State.Phase == ESeaSharkPhase::Fleeing ? 25.0 : -12.0);
		// Leaning against it is not being in it; standing on its back is
		if (FMath::Abs(Off.X) > Long || FMath::Abs(Off.Y) > Wide - (bCrash ? 0.0 : 14.0) || Feet > R.BodyRadius * Size * 2.0 + 15.0 || Feet < -150.0)
		{
			continue;
		}
		const double Side = Off.Y < 0.0 ? -1.0 : 1.0;
		const FVector Right = Here.GetUnitAxis(EAxis::Y).GetSafeNormal2D();
		if (bCrash)
		{
			// Beside it at once, on the other side when there is no room on his
			for (const double Way : { Side, -Side })
			{
				const FVector Free = It->GetActorLocation() + Right * (Way * (Wide + 10.0) - Off.Y) + FVector(0.0, 0.0, 6.0);
				if (It->TeleportTo(Free, It->GetActorRotation()))
				{
					break;
				}
			}
		}
		It->LaunchCharacter(Right * (Side * (bCrash ? 420.0 : 300.0)) + FVector(0.0, 0.0, bCrash ? 200.0 : 110.0), true, true);
	}
}

void ASeaShark::Punch(ACH_Prisoner* Who, const FVector& At)
{
	// AGENTS.md 5. Who: the prisoner whose own shove hit it. How far: the server's own trace (ShoveRange). How often: the shove's 0.9 seconds
	if (!HasAuthority() || !Who)
	{
		return;
	}
	const bool bFights = State.Phase == ESeaSharkPhase::Thrashing
		|| (State.Phase == ESeaSharkPhase::Fleeing && ServerNow() - State.Since < State.Seconds - FSeaSharkRow::Get().DiveSeconds);
	if (!bFights && State.Phase != ESeaSharkPhase::Out)
	{
		return;
	}
	if (Who->GetCarriedActor() || Who->GetHeldFloppingFish())
	{
		SeaSharkLocal::Tell(Who, TEXT("Ellerin dolu, yumruk atamazsın!"), ENotifySeverity::Warning);
		return;
	}
	Multicast_Punched(Who, At);
	if (!bFights)
	{
		SeaSharkLocal::Tell(Who, TEXT("Adam bayıldı, vurma artık!"), ENotifySeverity::Info);
		return;
	}
	State.Hits = static_cast<uint8>(FMath::Min<int32>(State.Hits + 1, State.Needed));
	if (State.Hits >= State.Needed)
	{
		KnockOut(Who);
	}
	else
	{
		ForceNetUpdate();
	}
}

void ASeaShark::KnockOut(ACH_Prisoner* Who)
{
	// Where it is now, also on its way to the sea
	State.Spot = GetActorLocation();
	State.Yaw = static_cast<float>(GetActorRotation().Yaw);
	State.Pitch = static_cast<float>(GetActorRotation().Pitch);
	bBlowDue = false;
	LiesUntil = ServerNow() + FSeaSharkRow::Get().OutSeconds;
	SetPhase(ESeaSharkPhase::Out, 0.7f);
	const FString Name = Who->GetPlayerState() ? Who->GetPlayerState()->GetPlayerName() : FString(TEXT("Biri"));
	TellNear(FString::Printf(TEXT("%s köpekbalığını bayılttı! %s ile karnını aç."), *Name, *RYUseKeys::Tag(ERYUse::Use)), ENotifySeverity::Success);
}

void ASeaShark::Interact_Implementation(AController* Interactor)
{
	// AGENTS.md 5. Who: any prisoner on his feet with a free hand (CanBegin). How far: his look hit it on the server, and it is measured again.
	// How often: one operation at a time, and it is opened only once
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!HasAuthority() || !Who || Who->IsTased() || Who->IsSeated())
	{
		return;
	}
	if (State.Phase == ESeaSharkPhase::Thrashing || State.Phase == ESeaSharkPhase::Fleeing)
	{
		SeaSharkLocal::Tell(Who, FString::Printf(TEXT("Uyanıkken olmaz! Önce %s ile bayılt."), *RYUseKeys::Tag(ERYUse::Hold)), ENotifySeverity::Warning);
		return;
	}
	const double Now = ServerNow();
	if (State.Phase != ESeaSharkPhase::Out || Now - State.Since < 0.8)
	{
		return;
	}
	const FVector Off = GetActorTransform().InverseTransformPositionNoScale(Who->GetActorLocation());
	const double Along = FMath::Max(0.0, FMath::Abs(Off.X) - FSeaSharkRow::Get().HalfLength * BodySize());
	if (FMath::Square(Along) + FMath::Square(Off.Y) + FMath::Square(Off.Z) > FMath::Square(300.0))
	{
		return;
	}
	if (!AFishSurgery::CanBegin(Who))
	{
		SeaSharkLocal::Tell(Who, Who->GetCharacterMovement()->IsMovingOnGround() ? FString(TEXT("Neşter için iki elin de boş olmalı!")) : AFishSurgery::WhyNot(), ENotifySeverity::Warning);
		return;
	}
	AFishSurgery* Begun = AFishSurgery::BeginWithShark(Who, OnItsBack(), WeightKg);
	if (!Begun)
	{
		return;
	}
	Operation = Begun;
	SetPhase(ESeaSharkPhase::Surgery, State.Seconds, true);
	Begun->OnOver.AddUObject(this, &ASeaShark::SurgeryOver);
}

void ASeaShark::SurgeryOver(bool bOpened)
{
	if (State.Phase != ESeaSharkPhase::Surgery)
	{
		return;
	}
	const double Now = ServerNow();
	Operation.Reset();
	if (bOpened)
	{
		State.bOpened = true;
		LiesUntil = Now + FSeaSharkRow::Get().OpenedSeconds;
		SetPhase(ESeaSharkPhase::Opened, 0.f);
		return;
	}
	LiesUntil = FMath::Max(LiesUntil, Now + 20.0); // time for another try
	SetPhase(ESeaSharkPhase::Out, State.Seconds, true);
}

void ASeaShark::TellNear(const FString& Line, ENotifySeverity Severity) const
{
	const double Far = FSeaSharkRow::Get().MateRange * 1.25;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (*It == Catcher.Get() || FVector::Dist(It->GetActorLocation(), GetActorLocation()) < Far)
		{
			SeaSharkLocal::Tell(*It, Line, Severity);
		}
	}
}

FText ASeaShark::GetInteractPrompt_Implementation() const
{
	switch (State.Phase)
	{
	case ESeaSharkPhase::Thrashing:
	case ESeaSharkPhase::Fleeing:
		return RYUseKeys::Line(ERYUse::Hold, TEXT("YUMRUKLA")); // the shove's key
	case ESeaSharkPhase::Out:
		return RYUseKeys::Line(ERYUse::Use, TEXT("KARNINI NEŞTERLE AÇ"));
	default:
		return FText::GetEmpty();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Every machine

void ASeaShark::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = ServerNow();
	if (HasAuthority())
	{
		TickRules(Now);
		if (IsActorBeingDestroyed())
		{
			return;
		}
	}
	const bool bShows = URYTactileFX::ShowsCosmetics(this);
	if (IsLying() && Now > AwakeUntil)
	{
		// Out cold: only the stars go round, and not even those where nobody looks
		const bool bSeen = bShows && StarsShown > 0 && WasRecentlyRendered(0.6f);
		SetActorTickInterval(bSeen ? 0.f : 0.25f);
		if (bSeen)
		{
			Stars->SetRelativeRotation(FRotator(8.f, static_cast<float>(FMath::Fmod(Now * 150.0, 360.0)), 0.f));
		}
		return;
	}
	Strength = FMath::FInterpTo(Strength, GetStrength(), DeltaSeconds, 5.f);
	Place(Now);
	if (bShows)
	{
		Draw(Now, DeltaSeconds);
	}
}

void ASeaShark::SetSolid(bool bSolid)
{
	const ECollisionEnabled::Type Wanted = bSolid ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision;
	if (Core->GetCollisionEnabled() != Wanted)
	{
		Core->SetCollisionEnabled(Wanted);
	}
}

void ASeaShark::ShowMesh()
{
	const FSeaCatchRow& Looks = FRYSeaCatch::Get(ESeaCatchType::Shark);
	UStaticMesh* Mesh = State.bOpened && Looks.OpenMesh ? Looks.OpenMesh.Get() : Looks.Mesh.Get();
	bStandIn = Mesh == nullptr;
	if (bStandIn)
	{
		Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	}
	if (!Mesh || Body->GetStaticMesh() == Mesh)
	{
		return;
	}
	Skins.Reset();
	Body->EmptyOverrideMaterials();
	Body->SetStaticMesh(Mesh);
	if (bStandIn)
	{
		URYTactileFX::Paint(Body, FLinearColor(0.16f, 0.24f, 0.32f));
		return;
	}
	for (int32 i = 0; i < Body->GetNumMaterials(); ++i)
	{
		if (Body->GetMaterial(i))
		{
			if (UMaterialInstanceDynamic* Skin = Body->CreateDynamicMaterialInstance(i))
			{
				Skins.Add(Skin);
			}
		}
	}
}

void ASeaShark::ApplyPhase()
{
	const int32 Wanted = static_cast<int32>(State.Phase);
	if (ShownPhase == Wanted)
	{
		return;
	}
	ShownPhase = Wanted;
	const double Now = ServerNow();
	const bool bFresh = Now - State.Since < 1.0; // not for one who has just joined
	AwakeUntil = Now + 1.8;
	SetActorTickInterval(0.f);
	LastBeat = 0;
	bSplashed = false;

	const FSeaSharkRow& R = FSeaSharkRow::Get();
	const float Size = BodySize();
	Core->SetCapsuleSize(R.BodyRadius * Size, R.HalfLength * Size * 0.95f);
	Core->SetRelativeLocation(FVector(0.0, 0.0, R.BodyRadius * Size));
	Core->SetCollisionResponseToChannel(ECC_Visibility, State.Phase == ESeaSharkPhase::Surgery ? ECR_Ignore : ECR_Block);
	SetSolid(State.Phase != ESeaSharkPhase::Leaping && State.Phase != ESeaSharkPhase::Sliding);

	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	ShowMesh();
	Body->SetVisibility(State.Phase != ESeaSharkPhase::Surgery);
	if (!bFresh)
	{
		return;
	}
	const FVector Head = State.Spot + FRotator(State.Pitch, State.Yaw, 0.f).RotateVector(FVector(R.HalfLength * Size * 0.7, 0.0, 40.0));
	switch (State.Phase)
	{
	case ESeaSharkPhase::Leaping:
		SplashAt(State.From, 1.f);
		break;
	case ESeaSharkPhase::Thrashing:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, State.Spot, 1.f, 0.45f);
		URYTactileFX::Sound(this, SeaSharkLocal::WhackSound(), ERYProcSfx::Thud, State.Spot, 1.f, 0.5f);
		SplashAt(State.Spot, 0.7f);
		URYTactileFX::Puff(this, State.Spot, FVector::UpVector, FLinearColor(0.62f, 0.52f, 0.40f), 2.f);
		URYTactileFX::ShakeNearby(this, State.Spot, 1600.f, 1.3f);
		Squash.Kick(9.f);
		break;
	case ESeaSharkPhase::Fleeing:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, State.Spot, 1.f, 0.8f);
		break;
	case ESeaSharkPhase::Out:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, Head, 0.8f, 0.45f); // the air goes out of it
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, State.Spot, 0.9f, 0.6f);
		URYTactileFX::Puff(this, State.Spot, FVector::UpVector, FLinearColor(0.62f, 0.52f, 0.40f), 1.3f);
		URYTactileFX::ShakeNearby(this, State.Spot, 800.f, 0.6f);
		break;
	default:
		break;
	}
}

void ASeaShark::Place(double Now)
{
	const FSeaSharkRow& R = FSeaSharkRow::Get();
	const double T = Now - State.Since;
	FVector At = State.Spot;
	FRotator Lies(State.Pitch, State.Yaw, 0.f);
	switch (State.Phase)
	{
	case ESeaSharkPhase::Leaping:
	{
		const float A = SeaSharkLocal::Part(T, State.Seconds);
		At = FMath::Lerp(State.From, State.Spot, static_cast<double>(A)) + FVector(0.0, 0.0, FMath::Sin(A * PI) * R.LeapHeight);
		Lies.Pitch = FMath::Lerp(60.f, State.Pitch - 20.f, A);
		break;
	}
	case ESeaSharkPhase::Thrashing:
		Lies.Yaw += FMath::Sin(T * 0.9) * 16.0 * Strength;
		break;

	case ESeaSharkPhase::Fleeing:
	case ESeaSharkPhase::Sliding:
	{
		const bool bSlides = State.Phase == ESeaSharkPhase::Sliding;
		const double Crawl = FMath::Max(0.1, static_cast<double>(State.Seconds - R.DiveSeconds));
		const float A = SeaSharkLocal::Part(T, Crawl);
		if (!bSlides)
		{
			Lies.Yaw = State.Yaw + FMath::FindDeltaAngleDegrees(State.Yaw, State.ToYaw) * SeaSharkLocal::Smooth(FMath::Min(1.f, A / 0.45f));
		}
		if (T < Crawl)
		{
			At = FMath::Lerp(State.Spot, State.Edge, static_cast<double>(bSlides ? A * A : A));
			float Z = 0.f;
			float Slope = 0.f;
			LieOn(At, static_cast<float>(Lies.Yaw), Z, Slope);
			At.Z = Z;
			Lies.Pitch = Slope;
		}
		else
		{
			const float B = SeaSharkLocal::Part(T - Crawl, R.DiveSeconds);
			At = FMath::Lerp(State.Edge, State.Dive, static_cast<double>(B)) + FVector(0.0, 0.0, bSlides ? 0.0 : FMath::Sin(B * PI) * 90.0);
			Lies.Pitch = bSlides ? 0.f : FMath::Lerp(25.f, -55.f, B);
			SetSolid(false);
		}
		break;
	}
	default:
		break;
	}
	SetActorLocationAndRotation(At, Lies);
}

void ASeaShark::Draw(double Now, float DeltaSeconds)
{
	const FSeaSharkRow& R = FSeaSharkRow::Get();
	const double T = Now - State.Since;
	const float Size = BodySize();
	float Bend = 0.f; // cm, the material's Swing
	float Lift = R.BellyHeight * Size;
	float Hop = 0.f;
	FRotator Turn = FRotator::ZeroRotator;

	switch (State.Phase)
	{
	case ESeaSharkPhase::Leaping:
		Bend = static_cast<float>(FMath::Sin(T * 17.0)) * R.SwingCm * 0.5f;
		Turn.Roll = FMath::Sin(T * 6.0) * 25.0;
		break;

	case ESeaSharkPhase::Thrashing:
	case ESeaSharkPhase::Fleeing:
	{
		const bool bFlees = State.Phase == ESeaSharkPhase::Fleeing;
		float Takes = 0.f;
		const double Blow = Now - TailSwing.At;
		const float Tail = bFlees ? 0.f : SeaSharkLocal::TailOf(R, Blow, Takes) * TailSwing.Side;
		// It hops, less and less the more punches it has had; for a blow of the tail it lies still, so that everybody sees it coming
		const double Beat = T / (bFlees ? 0.42 : 0.62);
		const int32 Beats = FMath::FloorToInt32(Beat);
		const float F = static_cast<float>(Beat - Beats);
		const float Wild = Strength * (1.f - Takes);
		Hop = 4.f * F * (1.f - F) * 26.f * Wild;
		Turn.Pitch = FMath::Cos(F * 2.f * PI) * 8.f * Wild;
		Turn.Roll = FMath::Sin(T * 7.3) * 15.0 * Wild;
		Turn.Yaw = -Tail * 12.f; // the head goes the other way
		Bend = FMath::Lerp(static_cast<float>(FMath::Sin(T * (bFlees ? 15.0 : 9.0))) * R.SwingCm * (bFlees ? 0.5f : 0.32f) * Strength, Tail * R.SwingCm, Takes);
		if (Beats != LastBeat)
		{
			LastBeat = Beats;
			if (Beats > 0 && Wild > 0.2f && T < State.Seconds - (bFlees ? R.DiveSeconds : 0.f))
			{
				URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, GetActorLocation(), 0.45f * Wild, FMath::FRandRange(0.8f, 1.f));
				URYTactileFX::Burst(this, GetActorLocation() + FVector(0.0, 0.0, 4.0), FVector::UpVector, FRYBurstParams::DustRing(FLinearColor(0.62f, 0.52f, 0.40f), 6));
			}
		}
		if (TailSwing.Serial != HeardSwing)
		{
			HeardSwing = TailSwing.Serial;
			bWhooshDue = Blow < R.WindUpSeconds;
			if (bWhooshDue)
			{
				const FVector Mouth = GetActorTransform().TransformPositionNoScale(FVector(R.HalfLength * Size * 0.7, 0.0, 30.0));
				URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, Mouth, 1.f, 0.5f); // a grunt
			}
		}
		if (bWhooshDue && Blow >= R.WindUpSeconds)
		{
			bWhooshDue = false;
			const FVector Fin = GetActorTransform().TransformPositionNoScale(FVector(-R.HalfLength * Size, 0.0, 15.0));
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Pump, Fin, 1.f, 1.9f);
			URYTactileFX::Burst(this, Fin, (GetActorRightVector() * -static_cast<double>(TailSwing.Side) + FVector(0.0, 0.0, 0.5)).GetSafeNormal(),
				FRYBurstParams::Dust(FLinearColor(0.62f, 0.52f, 0.40f), 8));
		}
		break;
	}

	case ESeaSharkPhase::Out:
	{
		const float A = SeaSharkLocal::Part(T, 0.7);
		Turn.Roll = 180.f * SeaSharkLocal::Smooth(A);
		Lift = FMath::Lerp(R.BellyHeight, R.BackHeight, A) * Size + FMath::Sin(A * PI) * 45.f;
		Bend = T < 1.7 ? static_cast<float>(FMath::Sin(T * 14.0) * FMath::Exp(-T * 3.0)) * R.SwingCm * 0.5f : 0.f; // the last twitch
		break;
	}

	default: // on its back
		Turn.Roll = 180.f;
		Lift = R.BackHeight * Size;
		break;
	}

	// A punch: the head jerks away from the fist, the whole body gives like rubber
	const float Give = FMath::Clamp(Squash.Update(0.f, DeltaSeconds, 5.f, 0.22f), -0.35f, 0.35f);
	Turn.Yaw += JerkYaw.Update(0.f, DeltaSeconds, 4.f, 0.3f);
	Turn.Pitch += JerkPitch.Update(0.f, DeltaSeconds, 4.f, 0.3f);
	FVector Scale = FVector(1.f + Give * 0.4f, 1.f + Give * 0.7f, 1.f - Give) * Size;
	if (bStandIn)
	{
		Scale *= FVector(R.HalfLength * 0.02, 0.62, 0.55); // the engine's sphere is 100 cm across
		Turn.Yaw -= Bend * 0.25f;
	}
	Body->SetRelativeTransform(FTransform(Turn, FVector(0.0, 0.0, Lift + Hop), Scale));
	static const FName SwingName(TEXT("Swing"));
	for (UMaterialInstanceDynamic* Skin : Skins)
	{
		if (Skin)
		{
			Skin->SetScalarParameterValue(SwingName, Bend);
		}
	}

	// How far the punches are: so many stars over its head
	const bool bDizzy = State.Phase == ESeaSharkPhase::Thrashing || State.Phase == ESeaSharkPhase::Fleeing;
	const int32 Num = State.Phase == ESeaSharkPhase::Out ? SeaSharkLocal::MostStars
		: bDizzy ? FMath::Min(SeaSharkLocal::MostStars, FMath::DivideAndRoundUp(State.Hits * SeaSharkLocal::MostStars, FMath::Max<int32>(1, State.Needed))) : 0;
	if (Num != StarsShown)
	{
		BuildStars(Num);
	}
	if (Num > 0)
	{
		Stars->SetRelativeLocation(FVector(R.HalfLength * Size * 0.7, 0.0, (R.BodyRadius * 2.f + 32.f) * Size + Hop * 0.6f));
		Stars->SetRelativeRotation(FRotator(8.f, static_cast<float>(FMath::Fmod(Now * 150.0, 360.0)), 0.f));
	}

	if ((State.Phase == ESeaSharkPhase::Fleeing || State.Phase == ESeaSharkPhase::Sliding) && T >= State.Seconds - 0.12 && !bSplashed)
	{
		bSplashed = true;
		if (T < State.Seconds + 1.0)
		{
			SplashAt(FVector(State.Dive.X, State.Dive.Y, State.Dive.Z + 100.0), State.Phase == ESeaSharkPhase::Fleeing ? 1.f : 0.5f);
		}
	}
	if (bSplashed && T >= State.Seconds)
	{
		Body->SetVisibility(false);
		Stars->SetVisibility(false);
	}
}

void ASeaShark::SplashAt(const FVector& At, float Big) const
{
	FRYBurstParams Drops = FRYBurstParams::Splash(FMath::RoundToInt32(12.f + 16.f * Big));
	Drops.SizeCm = 4.f + 4.f * Big;
	Drops.Speed = 380.f + 240.f * Big;
	Drops.ConeDegrees = 50.f;
	Drops.Life = 0.9f;
	URYTactileFX::Burst(this, At, FVector::UpVector, Drops);
	URYTactileFX::Sound(this, SeaSharkLocal::SplashSound(), ERYProcSfx::Splash, At, 0.6f + 0.4f * Big, 0.85f - 0.2f * Big);
}

void ASeaShark::BuildStars(int32 Num)
{
	StarsShown = Num;
	Stars->ClearAllMeshSections();
	Stars->SetVisibility(Num > 0);
	if (Num <= 0)
	{
		return;
	}
	TArray<FVector> Points;
	TArray<FVector> Normals;
	TArray<int32> Corners;
	for (int32 i = 0; i < Num; ++i)
	{
		// One star stands upright on the ring, its face to the outside; thick in the middle
		const double Round = 2.0 * PI * i / Num;
		const FVector Out(FMath::Cos(Round), FMath::Sin(Round), 0.0);
		const FVector Side(-Out.Y, Out.X, 0.0);
		const FVector Middle = Out * 36.0;
		auto Rim = [&](int32 k)
		{
			const double Angle = PI * (0.5 + k / 5.0);
			return Middle + (Side * FMath::Cos(Angle) + FVector::UpVector * FMath::Sin(Angle)) * (k % 2 ? 4.8 : 11.0);
		};
		for (int32 k = 0; k < 10; ++k)
		{
			for (const double Face : { -1.0, 1.0 })
			{
				const FVector A = Middle + Out * (Face * 3.5);
				FVector B = Rim(k);
				FVector C = Rim(k + 1);
				FVector N = FVector::CrossProduct(B - C, A - C).GetSafeNormal();
				if (N.Dot((A + B + C) / 3.0 - Middle) < 0.0)
				{
					Swap(B, C);
					N = -N;
				}
				const int32 First = Points.Num();
				Points.Append({ A, B, C });
				Normals.Append({ N, N, N });
				Corners.Append({ First, First + 1, First + 2 });
			}
		}
	}
	Stars->CreateMeshSection_LinearColor(0, Points, Corners, Normals, TArray<FVector2D>(), TArray<FLinearColor>(), TArray<FProcMeshTangent>(), false);
	if (!Stars->GetMaterial(0) || !Stars->GetMaterial(0)->IsA<UMaterialInstanceDynamic>())
	{
		if (UMaterialInterface* Glow = URYTactileFX::GlowMaterial())
		{
			UMaterialInstanceDynamic* Gold = UMaterialInstanceDynamic::Create(Glow, this);
			Gold->SetVectorParameterValue(TEXT("Color"), FLinearColor(1.f, 0.72f, 0.12f));
			Gold->SetScalarParameterValue(TEXT("Glow"), 3.f);
			Stars->SetMaterial(0, Gold);
		}
	}
}

void ASeaShark::Multicast_Punched_Implementation(ACH_Prisoner* Who, FVector_NetQuantize At)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const FVector Off = GetActorTransform().InverseTransformPositionNoScale(At);
	const float Side = Off.Y < 0.0 ? -1.f : 1.f;
	JerkYaw.Kick(-Side * (Off.X < 0.0 ? -1.f : 1.f) * 260.f);
	JerkPitch.Kick(170.f);
	Squash.Kick(8.f);
	AwakeUntil = FMath::Max(AwakeUntil, ServerNow() + 1.6);
	SetActorTickInterval(0.f);

	// Bonk
	URYTactileFX::Sound(this, SeaSharkLocal::WhackSound(), ERYProcSfx::Thud, At, 1.f, FMath::FRandRange(0.62f, 0.78f));
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, At, 0.45f, FMath::FRandRange(0.55f, 0.7f));
	FRYBurstParams Bits = FRYBurstParams::Chips(FLinearColor(1.f, 0.75f, 0.2f), 9);
	Bits.Glow = 4.f;
	const FVector Outwards = Who ? (Who->GetActorLocation() - FVector(At)).GetSafeNormal2D() : FVector::ZeroVector;
	URYTactileFX::Burst(this, At, (Outwards * 0.6 + FVector::UpVector).GetSafeNormal(), Bits);
	URYTactileFX::HitStop(Who, 0.07f, 0.35f);
	URYTactileFX::CameraKick(Who, FVector(3.0, 0.0, -1.0), FRotator(-1.4f, 0.f, 0.f));
	URYTactileFX::FovPunch(Who, -1.6f);
}

void ASeaShark::Multicast_Whacked_Implementation(ACH_Prisoner* Who, FVector_NetQuantize At)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	URYTactileFX::Sound(this, SeaSharkLocal::WhackSound(), ERYProcSfx::Thud, At, 1.f, 0.95f);
	URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Splash(12));
	URYTactileFX::ShakeNearby(this, At, 700.f, 0.6f, Who);
	URYTactileFX::Kick(Who, 1.4f);
	URYTactileFX::ScreenFlash(Who, FLinearColor::White, 0.45f, 0.25f);
}

void ASeaShark::Multicast_Snapped_Implementation()
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const FVector Mouth = GetActorTransform().TransformPositionNoScale(FVector(FSeaSharkRow::Get().HalfLength * BodySize(), 0.0, 35.0));
	JerkPitch.Kick(-150.f);
	Squash.Kick(-3.f);
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Mouth, 0.7f, 0.8f);
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Mouth, 0.7f, 0.6f);
}
